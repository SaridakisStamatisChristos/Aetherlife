"""Validated configuration and explicit simulation state. No I/O."""
from dataclasses import dataclass
import math, json, hashlib
import numpy as np

DEFAULTS = dict(width=128,height=128,boundary='torus',pattern='random',density=.24,
    birth=[3],survival=[2,3],radius=13,ring_center=.5,ring_width=.15,mu=.15,sigma=.025,dt=.1,
    population=250,predators=0,cap=10000,regrowth=.03,rmax=1.,intake=.25,
    metabolism=.07,move_cost=.025,lifespan=400,offspring_energy=1.,overhead=.1,
    efficiency=.7,mutation_p=.1,mutation_sigma=.08,lineage_limit=100000)
MODELS=('life','lenia','ecology','genetics')
FIELDS={
 'life': 'boundary pattern density birth survival',
 'lenia': 'radius ring_center ring_width mu sigma dt',
 'ecology': 'boundary population predators cap regrowth rmax intake metabolism move_cost lifespan offspring_energy overhead efficiency mutation_p mutation_sigma lineage_limit',
 'genetics': 'boundary population predators cap regrowth rmax intake metabolism move_cost lifespan offspring_energy overhead efficiency mutation_p mutation_sigma lineage_limit'}

def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi: raise ValueError(f'expected integer {lo}..{hi}: {v!r}')
    return v

def number(v,lo,hi):
    if type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v): raise ValueError(f'expected finite number {lo}..{hi}: {v!r}')
    return float(v)

def config(model, overrides=None):
    if model not in MODELS: raise ValueError('unknown model')
    if overrides is None: overrides={}
    if not isinstance(overrides,dict): raise ValueError('config must be object')
    keys=['width','height']+FIELDS[model].split()
    if set(overrides)-set(keys): raise ValueError('unknown config keys: '+str(set(overrides)-set(keys)))
    c={k:overrides.get(k,DEFAULTS[k]) for k in keys}
    for k in ('width','height'): integer(c[k],3,1024 if model=='life' else 512)
    if 'boundary' in c and c['boundary'] not in ('torus','dead'): raise ValueError('invalid boundary')
    if model=='life':
        if c['pattern'] not in ('random','classics','blinker','glider','empty'): raise ValueError('invalid pattern')
        if c['pattern']=='classics' and min(c['width'],c['height'])<16: raise ValueError('classics requires 16x16')
        if c['pattern']=='glider' and min(c['width'],c['height'])<5: raise ValueError('glider requires 5x5')
        number(c['density'],0,1)
        for k in ('birth','survival'):
            if not isinstance(c[k],list): raise ValueError('rule must be list')
            c[k]=sorted(set(integer(x,0,8) for x in c[k]))
    elif model=='lenia':
        integer(c['radius'],1,(min(c['width'],c['height'])-1)//2)
        for k,lo,hi in [('ring_center',0,1),('ring_width',1e-4,1),('mu',0,1),('sigma',1e-4,1),('dt',1e-6,1)]: number(c[k],lo,hi)
    else:
        integer(c['cap'],1,10000); integer(c['population'],0,c['cap']); integer(c['predators'],0,c['population']); integer(c['lifespan'],1,100000); integer(c['lineage_limit'],c['population'],1000000)
        for k in ('regrowth','rmax','intake','metabolism','move_cost','offspring_energy','overhead'): number(c[k],1e-6 if k in ('rmax','offspring_energy') else 0,100)
        for k in ('efficiency','mutation_p','mutation_sigma'): number(c[k],0,1)
    return c

def canonical(x): return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x): return hashlib.sha256(canonical(x).encode()).hexdigest()

@dataclass
class State:
    model: str
    cfg: dict
    seed: int
    tick: int
    arrays: dict
    rng: dict
    extra: dict


def streams(seed):
    integer(seed,0,2**64-1)
    return {name:np.random.Generator(np.random.PCG64(np.random.SeedSequence([seed,i]))) for i,name in enumerate(('init','move','birth','predation','mutation'))}

PRESETS={
 'life-classics':('life',{'pattern':'classics'}), 'life-highlife':('life',{'birth':[3,6]}),
 'lenia-rings':('lenia',{}), 'forager-meadow':('ecology',{}),
 'predator-prey':('ecology',{'predators':40}), 'scarcity-evolution':('genetics',{'regrowth':.01}),
 'mutation-control':('genetics',{'mutation_p':0.})}

def preset(name,overrides=None):
    if name not in PRESETS: raise ValueError('unknown preset')
    if overrides is not None and not isinstance(overrides,dict): raise ValueError('config must be object')
    model,c=PRESETS[name]; return model,config(model,{**c,**(overrides or {})})
