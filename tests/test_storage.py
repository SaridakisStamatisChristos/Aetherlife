import numpy as np
import pytest
from aetherlife.models import initialize,step
from aetherlife.storage import checkpoint,restore,run

@pytest.mark.parametrize('model,cfg',[('life',{}),('lenia',{'radius':5}),('ecology',{'population':60,'predators':10}),('genetics',{'population':60})])
def test_replay(model,cfg):
    a=initialize(model,{'width':24,'height':24,**cfg},33)
    for _ in range(20):step(a)
    b=restore(checkpoint(a))
    for _ in range(15):step(a);step(b)
    for k in a.arrays: assert np.array_equal(a.arrays[k],b.arrays[k])
    assert a.extra==b.extra
    assert {k:g.bit_generator.state for k,g in a.rng.items()}=={k:g.bit_generator.state for k,g in b.rng.items()}

def test_malformed():
    for b in (b'',b'not an archive'):
        with pytest.raises(ValueError):restore(b)

def test_run(tmp_path):
    a=initialize('life',{'width':16,'height':16},1);out=tmp_path/'run';run(a,4,out,2)
    assert (out/'preview.png').read_bytes().startswith(b'\x89PNG');assert len(list((out/'frames').glob('*.png')))==3
    with pytest.raises(FileExistsError):run(a,1,out)
