import itertools
import numpy as np
import pytest
from aetherlife.models import *
from aetherlife.core import config

@pytest.mark.parametrize('boundary',['dead','torus'])
@pytest.mark.parametrize('birth',[(3,),(3,6)])
def test_exhaustive(boundary,birth):
    for bits in itertools.product((0,1),repeat=9):
        a=np.array(bits,np.uint8).reshape(3,3)
        assert np.array_equal(life_step(a,birth,(2,3),boundary),life_reference(a,birth,(2,3),boundary))

def test_patterns():
    s=initialize('life',{'width':16,'height':16,'pattern':'glider'},1); old=s.arrays['field'].copy()
    for _ in range(4):step(s)
    assert np.array_equal(s.arrays['field'],np.roll(old,(1,1),(0,1)))
    a=np.zeros((7,7),np.uint8);a[2,2:5]=1
    assert np.array_equal(life_step(life_step(a)),a)
    a[:]=0;a[2:4,2:4]=1;assert np.array_equal(life_step(a),a)

def test_lenia():
    k,f=kernel(9,11,3,.5,.15);assert abs(k.sum()-1)<1e-14
    a=np.random.default_rng(42).random((9,11)); assert np.allclose(np.fft.irfft2(np.fft.rfft2(a)*f,s=a.shape,axes=(0,1)),direct_convolution(a,k),atol=1e-13)
    impulse=np.zeros_like(a);impulse[0,0]=1;assert np.allclose(np.fft.irfft2(np.fft.rfft2(impulse)*f,s=a.shape,axes=(0,1)),k,atol=1e-13)
    s=initialize('lenia',{'width':32,'height':32,'radius':5},2)
    for _ in range(200):step(s);assert np.isfinite(s.arrays['field']).all();assert ((s.arrays['field']>=0)&(s.arrays['field']<=1)).all()

@pytest.mark.parametrize('n,pred',[(0,0),(100,20),(1000,500)])
def test_ecology(n,pred):
    s=initialize('genetics',{'width':8,'height':8,'population':n,'predators':pred,'cap':1000},2)
    for _ in range(80):
        step(s);a=s.arrays;assert abs(s.extra['ledger']['residual'])<1e-8;assert len(set(a['id']))==len(a['id'])<=1000;assert (a['energy']>=0).all();assert (a['field']>=0).all();assert ((a['genes']>=0)&(a['genes']<=1)).all()
    for i,p,t,d,r in s.extra['lineage']:
        if p>=0: assert p<i and s.extra['lineage'][p][3]+1==d

def test_zero_mutation_and_behavior():
    g=np.array([[0.,.5,1.,.1,.2]]);child,n=mutate(g,np.random.default_rng(4),0,1);assert n==0 and np.array_equal(child,g)
    cfg={'width':8,'height':8,'population':20,'cap':20,'metabolism':0.,'move_cost':0.};a=initialize('ecology',cfg,9);b=initialize('ecology',cfg,9);a.arrays['genes'][:,4]=0;b.arrays['genes'][:,4]=1;a.arrays['genes'][:,2]=1;b.arrays['genes'][:,2]=1;old=a.arrays['pos'].copy();step(a);step(b);assert np.array_equal(a.arrays['pos'],old);assert not np.array_equal(b.arrays['pos'],old)

@pytest.mark.parametrize('bad',[{'width':True},{'width':2},{'density':float('nan')},{'unknown':0},{'birth':[9]}])
def test_bad(bad):
    with pytest.raises(ValueError):config('life',bad)
