import json
from pathlib import Path
import pytest
from aetherlife.core import PRESETS,preset,config
from aetherlife.models import initialize,step
from aetherlife.storage import png
from PIL import Image
import io
@pytest.mark.parametrize('name',PRESETS)
def test_preset_artifacts(name):
    p=json.loads((Path(__file__).parents[1]/'presets'/f'{name}.json').read_text());m,c=preset(name);assert p['schema']==1 and p['preset']==name and p['model']==m and p['config']==c
    s=initialize(m,c,p['seed']);step(s);assert s.tick==1

def test_render_and_large_number():
    with pytest.raises(ValueError):config('life',{'density':10**400})
    s=initialize('ecology',{'population':5},42);b=png(s,'documentary');im=Image.open(io.BytesIO(b));assert im.size==(1280,720)
