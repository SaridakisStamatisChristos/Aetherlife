"""Portable atomic NPZ, validated state, run artifacts and clean rendering."""
import csv, hashlib, io, json, os, platform, tempfile, zipfile
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from .core import State, config, streams, canonical, digest, integer
from .models import initialize, step, metrics
from . import __version__

SCHEMA=1
MAX_FRAME_BYTES=256*1024*1024
MAX_ARCHIVE=128*1024*1024

def atomic(path,data):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f: f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def json_write(path,obj): atomic(path,(canonical(obj)+'\n').encode())
def hash_array(a): return hashlib.sha256(a.tobytes(order='C')).hexdigest()

def checkpoint(s):
    meta=dict(schema=SCHEMA,model_version=1,model=s.model,config=s.cfg,seed=s.seed,tick=s.tick,extra=s.extra,
              rng={k:g.bit_generator.state for k,g in s.rng.items()},checksums={k:hash_array(a) for k,a in s.arrays.items()})
    b=io.BytesIO(); np.savez_compressed(b,metadata=np.frombuffer(canonical(meta).encode(),dtype=np.uint8),**s.arrays)
    if b.tell()>MAX_ARCHIVE: raise ValueError('checkpoint too large')
    with zipfile.ZipFile(b) as z:
        if sum(x.file_size for x in z.infolist())>MAX_ARCHIVE: raise ValueError('checkpoint decompressed size limit')
    return b.getvalue()

def restore(data):
    if not isinstance(data,bytes) or len(data)>MAX_ARCHIVE: raise ValueError('checkpoint size limit')
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            entries=z.infolist(); names=[x.filename for x in entries]
            if len(names)>10 or len(names)!=len(set(names)) or sum(x.file_size for x in entries)>MAX_ARCHIVE: raise ValueError('archive bounds')
            for x in entries:
                if x.filename not in {k+'.npy' for k in ('metadata','field','id','pos','role','energy','age','parent','depth','genes')}: raise ValueError('unknown archive entry')
                # Inspect NPY headers before allocating, including hostile shape claims.
                with z.open(x) as f:
                    ver=np.lib.format.read_magic(f)
                    if ver!=(1,0): raise ValueError('unsupported array header')
                    shape,order,dtype=np.lib.format.read_array_header_1_0(f,max_header_size=10000)
                    import math
                    if len(shape)>2 or any(type(d)!=int or d<0 for d in shape) or dtype.hasobject or math.prod(shape)*dtype.itemsize!=x.file_size-f.tell(): raise ValueError('invalid array size')
        with np.load(io.BytesIO(data),allow_pickle=False) as pack:
            m=pack['metadata'];
            if m.ndim!=1 or m.dtype!=np.uint8: raise ValueError('metadata format')
            meta=json.loads(m.tobytes()); model=meta['model']; c=config(model,meta['config']); seed=integer(meta['seed'],0,2**64-1); tick=integer(meta['tick'],0,10000)
            if meta['schema']!=SCHEMA or meta['model_version']!=1 or c!=meta['config']: raise ValueError('schema/config mismatch')
            ecology=model in ('ecology','genetics'); expected={'field','id','pos','role','energy','age','parent','depth','genes'} if ecology else {'field'}
            if set(pack.files)!=expected|{'metadata'} or set(meta['checksums'])!=expected: raise ValueError('array names mismatch')
            a={k:pack[k] for k in expected}
            if any(hash_array(v)!=meta['checksums'][k] for k,v in a.items()): raise ValueError('checksum mismatch')
            field=a['field']; h,w=c['height'],c['width']; hi=c['rmax'] if ecology else 1
            if field.shape!=(h,w) or field.dtype!=(np.uint8 if model=='life' else np.float64) or not np.isfinite(field).all() or np.any((field<0)|(field>hi)): raise ValueError('invalid field')
            extra=meta['extra']; canonical(extra)
            if ecology:
                if not isinstance(extra,dict) or set(extra)!={'next_id','lineage','mutations','ledger'}: raise ValueError('invalid ecology metadata')
                ledger=extra['ledger']; keys={'regrowth','metabolic_movement','predation_loss','death_loss','overhead','residual','births','predation_deaths','other_deaths'}
                if not isinstance(ledger,dict) or (tick and set(ledger)!=keys) or (not tick and ledger): raise ValueError('invalid ledger')
                from .core import number
                for k,v in ledger.items():
                    if k in ('births','predation_deaths','other_deaths'): integer(v,0,c['cap'])
                    else: number(v,-1e-3 if k=='residual' else 0,1e15)
                n=len(a['id']); integer(n,0,c['cap']); next_id=integer(extra['next_id'],n,c['lineage_limit']); lineage=extra['lineage']; integer(extra['mutations'],0,5*c['lineage_limit'])
                if not isinstance(lineage,list) or len(lineage)!=next_id or next_id<c['population']: raise ValueError('lineage length')
                for i,row in enumerate(lineage):
                    if len(row)!=5 or any(type(v)!=int for v in row): raise ValueError('lineage schema')
                    ident,p,t,d,r=row
                    if i<c['population']:
                        if row!=[i,-1,0,0,int(i>=c['population']-c['predators'])]: raise ValueError('founder lineage mismatch')
                    elif p<0: raise ValueError('unexpected founder')
                    if ident!=i or not -1<=p<i or not 0<=t<=tick or r not in (0,1) or (p==-1 and (t!=0 or d!=0)) or (p>=0 and (d!=lineage[p][3]+1 or t<=lineage[p][2] or r!=lineage[p][4])): raise ValueError('lineage invariant')
                for k,shape,dtype in [('id',(n,),np.int64),('pos',(n,2),np.int64),('role',(n,),np.int8),('energy',(n,),np.float64),('age',(n,),np.int64),('parent',(n,),np.int64),('depth',(n,),np.int64),('genes',(n,5),np.float64)]:
                    if a[k].shape!=shape or a[k].dtype!=dtype or not np.isfinite(a[k]).all(): raise ValueError('invalid '+k)
                if np.any(a['id']<0) or np.any(a['id']>=next_id) or np.any(np.diff(a['id'])<=0) or np.any(a['pos']<0) or np.any(a['pos']>=np.array([h,w])) or np.any(a['energy']<0) or np.any(a['energy']>1e12) or np.any(a['age']<0) or np.any(a['age']>=c['lifespan']) or np.any((a['genes']<0)|(a['genes']>1)): raise ValueError('invalid agent values')
                for i,p,d,r,age in zip(a['id'],a['parent'],a['depth'],a['role'],a['age']):
                    row=lineage[i]
                    if [int(p),int(d),int(r)]!=[row[1],row[3],row[4]] or age!=tick-row[2]: raise ValueError('agent ancestry mismatch')
            elif model=='life':
                if not isinstance(extra,dict) or set(extra)!={'births','deaths','edit_log'}: raise ValueError('invalid life metadata')
                for k in ('births','deaths'): integer(extra[k],0,h*w)
                edits=extra['edit_log']
                if not isinstance(edits,list) or len(edits)>10000: raise ValueError('invalid edit log')
                last=0
                for t,y,x,v in edits:
                    integer(t,last,tick);integer(y,0,h-1);integer(x,0,w-1);integer(v,0,1);last=t
            elif extra: raise ValueError('unexpected lenia metadata')
            rng=streams(seed)
            if set(meta['rng'])!=set(rng): raise ValueError('RNG stream mismatch')
            for k,g in rng.items(): g.bit_generator.state=meta['rng'][k]
            return State(model,c,seed,tick,a,rng,extra)
    except (KeyError,TypeError,IndexError,OverflowError,EOFError,OSError,zipfile.BadZipFile,AttributeError) as e: raise ValueError('invalid checkpoint') from e

def load(path):
    with open(path,'rb') as f: return restore(f.read(MAX_ARCHIVE+1))

def render(s,scale=5):
    integer(scale,1,16); a=s.arrays; field=a['field']; ecology=s.model in ('ecology','genetics'); h,w=field.shape; scale=min(scale,max(1,2048//max(h,w)))
    x=np.clip(field/(s.cfg['rmax'] if ecology else 1),0,1)[...,None]; low=np.array([9,17,30]); high=np.array([75,198,158] if ecology else [126,242,223] if s.model=='life' else [255,201,101]); rgb=(low+(high-low)*x**.7).astype(np.uint8)
    img=Image.fromarray(rgb).resize((w*scale,h*scale),Image.Resampling.NEAREST); d=ImageDraw.Draw(img)
    if ecology:
        for (y,x),r in zip(a['pos'],a['role']):
            x,y=int(x)*scale,int(y)*scale; color='#ff956a' if r else '#c1f4ff'; d.ellipse((x,y,x+scale-1,y+scale-1),fill=color)
    return img

def documentary(s):
    """Clean 1280x720 documentary layout using only measured simulation state."""
    canvas=Image.new('RGB',(1280,720),'#0b111c');d=ImageDraw.Draw(canvas)
    def text(x,y,value,size=20,color='#dbeef2'):
        d.text((x,y),str(value),fill=color,font=ImageFont.load_default(size=size))
    d.rectangle((0,0,1280,5),fill='#70e1c4');text(42,27,'AETHERLIFE  /  FIELD NOTES',19,'#70e1c4');text(42,56,'Computational ecology laboratory',31)
    d.rounded_rectangle((38,117,702,680),radius=15,fill='#111d2a',outline='#34465a',width=2)
    world=render(s,scale=6);world.thumbnail((530,530),Image.Resampling.NEAREST);canvas.paste(world,(370-world.width//2,399-world.height//2))
    d.rounded_rectangle((726,117,1240,680),radius=15,fill='#111d2a',outline='#34465a',width=2)
    m=metrics(s);text(750,140,s.model.upper()+' / CPU SIMULATION',20,'#a2b7c8');text(750,180,f'TICK {s.tick:05d}',44,'#70e1c4');text(750,240,f'Seed {s.seed}  /  {s.cfg["width"]} x {s.cfg["height"]}',20)
    keys=[('alive','Living agents' if s.model!='life' else 'Living cells'),('foragers','Foragers'),('predators','Predators'),('mass','Resource mass' if s.model in ('ecology','genetics') else 'Field mass'),('mean_energy','Mean agent energy'),('generation','Max generation')]
    y=284
    for k,label in keys:
        if k not in m:continue
        value=m[k];text(752,y,label,18,'#a2b7c8');text(1025,y,f'{value:.2f}' if isinstance(value,float) else str(value),21);d.line((750,y+29,1214,y+29),fill='#25394b');y+=47
    text(750,610,'Mint: resources / cells',17,'#70e1c4')
    if s.model in ('ecology','genetics'):text(750,635,'Cyan: foragers  /  Coral: predators',16,'#ffb997')
    text(42,690,'DETERMINISTIC MODEL  /  OBSERVATIONS, NOT BIOLOGICAL CLAIMS',15,'#a2b7c8')
    return canvas

def png(s,style='clean'):
    if style not in ('clean','documentary'):raise ValueError('unknown render style')
    b=io.BytesIO(); (documentary(s) if style=='documentary' else render(s)).save(b,format='PNG');return b.getvalue()

def csv_write(path,rows):
    keys=sorted(set().union(*(row.keys() for row in rows)),key=lambda k:(k!='tick',k)); b=io.StringIO(); w=csv.DictWriter(b,fieldnames=keys);w.writeheader();w.writerows(rows);atomic(path,b.getvalue().encode())

def utc(): return datetime.now(timezone.utc).isoformat()

def run(s,steps,out,stride=0,cancel=None,style='clean'):
    integer(steps,0,10000-s.tick);integer(stride,0,10000)
    if style not in ('clean','documentary'):raise ValueError('unknown render style')
    if stride and steps//stride>500: raise ValueError('maximum 500 recorded frames')
    out=Path(out);out.mkdir(parents=True,exist_ok=False); start=s.tick
    from importlib.metadata import version
    manifest=dict(schema=SCHEMA,model_version=1,dependencies={k:version(k) for k in ('numpy','Pillow','fastapi','uvicorn','websockets')},version=__version__,model=s.model,seed=s.seed,config_hash=digest(s.cfg),rng='PCG64',numpy=np.__version__,python=platform.python_version(),platform=platform.platform(),start=utc(),initial_tick=start,requested_steps=steps,status='running',record_stride=stride,render_style=style)
    json_write(out/'config.json',s.cfg);json_write(out/'manifest.json',manifest);rows=[metrics(s)]; failure=None; frame_bytes=0
    def record():
        nonlocal frame_bytes
        data=png(s,style); frame_bytes+=len(data)
        if frame_bytes>MAX_FRAME_BYTES: raise ValueError('recording byte budget exceeded')
        atomic(out/'frames'/f'{s.tick:06d}.png',data)
    try:
        if stride: record()
        for _ in range(steps):
            if cancel and cancel(): manifest['status']='cancelled';break
            step(s);rows.append(metrics(s))
            if stride and (s.tick-start)%stride==0: record()
        else:manifest['status']='complete'
    except Exception as e: manifest['status']='failed';failure=e;manifest['failure']=str(e)
    csv_write(out/'metrics.csv',rows);atomic(out/'checkpoint.npz',checkpoint(s));atomic(out/'preview.png',png(s));json_write(out/'summary.json',rows[-1]);
    if 'lineage' in s.extra:
        from collections import Counter
        lineage=s.extra['lineage']; children=Counter(r[1] for r in lineage if r[1]>=0); success=Counter(children.get(r[0],0) for r in lineage)
        csv_write(out/'lineage.csv',[dict(zip(('id','parent','birth_tick','depth','role'),r),offspring_count=children.get(r[0],0)) for r in lineage]);json_write(out/'lineage-summary.json',{'alive_generation_histogram':dict(Counter(map(int,s.arrays['depth']))),'lifetime_offspring_histogram':dict(success),'total_mutation_draws':s.extra['mutations']})
    manifest.update(end=utc(),actual_steps=s.tick-start,checksums={str(p.relative_to(out).as_posix()):hashlib.sha256(p.read_bytes()).hexdigest() for p in out.rglob('*') if p.is_file() and p.name!='manifest.json'});json_write(out/'manifest.json',manifest)
    if failure: raise failure
    return rows[-1]
