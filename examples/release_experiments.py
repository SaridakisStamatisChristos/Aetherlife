"""Predeclared release experiments; all raw runs and matched replicate rows saved."""
import sys,json
from pathlib import Path
from aetherlife.models import initialize,step
from aetherlife.core import preset
from aetherlife.storage import run,csv_write,json_write
from aetherlife.experiments import sweep
from aetherlife.cli import export

def main(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    for pattern in ['blinker','glider']:
        model,c=preset('life-classics',dict(width=32,height=32,pattern=pattern));run(initialize(model,c,42),12,root/pattern,1)
    sweep('lenia-rings','mu',[.12,.15],[1,2,3],100,root/'lenia',overrides={'width':64,'height':64,'radius':9})
    sweep('scarcity-evolution','regrowth',[.01,.08],[1,2,3,4,5],100,root/'scarcity',overrides={'width':48,'height':48,'population':100,'cap':1000})
    sweep('mutation-control','mutation_p',[0,.2],[1,2,3,4,5],100,root/'mutation',overrides={'width':48,'height':48,'population':100,'cap':1000})
    rows=[]
    for predators in [0,20]:
        for seed in [1,2,3,4,5]:
            m,c=preset('predator-prey',dict(width=48,height=48,population=100+predators,predators=predators,cap=1000));r=run(initialize(m,c,seed),100,root/f'predators-{predators}-seed-{seed}');rows.append(dict(condition=predators,seed=seed,**r))
    csv_write(root/'predator-replicates.csv',rows)
    m,c=preset('predator-prey',dict(width=96,height=96,population=250,predators=30,cap=1500));run(initialize(m,c,42),120,root/'film-demo',2,style='documentary')
    import shutil
    if shutil.which('ffmpeg'):export(root/'film-demo','mp4',24)
    json_write(root/'methodology.json',dict(command='python -m examples.release_experiments <new-directory>',seed_sets='fixed in source before execution',limitation='toy model, no inference of adaptation or statistical significance; matched founder positions and genes for predator comparison'))
if __name__=='__main__':main(sys.argv[1])
