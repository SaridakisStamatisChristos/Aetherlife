"""Independent numerical oracles and adversarial contracts for Campaign G."""
import io
import json
import math
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from aetherlife.core import config, preset, PRESETS
from aetherlife.models import initialize, step, metrics, snapshot, kernel, direct_convolution
from aetherlife.advanced import (smooth_kernels, smooth_step, gray_scott, boid_step,
    multi_step, encode, decode, fertility, mating_pairs, boid_field)
from aetherlife.storage import checkpoint, restore, run, png
from aetherlife.server import app

NEW=['lenia-duet','smoothlife-bloom','smoothlife-rings','gray-scott','gray-scott-garden','boid-flock','evolution-islands','evolution-clonal']


def test_multichannel_oracle():
    rng=np.random.default_rng(42);a=rng.random((9,11));b=rng.random(a.shape)
    for coupling in (0.,.35,1.):
        c=config('multi-lenia',dict(width=11,height=9,radius=3,coupling=coupling))
        k,f=kernel(*a.shape,3,c['ring_center'],c['ring_width'])
        u=direct_convolution(a,k);v=direct_convolution(b,k)
        aa,bb=multi_step(a,b,c,f)
        for old,x,y,mu,sigma,result in ((a,u,v,c['mu'],c['sigma'],aa),(b,v,u,c['mu2'],c['sigma2'],bb)):
            expected=np.empty_like(old)
            for i,j in np.ndindex(old.shape):
                z=(1-coupling)*x[i,j]+coupling*y[i,j]
                expected[i,j]=min(1,max(0,old[i,j]+c['dt']*(2*math.exp(-((z-mu)/sigma)**2/2)-1)))
            np.testing.assert_allclose(result,expected,rtol=0,atol=2e-14)
    c=config('multi-lenia',dict(width=11,height=9,radius=3,coupling=0.,mu2=.15,sigma2=.025))
    aa,bb=multi_step(a,a,c,f);np.testing.assert_array_equal(aa,bb)


def test_smoothlife_scalar_oracle():
    h,w=9,11;c=config('smoothlife',dict(height=h,width=w,inner_radius=1,outer_radius=3,dt=.4));a=np.random.default_rng(4).random((h,w))
    # Construct raw disk and ring weights independently using signed offsets.
    weights=[]
    for dy in range(-3,4):
        for dx in range(-3,4):
            r=math.hypot(dy,dx);i=max(0,min(1,1.5-r));o=max(0,min(1,3.5-r))-i
            weights.append((dy,dx,i,o))
    si=sum(z[2] for z in weights);so=sum(z[3] for z in weights);expected=np.empty_like(a)
    def sig(x,t,s):return 1/(1+math.exp(-4*(x-t)/s))
    for y,x in np.ndindex(a.shape):
        m=sum(a[(y+dy)%h,(x+dx)%w]*i for dy,dx,i,o in weights)/si
        n=sum(a[(y+dy)%h,(x+dx)%w]*o for dy,dx,i,o in weights)/so
        f=sig(m,.5,c['alpha_m']);lo=(1-f)*c['birth_low']+f*c['survive_low'];hi=(1-f)*c['birth_high']+f*c['survive_high']
        target=sig(n,lo,c['alpha_n'])*(1-sig(n,hi,c['alpha_n']));expected[y,x]=(1-c['dt'])*a[y,x]+c['dt']*target
    np.testing.assert_allclose(smooth_step(a,c),expected,rtol=0,atol=2e-14)
    i,o,fi,fo=smooth_kernels(h,w,1,3)
    for k in (i,o):assert k.sum()==pytest.approx(1) and np.all(k>=0) and not k.flags.writeable


def test_gray_scott_scalar_and_equilibrium():
    c=config('reaction-diffusion',dict(width=7,height=5,dt=.5));g=np.random.default_rng(42);u=g.random((5,7));v=g.random((5,7));a,b=gray_scott(u,v,c)
    for y,x in np.ndindex(u.shape):
        def lap(z):return z[(y+1)%5,x]+z[(y-1)%5,x]+z[y,(x+1)%7]+z[y,(x-1)%7]-4*z[y,x]
        reaction=u[y,x]*v[y,x]**2
        for actual,old,change in ((a,u,c['diffusion_u']*lap(u)-reaction+c['feed']*(1-u[y,x])),(b,v,c['diffusion_v']*lap(v)+reaction-(c['feed']+c['kill'])*v[y,x])):
            assert actual[y,x]==pytest.approx(min(1,max(0,old[y,x]+c['dt']*change)),abs=2e-15)
    a,b=gray_scott(np.ones_like(u),np.zeros_like(v),c);assert np.all(a==1) and np.all(b==0)


def scalar_flock(pos,vel,c):
    h,w=c['height'],c['width'];box=(h,w);expected=[]
    for i in range(len(pos)):
        near=[];close=[]
        for j in range(len(pos)):
            if i==j:continue
            delta=[]
            for k,dim in enumerate(box):
                d=pos[j,k]-pos[i,k]
                if d>=dim/2:d-=dim
                elif d< -dim/2:d+=dim
                delta.append(d)
            dist=sum(d*d for d in delta)
            if dist<=c['perception']**2:
                near.append((delta,vel[j]-vel[i]))
                if 0<dist<c['separation_radius']**2:close.append([-d/max(dist,1e-12) for d in delta])
        new=[]
        for k in range(2):
            v=vel[i,k]+c['cohesion']*sum(a[k] for a,b in near)/max(1,len(near))+c['alignment']*sum(b[k] for a,b in near)/max(1,len(near))+c['separation']*sum(a[k] for a in close)/max(1,len(close));new.append(v)
        speed=math.hypot(*new);expected.append([v*min(1,c['speed_limit']/max(speed,1e-15)) for v in new])
    v=np.asarray(expected).reshape(-1,2);return (pos+v)%box,v


@pytest.mark.parametrize('n',[0,1,12,65])
def test_boids_oracle(n):
    c=config('boids',dict(width=16,height=20,boid_count=n,perception=8.,separation_radius=3.));g=np.random.default_rng(7)
    pos=g.random((n,2))*[20,16];vel=g.uniform(-.5,.5,(n,2))
    if n>=12:pos[:4]=[[0,.1],[0,15.9],[0,.1],[10,.1]] # wraps, coincident, half-box
    a,b=boid_step(pos,vel,c);x,y=scalar_flock(pos,vel,c)
    np.testing.assert_allclose(a,x,atol=2e-13,rtol=0);np.testing.assert_allclose(b,y,atol=2e-13,rtol=0)
    assert np.all((a>=0)&(a<[20,16])) and np.all(np.linalg.norm(b,axis=1)<=c['speed_limit']+1e-12)
    assert boid_field(a,20,16).sum()==pytest.approx(1 if n else 0)


def test_boid_dense_bound_and_invariance():
    c=config('boids',dict(width=32,height=32,boid_count=1024,perception=8.));s=initialize('boids',c,42);s.arrays['flock_pos'][:]=[1,1];s.arrays['flock_vel'][:]=[.5,.25];step(s)
    np.testing.assert_array_equal(s.arrays['flock_vel'],np.broadcast_to([.5,.25],(1024,2)))
    assert metrics(s)['polarization']==pytest.approx(1.)
    assert s.arrays['field'].sum()==1


@pytest.mark.parametrize('name',NEW)
def test_advanced_replay_and_render(name):
    model,c=preset(name,dict(width=32,height=32));a=initialize(model,c,42)
    for _ in range(25):step(a)
    b=restore(checkpoint(a))
    for _ in range(40):step(a);step(b)
    for key in a.arrays:
        np.testing.assert_array_equal(a.arrays[key],b.arrays[key]);assert np.isfinite(a.arrays[key]).all()
    assert a.extra==b.extra and {k:g.bit_generator.state for k,g in a.rng.items()}=={k:g.bit_generator.state for k,g in b.rng.items()}
    assert np.all((a.arrays['field']>=0)&(a.arrays['field']<=c.get('rmax',1)))
    view=snapshot(a);assert view['model']==model and view['tick']==65
    im=Image.open(io.BytesIO(png(a)));assert im.size==(160,160)
    if model=='evolution':assert abs(metrics(a)['residual'])<1e-8


def prepared(mating='sexual',encoding='fixed8',cap=3,lineage_limit=30):
    s=initialize('evolution',dict(width=3,height=3,population=2,predators=0,cap=cap,regrowth=0,intake=0,metabolism=0,move_cost=0,mutation_p=0,mating=mating,encoding=encoding,offspring_energy=1.,overhead=.2,lineage_limit=lineage_limit),1)
    a=s.arrays;a['pos'][:]=[1,1];a['energy'][:]=10;a['genes'][:]=[[0,0,0,0,0],[1,1,1,1,0]]
    if encoding=='fixed8':a['alleles'][:]=encode(a['genes']);a['genes'][:]=decode(a['alleles'])
    return s


@pytest.mark.parametrize('encoding',['fixed8','real'])
def test_sexual_birth_and_ledger(encoding):
    s=prepared(encoding=encoding);before=s.arrays['energy'].sum();old=s.arrays['genes'].copy();step(s);a=s.arrays
    assert len(a['id'])==3 and set([int(a['parent'][-1]),s.extra['second_parents'][-1]])=={0,1}
    assert a['depth'][-1]==1 and a['age'][-1]==0 and a['energy'][-1]==1
    assert a['energy'][:2].tolist()==pytest.approx([9.4,9.4]) and a['energy'].sum()==pytest.approx(before-.2)
    assert np.all((a['genes'][-1]==old[0])|(a['genes'][-1]==old[1]))
    assert s.extra['mutations']==0 and abs(metrics(s)['residual'])<1e-10 and metrics(s)['sexual_births_total']==1
    restore(checkpoint(s))
    # Saturation must not charge energy.
    energy=a['energy'].copy();step(s);np.testing.assert_array_equal(a['energy'],energy)


def test_clonal_encoding_mutation_and_rollback():
    for encoding in ('real','fixed8'):
        s=prepared(mating='asexual',encoding=encoding);step(s);a=s.arrays;assert s.extra['second_parents'][-1]==-1;np.testing.assert_array_equal(a['genes'][-1],a['genes'][a['parent'][-1]])
    s=prepared(lineage_limit=2);before=checkpoint(s)
    with pytest.raises(ValueError,match='lineage'):step(s)
    assert checkpoint(s)==before
    s=prepared();s.cfg['mutation_p']=1.;step(s);assert s.extra['mutations']==5
    np.testing.assert_array_equal(s.arrays['genes'],decode(s.arrays['alleles']))


def test_pairing_roles_capacity_and_fertility():
    eligible=np.arange(6);roles=np.array([0,0,1,1,0,1]);cells=np.array([0,0,0,0,1,1]);g=np.random.default_rng(4)
    pairs=mating_pairs(eligible,roles,cells,10,g);assert {frozenset(p) for p in pairs}=={frozenset((0,1)),frozenset((2,3))}
    assert mating_pairs(eligible,roles,cells,0,g).shape==(0,2)
    s=initialize('evolution',dict(width=8,height=8,population=0,regrowth=.1,resource_contrast=1),42);s.arrays['field'][:]=0;step(s)
    np.testing.assert_allclose(s.arrays['field'],.1*fertility(8,8,1));assert s.arrays['field'][0,0]==pytest.approx(.2);assert s.arrays['field'][0,4]==pytest.approx(0.)
    assert metrics(s)['residual']==pytest.approx(0.) and s.extra['ledger']['regrowth']==pytest.approx(6.4)


def test_legacy_homogeneous_clonal_equivalence():
    a=initialize('genetics',dict(width=16,height=16,population=70,predators=15),42)
    b=initialize('evolution',dict(**a.cfg,mating='asexual',encoding='real',resource_contrast=0.),42)
    for _ in range(100):
        step(a);step(b)
        for k in a.arrays:np.testing.assert_array_equal(a.arrays[k],b.arrays[k])
        for k in a.extra:assert a.extra[k]==b.extra[k]
        assert {k:g.bit_generator.state for k,g in a.rng.items()}=={k:g.bit_generator.state for k,g in b.rng.items()}


@pytest.mark.parametrize('model,cfg',[('reaction-diffusion',{'dt':1.}),('smoothlife',{'inner_radius':12}),('smoothlife',{'birth_low':.9}),('multi-lenia',{'coupling':1.1}),('boids',{'boid_count':1025}),('boids',{'perception':65.}),('evolution',{'mating':'unknown'}),('evolution',{'encoding':'arbitrary'}),('evolution',{'resource_contrast':float('nan')}),('smoothlife',{'smooth_seed':'bad'}),('reaction-diffusion',{'spot_count':65})])
def test_invalid_advanced_configs(model,cfg):
    with pytest.raises(ValueError):config(model,cfg)


@pytest.mark.parametrize('name,key,alter',[('lenia-duet','channel_b',lambda a:a.fill(np.nan)),('gray-scott','channel_u',lambda a:a.fill(2)),('boid-flock','flock_vel',lambda a:a.fill(1e6)),('boid-flock','field',lambda a:a.fill(0)),('evolution-islands','alleles',lambda a:a.__setitem__((0,0),int(a[0,0])^1))])
def test_semantic_checkpoint_attacks(name,key,alter):
    m,c=preset(name);s=initialize(m,c,42);alter(s.arrays[key]);b=checkpoint(s) # recalculates hashes, so semantic rather than integrity validation
    with pytest.raises(ValueError):restore(b)


def test_secondary_lineage_attack():
    s=prepared();step(s);s.extra['second_parents'][-1]=int(s.arrays['parent'][-1])
    with pytest.raises(ValueError,match='second parent'):restore(checkpoint(s))


def test_api_new_presets_and_artifacts(tmp_path):
    with TestClient(app) as client:
        for name in NEW:
            response=client.post('/api/command',json={'command':'reset','preset':name,'seed':42,'config':{'width':32,'height':32}});assert response.status_code==200
            state=response.json();response=client.post('/api/command',json={'command':'step','session':state['session']});assert response.status_code==200 and response.json()['tick']==1
            cp=client.get('/api/checkpoint').content;assert restore(cp).tick==1;assert client.get('/api/png').status_code==200;assert client.post('/api/checkpoint',content=cp).status_code==200
    s=prepared();out=tmp_path/'sexual';run(s,1,out,1)
    import csv
    rows=list(csv.DictReader((out/'lineage.csv').open()));assert rows[-1]['second_parent'] in ('0','1')
    assert rows[0]['offspring_count']==rows[1]['offspring_count']=='1'


def test_v1_checkpoint_fixture_compatibility():
    """Fixtures generated by the unmodified v1 source, not the new encoder."""
    import base64
    from pathlib import Path
    fixture=json.loads((Path(__file__).parent/'fixtures'/'v1-checkpoints.json').read_text())
    for case in fixture['cases']:
        a=restore(base64.b64decode(case['before']));b=restore(base64.b64decode(case['after']))
        assert a.model==b.model==case['model'] and a.tick==5 and b.tick==10
        for _ in range(5):step(a)
        for k,v in a.arrays.items():
            if v.dtype.kind=='f':np.testing.assert_allclose(v,b.arrays[k],atol=1e-12,rtol=0)
            else:np.testing.assert_array_equal(v,b.arrays[k])
        assert a.tick==b.tick
        assert {k:g.bit_generator.state for k,g in a.rng.items()}=={k:g.bit_generator.state for k,g in b.rng.items()}
        if 'ledger' in a.extra:
            assert {k:v for k,v in a.extra.items() if k!='ledger'}=={k:v for k,v in b.extra.items() if k!='ledger'}
            for k,v in a.extra['ledger'].items():assert v==pytest.approx(b.extra['ledger'][k],abs=1e-12)
        else:assert a.extra==b.extra


def test_smoothlife_palette_no_uint8_wrap():
    from aetherlife.storage import render
    s=initialize('smoothlife',dict(width=32,height=32),42)
    s.arrays['field'][:]=1.
    rgb=np.array(render(s,scale=1));assert np.all(rgb==[109,192,255])
    s.arrays['field'][:]=0.
    assert np.all(np.array(render(s,scale=1))==[9,17,30])
    s.arrays['field'][:]=.25
    rgb=np.array(render(s,scale=1));assert np.all(rgb==[59,104,142])
