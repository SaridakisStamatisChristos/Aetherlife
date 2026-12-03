"""Bounded, deterministic editorial export of recorded simulation frames.

No physics, replay, frame invention, external assets or automatic narration.
The manifest is an integrity ledger, not a cryptographic signature.
"""
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import shutil
import subprocess
from fractions import Fraction
from PIL import Image
from .core import MODELS, ECOLOGY_MODELS, config as model_config, digest, integer, number
from .storage import atomic, json_write, csv_write

MAX_SOURCE_BYTES = 256 * 1024**2
MAX_OUTPUT_BYTES = 512 * 1024**2
MAX_PIXELS = 1_200_000_000
FORMATS = {'landscape': (1920,1080), 'portrait': (1080,1920), 'preview': (640,360)}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def bounded_read(path, limit):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'not a regular input file: {path.name}')
    with path.open('rb') as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f'input byte budget: {path.name}')
    return data


def read_json(path):
    from .research import read_plan
    # Same strict duplicate/nonfinite/nesting checks as research plans.
    if Path(path).is_symlink() or not Path(path).is_file():raise ValueError('plan must be a regular file')
    return read_plan(path)


class Source:
    def __init__(self, path):
        self.path = Path(path)
        raw = bounded_read(self.path / 'manifest.json', 8 * 1024**2)
        try:
            self.m = m = json.loads(raw)
            if not isinstance(m,dict) or type(m.get('schema')) is not int or m.get('schema') != 1 or type(m.get('model_version')) is not int or m.get('model_version') != 1 or m.get('status') != 'complete' or m.get('model') not in MODELS:
                raise ValueError('complete supported run required')
            if m.get('render_style') != 'clean':
                raise ValueError('record clean frames, not documentary frames')
            self.start = integer(m['initial_tick'],0,10000)
            self.end = self.start + integer(m['actual_steps'],0,10000-self.start)
            if m['requested_steps'] != m['actual_steps']:
                raise ValueError('incomplete run')
            integer(m['seed'],0,2**64-1)
            stride = integer(m['record_stride'],1,10000)
            self.ticks = list(range(self.start,self.end+1,stride))
            if len(self.ticks) > 501:
                raise ValueError('recording frame budget')
            if not isinstance(m['checksums'],dict):
                raise ValueError('invalid checksums')
            self.manifest_hash = sha(raw)
            config = json.loads(self.checked('config.json',1024**2))
            if model_config(m['model'],config) != config or digest(config) != m['config_hash']:
                raise ValueError('configuration hash mismatch')
            expected = {f'frames/{t:06d}.png' for t in self.ticks}
            frame_dir = self.path / 'frames'
            if frame_dir.is_symlink() or not frame_dir.is_dir():
                raise ValueError('invalid frame directory')
            actual = set()
            for p in frame_dir.iterdir():
                actual.add(f'frames/{p.name}')
                if len(actual)>501:raise ValueError('recorded frame count budget')
            declared = {k for k in m['checksums'] if k.startswith('frames/')}
            if expected != actual or expected != declared:
                raise ValueError('recorded frame set mismatch')
            self.frames = {}; self.size = None; total = 0
            scale=min(5,max(1,2048//max(config['width'],config['height'])))
            expected_size=(config['width']*scale,config['height']*scale)
            if math.prod(expected_size)*len(self.ticks)>MAX_PIXELS:raise ValueError('source pixel budget')
            for t in self.ticks:
                data = self.checked(f'frames/{t:06d}.png',min(16*1024**2,MAX_SOURCE_BYTES-total))
                total += len(data)
                with Image.open(io.BytesIO(data)) as im:
                    if im.format != 'PNG' or im.mode != 'RGB' or min(im.size)<1 or max(im.size)>2048:
                        raise ValueError('invalid clean PNG')
                    if im.size!=expected_size:raise ValueError('frame size inconsistent with recorded model')
                    if self.size is None: self.size = im.size
                    if im.size != self.size: raise ValueError('source dimensions changed')
                    im.load()
                self.frames[t] = data
            self.rows = {}
            reader = csv.DictReader(io.StringIO(self.checked('metrics.csv',32*1024**2).decode('utf8')))
            if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
                raise ValueError('invalid metric columns')
            for i,row in enumerate(reader):
                tick = int(row['tick'])
                if tick != self.start+i or tick > self.end or None in row or any(v is None for v in row.values()):
                    raise ValueError('invalid metric ticks')
                values = {k:float(v) for k,v in row.items() if v != ''}
                if not all(math.isfinite(v) for v in values.values()):
                    raise ValueError('nonfinite metric')
                self.rows[tick] = values
            if len(self.rows) != self.end-self.start+1:
                raise ValueError('missing metric rows')
            keys = ('alive','foragers','predators','generation') if m['model'] in ECOLOGY_MODELS else ('alive',) if m['model']=='life' else ('boids','polarization') if m['model']=='boids' else ('mass',)
            for t in self.ticks:
                if any(k not in self.rows[t] for k in keys):
                    raise ValueError('required metrics missing')
                r=self.rows[t]
                if m['model'] in ECOLOGY_MODELS:
                    for k in ('alive','foragers','predators'):number(r[k],0,config['cap'])
                    if any(not r[k].is_integer() for k in ('alive','foragers','predators','generation')) or r['alive']!=r['foragers']+r['predators'] or not 0<=r['generation']<=t:raise ValueError('invalid population metrics')
                elif m['model']=='life':
                    if not r['alive'].is_integer() or not 0<=r['alive']<=config['width']*config['height']:raise ValueError('invalid cell count')
                elif m['model']=='boids':
                    if r['boids']!=config['boid_count'] or not 0<=r['polarization']<=1+1e-12:raise ValueError('invalid flock metrics')
                else:number(r['mass'],0,config['width']*config['height']+1e-9)
        except (KeyError,TypeError,AttributeError,UnicodeError,OverflowError,Image.DecompressionBombError) as e:
            raise ValueError('invalid source run') from e

    def checked(self,name,limit):
        data = bounded_read(self.path/name,limit)
        if sha(data) != self.m['checksums'].get(name):
            raise ValueError('source integrity mismatch: '+name)
        return data

    def observation(self,a,b):
        model=self.m['model']; x,y=self.rows[a],self.rows[b]
        if model in ECOLOGY_MODELS:
            return f"Living agents: {x['alive']:.0f} to {y['alive']:.0f}. At tick {b}, {y['foragers']:.0f} foragers and {y['predators']:.0f} predators remain."
        if model=='life': return f"Living cells: {x['alive']:.0f} to {y['alive']:.0f}."
        if model=='boids': return f"Flock polarization: {x['polarization']:.3f} to {y['polarization']:.3f}. Flock size at tick {b}: {y['boids']:.0f}."
        return f"Field mass: {x['mass']:.3f} to {y['mass']:.3f}. These are numerical field values, not counts of organisms."


def camera(value):
    if not isinstance(value,list) or len(value)!=3: raise ValueError('camera must be [x,y,zoom]')
    return [number(value[0],0,1),number(value[1],0,1),number(value[2],1,4)]


def default_plan(source,format='landscape',fps=24):
    a,b=source.ticks[0],source.ticks[-1]
    return {'schema':1,'format':format,'fps':fps,'shots':[{'first_tick':a,'last_tick':b,'frames':max(2,min(240,len(source.ticks)*2)),'camera_start':[.5,.5,1.0],'camera_end':[.5,.5,1.2]}]}


def validate_plan(plan,source):
    if not isinstance(plan,dict) or set(plan)!={'schema','format','fps','shots'} or type(plan['schema']) is not int or plan['schema']!=1 or not isinstance(plan['format'],str) or plan['format'] not in FORMATS:
        raise ValueError('invalid cinema plan')
    fps=integer(plan['fps'],1,60); w,h=FORMATS[plan['format']]
    if not isinstance(plan['shots'],list) or not 1<=len(plan['shots'])<=20:
        raise ValueError('1 to 20 shots required')
    shots=[]; offset=0
    for s in plan['shots']:
        if not isinstance(s,dict) or set(s)!={'first_tick','last_tick','frames','camera_start','camera_end'}:raise ValueError('invalid shot keys')
        a=integer(s['first_tick'],source.start,source.end);b=integer(s['last_tick'],a,source.end)
        if a not in source.ticks or b not in source.ticks:raise ValueError('shot endpoints must be recorded ticks')
        n=integer(s['frames'],2,900);c0=camera(s['camera_start']);c1=camera(s['camera_end'])
        shots.append(dict(first_tick=a,last_tick=b,frames=n,camera_start=c0,camera_end=c1,start_frame=offset,end_frame=offset+n))
        offset+=n
    if offset>900 or offset*w*h>MAX_PIXELS:raise ValueError('output pixel/frame budget')
    return dict(schema=1,format=plan['format'],fps=fps,width=w,height=h,total_frames=offset,shots=shots)


def frame_at(shot,i,ticks):
    n=shot['frames'];integer(i,0,n-1)
    a=ticks.index(shot['first_tick']);b=ticks.index(shot['last_tick'])
    # Exact rational nearest sample, ties toward later sample. No temporal interpolation.
    index=a+(2*i*(b-a)+n-1)//(2*(n-1))
    u=i/(n-1); u=u*u*(3-2*u)
    c=[x+(y-x)*u for x,y in zip(shot['camera_start'],shot['camera_end'])]
    return ticks[index],c


def render_frame(data,size,cam):
    with Image.open(io.BytesIO(data)) as im:
        w,h=im.size;x,y,z=cam
        cw=max(1,round(w/z));ch=max(1,round(h/z))
        left=max(0,min(w-cw,round(x*w-cw/2)));top=max(0,min(h-ch,round(y*h-ch/2)))
        img=im.crop((left,top,left+cw,top+ch))
        ow,oh=size;scale=min(ow/cw,oh/ch);nw=min(ow,max(1,round(cw*scale)));nh=min(oh,max(1,round(ch*scale)))
        img=img.resize((nw,nh),Image.Resampling.NEAREST)
        canvas=Image.new('RGB',size,'#09111e');canvas.paste(img,((ow-nw)//2,(oh-nh)//2))
    out=io.BytesIO();canvas.save(out,format='PNG');return out.getvalue()


def stamp(frame,fps):
    ms=frame*1000//fps;h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000)
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'


def narration(source,timeline):
    cues=[]
    for i,s in enumerate(timeline['shots']):
        a,b=s['first_tick'],s['last_tick']
        text=f"{source.m['model']} simulation, ticks {a} to {b}. {source.observation(a,b)}"
        cues.append(dict(shot=i,start_frame=s['start_frame'],end_frame=s['end_frame'],text=text))
    return cues


def consumer_handoffs(out,source,timeline,cues):
    """Existing receiver text inputs plus explicit media mapping (not native scene import)."""
    fps=timeline['fps']; model=source.m['model']
    intro=f'This is a deterministic {model} simulation, seed {source.m["seed"]}. Recorded ticks are mapped to video frames.'
    caveat='These observations describe one simulated run, not biological evidence or proof of adaptation.'
    lines=[intro]+[c['text'] for c in cues]+[caveat]
    plans=write_narration_inputs(out,f'AetherLife: {model}',lines)
    json_write(out/'scene-interchange.json',dict(schema='aetherlife.scene.v1',timeline='timeline.json',frames='frames/%06d.png',fps=fps,total_frames=timeline['total_frames'],width=timeline['width'],height=timeline['height'],audio=None,media='film.mp4' if (out/'film.mp4').is_file() else None,caption_track='captions.srt',timing='editorial; no measured speech',receivers={'AetherRendering':{'narration_plans':plans,'media_ingestion':'external edit or standalone composition required','standalone_entry':'hyperframes-entry.html' if (out/'film.mp4').is_file() else None},'AetherMotionStudio':{'script':'aethermotion-script.txt','option':'--script-file','media_ingestion':'external edit or standalone composition required','standalone_entry':'remotion-entry.mjs','public_frame_path':'aetherlife/frames'}},shots=timeline['shots'],source_manifest_sha256=source.manifest_hash))
    write_compositions(out,timeline)

def write_narration_inputs(out,topic,lines):
    # AetherRendering validates 2..30 scenes, 2..15 s, text length caps.
    if not 2<=len(lines)<=110 or any(not isinstance(x,str) or not 1<=len(x)<=380 for x in lines):raise ValueError('narration input bounds')
    scenes=[dict(title=('Simulation setup' if i==0 else 'Interpretation' if i==len(lines)-1 else f'Observation {i}'),subtitle=line[:160],narration=line,duration=min(15,max(2,round(len(line.split())/2.5,2))),motion='rise',visual='abstract') for i,line in enumerate(lines)]
    # Receiver has 180 s total cap; split into validated plans, preserving all narration.
    chunks=[];current=[]
    for s in scenes:
        if current and (len(current)>=29 or sum(x['duration'] for x in current)+s['duration']>165):chunks.append(current);current=[]
        current.append(s)
    if len(current)==1 and chunks:current.insert(0,chunks[-1].pop())
    chunks.append(current)
    for i,sc in enumerate(chunks):json_write(out/f'aetherrendering-plan-{i:02d}.json',dict(topic=topic,accent='#4CE0C1',scenes=sc))
    atomic(out/'aethermotion-script.txt',('\n\n'.join(lines)+'\n').encode())
    return [f'aetherrendering-plan-{i:02d}.json' for i in range(len(chunks))]


def encode(out,timeline):
    ff=shutil.which('ffmpeg');probe=shutil.which('ffprobe')
    if not ff or not probe:raise ValueError('FFmpeg and ffprobe required for --video')
    tmp=out/'film.partial.mp4';fps=timeline['fps']
    subprocess.run([ff,'-v','error','-nostdin','-y','-threads','2','-framerate',str(fps),'-i',str(out/'frames/%06d.png'),'-c:v','libx264','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart',str(tmp)],check=True,timeout=300)
    result=json.loads(subprocess.check_output([probe,'-v','error','-count_frames','-show_streams','-of','json',str(tmp)],timeout=120))
    streams=result['streams'];s=streams[0]
    if len(streams)!=1 or s['codec_name']!='h264' or s['pix_fmt']!='yuv420p' or (s['width'],s['height'])!=(timeline['width'],timeline['height']) or int(s['nb_read_frames'])!=timeline['total_frames'] or Fraction(s['avg_frame_rate'])!=fps:
        raise ValueError('encoded video contract mismatch')
    subprocess.run([ff,'-v','error','-xerror','-nostdin','-threads','2','-i',str(tmp),'-f','null','-'],check=True,timeout=300)
    if tmp.stat().st_size>MAX_OUTPUT_BYTES:raise ValueError('encoded video byte budget')
    tmp.rename(out/'film.mp4')
    return dict(codec='h264',pixel_format='yuv420p',frames=int(s['nb_read_frames']),width=s['width'],height=s['height'],fps=fps,full_decode=True,audio=False)


def produce(run_path,out,plan=None,video=False,format='landscape',fps=24):
    source=Source(run_path);timeline=validate_plan(default_plan(source,format,fps) if plan is None else plan,source)
    if video and (not shutil.which('ffmpeg') or not shutil.which('ffprobe')):raise ValueError('FFmpeg and ffprobe required for --video')
    out=Path(out)
    if out.resolve().is_relative_to(source.path.resolve()):raise ValueError('output must be outside source run')
    out.mkdir(parents=True,exist_ok=False)
    manifest=dict(schema=1,status='running',source_manifest_sha256=source.manifest_hash,source_model=source.m['model'],source_seed=source.m['seed'],source_config_hash=source.m['config_hash'],source_stride=source.m['record_stride'])
    json_write(out/'manifest.json',manifest)
    try:
        cues=narration(source,timeline);mapping=[];total=0
        for i,s in enumerate(timeline['shots']):
            for j in range(s['frames']):
                tick,cam=frame_at(s,j,source.ticks);frame=s['start_frame']+j
                data=render_frame(source.frames[tick],(timeline['width'],timeline['height']),cam);total+=len(data)
                if total>MAX_OUTPUT_BYTES:raise ValueError('output frame byte budget')
                atomic(out/'frames'/f'{frame:06d}.png',data)
                mapping.append(dict(frame=frame,shot=i,source_tick=tick,source_sha256=source.m['checksums'][f'frames/{tick:06d}.png'],x=cam[0],y=cam[1],zoom=cam[2]))
        json_write(out/'timeline.json',timeline);csv_write(out/'frame-map.csv',mapping);json_write(out/'narration.json',cues)
        atomic(out/'captions.srt',('\n\n'.join(f'{i+1}\n{stamp(c["start_frame"],timeline["fps"])} --> {stamp(c["end_frame"],timeline["fps"])}\n{c["text"]}' for i,c in enumerate(cues))+'\n').encode())
        manifest['video']=encode(out,timeline) if video else None
        consumer_handoffs(out,source,timeline,cues)
        manifest['checksums']={p.relative_to(out).as_posix():sha(p.read_bytes()) for p in sorted(out.rglob('*')) if p.is_file() and p.name!='manifest.json'}
        manifest['status']='complete';manifest['total_frames']=timeline['total_frames']
    except Exception as e:
        manifest['status']='failed';manifest['failure']=str(e);json_write(out/'manifest.json',manifest);raise
    json_write(out/'manifest.json',manifest);return manifest


def write_compositions(out,timeline):
    """Standalone adapters for the rendering libraries used by the sibling engines.

    They do not claim registration in either sibling's template registry.
    No remote code, CDN dependency, or script taken from source data.
    """
    w,h,n,fps=(timeline[k] for k in ('width','height','total_frames','fps'))
    # Frame-addressed Remotion entry. Copy frames into the receiver's public/aetherlife/frames.
    # Explicit props are numerical, validated above; no model-supplied code.
    js=f'''import React from 'react';
import {{ AbsoluteFill, Composition, Img, registerRoot, staticFile, useCurrentFrame }} from 'remotion';
const h = React.createElement;
const Film = () => h(AbsoluteFill, {{style: {{backgroundColor:'#09111e'}}}},
  h(Img, {{src:staticFile(`aetherlife/frames/${{String(useCurrentFrame()).padStart(6,'0')}}.png`),style:{{width:'100%',height:'100%'}}}}));
const Root = () => h(Composition, {{id:'AetherLifeFilm',component:Film,width:{w},height:{h},fps:{fps},durationInFrames:{n}}});
registerRoot(Root);
'''
    atomic(out/'remotion-entry.mjs',js.encode())
    if (out/'film.mp4').is_file():
        # Match the receiver's root metadata/GSAP paused timeline pattern.
        seconds=format(n/fps,'.12g')
        html=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>AetherLife simulation</title>
<style>html,body{{margin:0;width:{w}px;height:{h}px;overflow:hidden;background:#09111e}}video{{width:100%;height:100%;display:block}}</style></head>
<body><div id="root" data-composition-id="aetherlife-film" data-width="{w}" data-height="{h}" data-start="0" data-duration="{seconds}" data-fps="{fps}">
<video id="simulation" class="clip" data-start="0" data-duration="{seconds}" data-track-index="0" src="film.mp4" muted playsinline preload="auto"></video></div>
<script src="assets/vendor/gsap.min.js"></script><script>window.__timelines=window.__timelines||{{}};const tl=gsap.timeline({{paused:true}});tl.to({{}},{{duration:{seconds}}},0);window.__timelines['aetherlife-film']=tl;</script></body></html>'''
        atomic(out/'hyperframes-entry.html',html.encode())
        json_write(out/'hyperframes.json',{'registry':'https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry','paths':{'blocks':'compositions','components':'compositions/components','assets':'assets'}})
