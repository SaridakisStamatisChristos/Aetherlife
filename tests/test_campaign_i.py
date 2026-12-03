"""Differential, replay, failure and ordered-process tests for Campaign I."""
import hashlib
import importlib.util
import json
from pathlib import Path
import numpy as np
import pytest
from aetherlife.acceleration import life, hardware, resolve, boids, _native
from aetherlife.advanced import boid_step
from aetherlife.models import life_reference, life_step, initialize, step, metrics
from aetherlife.storage import checkpoint, load
from aetherlife.experiments import sweep
from aetherlife.research import discover, hypotheses, read_plan
from aetherlife.parallel import worker_count, Batch

ROOT=Path(__file__).resolve().parents[1]


def available():
    out=['vectorized']
    if _native() is not None:out+=['native','scalar']
    if importlib.util.find_spec('numba') is not None:out+=['numba']
    if hardware()['cuda_devices']>0:out+=['cuda']
    return out


@pytest.mark.parametrize('boundary',['torus','dead'])
def test_exhaustive_binary(boundary):
    backends=[b for b in available() if b!='cuda']
    for mask in range(512):
        a=np.array([(mask>>i)&1 for i in range(9)],np.uint8).reshape(3,3)
        for birth,survive in [([3],[2,3]),([0,2,6,8],[0,8])]:
            ref=life_reference(a,birth,survive,boundary)
            for b in backends:np.testing.assert_array_equal(life(a,birth,survive,boundary,b),ref)


@pytest.mark.parametrize('width',[3,15,16,17,31,32,33,65,257,1024])
def test_rectangular_and_simd_tail(width):
    g=np.random.default_rng(width);a=g.integers(0,2,(19,width),dtype=np.uint8)
    for boundary in ('torus','dead'):
        for b,s in [([],[]),(list(range(9)),list(range(9))),([0,3,6,8],[1,2,8])]:
            expected=life_step(a,b,s,boundary)
            for backend in available():np.testing.assert_array_equal(life(a,b,s,boundary,backend),expected)
    assert a.dtype==np.uint8


def test_maximum_and_strided():
    a=np.random.default_rng(42).integers(0,2,(1024,1024),dtype=np.uint8)
    for v in (a,a[::2,::-2]):
        ref=life_step(v,[3],[2,3],'torus')
        for backend in available():np.testing.assert_array_equal(life(v,[3],[2,3],'torus',backend),ref)


def test_native_buffer_validation():
    n=_native()
    if n is None:
        with pytest.raises(ValueError,match='unavailable'):resolve('native')
        return
    a=np.zeros((5,5),np.uint8);o=np.empty((3,3),np.uint8)
    for args in [(a,o,2,3,8,12,1),(a,o,3,4,8,12,1),(a,o,3,3,512,12,1),(a,a.ravel()[:9],3,3,8,12,1)]:
        with pytest.raises(ValueError):n.stencil(*args)
    a[0,0]=255
    with pytest.raises(ValueError,match='binary'):n.stencil(a,o,3,3,8,12,1)


@pytest.mark.parametrize('bad',[np.zeros((3,3),float),np.full((3,3),2,np.uint8),np.zeros((2,3),np.uint8)])
def test_reject_invalid_fields(bad):
    with pytest.raises(ValueError):life(bad,[3],[2,3],'torus','vectorized')


def test_hardware_and_explicit_unavailable(monkeypatch):
    h=hardware();assert h['auto_backend'] in ('native','vectorized') and 1<=h['auto_workers']<=4
    monkeypatch.setenv('AETHERLIFE_BACKEND','unknown')
    with pytest.raises(ValueError):resolve()
    if not h['cuda_devices']:
        with pytest.raises(ValueError,match='CUDA unavailable'):resolve('cuda')


def test_exact_backend_switch_checkpoint(tmp_path,monkeypatch):
    s=initialize('life',dict(width=65,height=33),123);ref=initialize('life',s.cfg,123)
    monkeypatch.setenv('AETHERLIFE_BACKEND','numpy')
    for _ in range(30):step(ref)
    for i,b in enumerate(available()):
        x=initialize('life',s.cfg,123);monkeypatch.setenv('AETHERLIFE_BACKEND',b)
        for _ in range(13):step(x)
        p=tmp_path/f'{i}.npz';p.write_bytes(checkpoint(x));x=load(p)
        monkeypatch.setenv('AETHERLIFE_BACKEND','numpy')
        for _ in range(17):step(x)
        assert checkpoint(x)==checkpoint(ref)


@pytest.mark.parametrize('n',[0,1,2,63,64,65,180,1024])
def test_boids_jit_differential(n,monkeypatch):
    if importlib.util.find_spec('numba') is None:
        monkeypatch.setenv('AETHERLIFE_BOIDS_BACKEND','numba')
        with pytest.raises(ValueError,match='Numba unavailable'):
            boids(np.zeros((0,2)),np.zeros((0,2)),{})
        return
    monkeypatch.setenv('AETHERLIFE_BOIDS_BACKEND','numba')
    s=initialize('boids',dict(boid_count=n,width=31,height=27),42);p=s.arrays['flock_pos'];v=s.arrays['flock_vel']
    if n>=2:p[0]=[0.,0.];p[1]=[13.5,15.5];v[:2]=0.
    if n>=3:p[2]=p[0]
    q,u=p.copy(),v.copy()
    for _ in range(10 if n<1024 else 3):
        p,v=boid_step(p,v,s.cfg);q,u=boids(q,u,s.cfg)
        np.testing.assert_array_equal(p,q);np.testing.assert_array_equal(v,u)


def test_ordered_batch():
    with Batch(2) as batch:assert list(batch.ordered(abs,[-4,3,-2,1]))==[4,3,2,1]
    assert worker_count(1)==1 and 1<=worker_count(0)<=4
    for n in (-1,9,True,1.5):
        with pytest.raises(ValueError):worker_count(n)


def payloads(path):
    return {p.relative_to(path).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in path.rglob('*') if p.is_file() and p.name!='manifest.json'}


def test_parallel_sweep(tmp_path):
    a,b=tmp_path/'a',tmp_path/'b';params=('forager-meadow','regrowth',[.01,.04],[8,2,9],20)
    kw={'overrides':{'width':16,'height':16,'population':20,'cap':50}}
    assert sweep(*params,a,**kw)==sweep(*params,b,workers=2,**kw)
    assert payloads(a)==payloads(b)
    assert json.loads((b/'manifest.json').read_text())['workers']==2


def test_parallel_cancellation_retains_wave(tmp_path):
    count=[];out=tmp_path/'partial'
    sweep('life-highlife','density',[.1,.2],[1,2,3,4],5,out,workers=2,
          overrides={'width':16,'height':16},cancel=lambda:bool(count),progress=lambda n,total:count.append(n))
    m=json.loads((out/'manifest.json').read_text());assert m['status']=='cancelled' and m['completed']==2
    assert count==[1,2] and len(list(out.glob('condition-*')))==2


def test_parallel_discovery_and_hypotheses(tmp_path):
    for fn,name in [(discover,'discovery'),(hypotheses,'hypotheses')]:
        plan=read_plan(ROOT/'examples'/'plans'/f'{name}.json');plan['steps']=5
        if name=='discovery':plan['evaluations']=4
        a,b=tmp_path/(name+'1'),tmp_path/(name+'2')
        assert fn(plan,a)==fn(plan,b,workers=2)
        assert payloads(a)==payloads(b)
        assert json.loads((b/'manifest.json').read_text())['workers']==2


def test_worker_failure_is_visible():
    with Batch(2) as batch:
        jobs=batch.ordered(int,['3','not-an-integer','5'])
        assert next(jobs)==3
        with pytest.raises(ValueError):next(jobs)


def test_wrong_model_backend_cli(tmp_path,capsys):
    from aetherlife.cli import main
    out=tmp_path/'wrong'
    with pytest.raises(SystemExit) as exc:
        main(['run','--preset','forager-meadow','--backend','cuda','--steps','1','--out',str(out)])
    assert exc.value.code==2 and not out.exists()
    assert 'only to Life' in capsys.readouterr().err


def test_boids_checkpoint_cross_backend(tmp_path,monkeypatch):
    if importlib.util.find_spec('numba') is None:return  # absence covered above
    for seed in range(4):
        cfg=dict(boid_count=65,width=31,height=27,perception=8.125,separation_radius=2.17)
        a=initialize('boids',cfg,seed);b=initialize('boids',cfg,seed)
        monkeypatch.setenv('AETHERLIFE_BOIDS_BACKEND','numpy')
        for _ in range(40):step(a)
        monkeypatch.setenv('AETHERLIFE_BOIDS_BACKEND','numba')
        for _ in range(17):step(b)
        p=tmp_path/f'{seed}.npz';p.write_bytes(checkpoint(b));b=load(p)
        for _ in range(23):step(b)
        for key in a.arrays:assert a.arrays[key].tobytes()==b.arrays[key].tobytes()
        assert a.tick==b.tick and a.extra==b.extra and metrics(a)==metrics(b)
        assert {k:g.bit_generator.state for k,g in a.rng.items()}=={k:g.bit_generator.state for k,g in b.rng.items()}


def test_manifest_backend_provenance(tmp_path,monkeypatch):
    from aetherlife.storage import run
    monkeypatch.setenv('AETHERLIFE_BACKEND','vectorized')
    out=tmp_path/'life';run(initialize('life',dict(width=8,height=8),1),3,out)
    m=json.loads((out/'manifest.json').read_text());assert m['life_backend']=='vectorized' and m['backend_details']=={'numpy':np.__version__}
    if _native():
        monkeypatch.setenv('AETHERLIFE_BACKEND','native')
        out=tmp_path/'native';run(initialize('life',dict(width=8,height=8),1),3,out)
        m=json.loads((out/'manifest.json').read_text());assert m['life_backend']=='native' and len(m['backend_details']['extension_sha256'])==64
