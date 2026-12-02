import io,json,zipfile
import numpy as np
import pytest
from aetherlife.models import initialize,step,mutate
from aetherlife.storage import checkpoint,restore,run
from aetherlife.experiments import sweep

def test_small_world_independent_accounting():
    # Scalar oracle: resource .6, 2 stationary foragers, 1 stationary predator;
    # uptake .3 each, prey 2.3, efficiency .5, costs .1 per survivor.
    s=initialize('ecology',dict(width=3,height=3,population=3,predators=1,cap=3,regrowth=0,intake=1.,metabolism=.1,efficiency=.5),1)
    a=s.arrays;a['field'][:]=0;a['field'][1,1]=.6;a['pos'][:]=[1,1];a['genes'][:,4]=0;a['genes'][:,3]=1
    step(s);assert s.arrays['field'][1,1]==pytest.approx(0);assert len(s.arrays['id'])==2
    assert s.arrays['energy'][s.arrays['role']==0][0]==pytest.approx(2.2);assert s.arrays['energy'][s.arrays['role']==1][0]==pytest.approx(3.05)
    assert s.extra['ledger']['predation_loss']==pytest.approx(1.15);assert s.extra['ledger']['metabolic_movement']==pytest.approx(.2)

def test_rollback_and_zero_mutation():
    s=initialize('genetics',dict(width=3,height=3,population=1,cap=2,lineage_limit=1,metabolism=0.,move_cost=0.),2);s.arrays['energy'][:]=10
    before=checkpoint(s)
    with pytest.raises(ValueError,match='lineage'):step(s)
    assert checkpoint(s)==before
    s.cfg['lineage_limit']=2;s.cfg['mutation_p']=0.;old=s.arrays['genes'].copy();step(s);assert len(s.arrays['id'])==2;assert np.array_equal(s.arrays['genes'][1],old[0]);assert s.extra['mutations']==0

def test_mutation_repeat_and_matched_founders():
    a=np.full((50,5),.5);x,n=mutate(a,np.random.default_rng(42),1,1);y,m=mutate(a,np.random.default_rng(42),1,1);assert n==m==250 and np.array_equal(x,y);assert np.all((x>=0)&(x<=1))
    a=initialize('ecology',{'population':30},42);b=initialize('ecology',{'population':40,'predators':10},42)
    assert np.array_equal(a.arrays['field'],b.arrays['field']);assert np.array_equal(a.arrays['genes'],b.arrays['genes'][:30]);assert np.array_equal(a.arrays['pos'],b.arrays['pos'][:30])

def test_checkpoint_attacks():
    s=initialize('life',{'width':8,'height':8},1);b=checkpoint(s)
    with np.load(io.BytesIO(b),allow_pickle=False) as z: m=z['metadata'];field=z['field'].copy()
    field[0,0]^=1;buf=io.BytesIO();np.savez(buf,metadata=m,field=field)
    with pytest.raises(ValueError,match='checksum'):restore(buf.getvalue())
    buf=io.BytesIO();np.savez(buf,metadata=m,field=np.array([object()]))
    with pytest.raises(ValueError):restore(buf.getvalue())
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:z.writestr('../outside.npy',b'bad')
    with pytest.raises(ValueError):restore(buf.getvalue())

def test_cancel_and_sweep(tmp_path):
    calls=0
    def cancel():
        nonlocal calls
        calls+=1;return calls>3
    out=tmp_path/'cancel';run(initialize('life',{},2),10,out,cancel=cancel);m=json.loads((out/'manifest.json').read_text());assert m['status']=='cancelled' and m['actual_steps']==3
    out=tmp_path/'sweep';rows=sweep('scarcity-evolution','regrowth',[.01,.04],[1,2],3,out,overrides={'width':12,'height':12,'population':20});assert json.loads((out/'manifest.json').read_text())['completed']==4;assert all(r['n']==2 for r in rows)
    with pytest.raises(ValueError):sweep('life-classics','density',[.1],[1,1],3,tmp_path/'bad')

def test_constant_lenia_and_kernel_symmetry():
    from aetherlife.models import kernel
    k,_=kernel(9,11,3,.6,.1); assert np.allclose(k,k[np.ix_((-np.arange(9))%9,(-np.arange(11))%11)])
    s=initialize('lenia',dict(width=11,height=9,radius=3,mu=.2,sigma=.1,dt=.1),1)
    for value in (0.,.2,.9):
        s.arrays['field'][:]=value;step(s);expected=np.clip(value+.1*(2*np.exp(-((value-.2)/.1)**2/2)-1),0,1);assert np.allclose(s.arrays['field'],expected,atol=1e-14)

def test_export_checksums(tmp_path):
    from aetherlife.cli import export
    out=tmp_path/'run';run(initialize('life',{'width':8,'height':8},1),2,out,1)
    p=export(out,'png',30);assert p.exists();assert 'export.png' in json.loads((out/'manifest.json').read_text())['checksums']
    (out/'frames'/'000001.png').write_bytes(b'changed')
    import shutil
    if shutil.which('ffmpeg'):
        with pytest.raises(ValueError,match='modified'):export(out,'mp4',30)
