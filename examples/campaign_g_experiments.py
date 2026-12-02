"""Predeclared Campaign G experiments. Run with a fresh output directory.

The two deterministic CA seeds are not random replicates; one initial condition
per configuration is deliberately reported. Other comparisons use matched seeds.
"""
from pathlib import Path
import sys
import shutil
from aetherlife.core import preset
from aetherlife.models import initialize
from aetherlife.storage import run, json_write
from aetherlife.experiments import sweep
from aetherlife.cli import export


def main(path):
    root=Path(path);root.mkdir(parents=True,exist_ok=False)
    specifications=[
        ('lenia-coupling','lenia-duet','coupling',[0.,.35,.8],[42],180,dict(width=64,height=64,radius=9)),
        ('smoothlife-dt','smoothlife-rings','dt',[.1,.5],[42],180,dict(width=64,height=64,inner_radius=3,outer_radius=8)),
        ('smoothlife-initialization','smoothlife-bloom','smooth_seed',['rings','patches'],[42],180,dict(width=64,height=64,inner_radius=3,outer_radius=9)),
        ('gray-scott-feed','gray-scott','feed',[.035,.055],[1,2,3],600,dict(width=96,height=96)),
        ('flock-alignment','boid-flock','alignment',[0.,.12],[1,2,3],100,dict(width=64,height=64,boid_count=120)),
        ('resource-contrast','evolution-islands','resource_contrast',[0.,.8],[1,2,3,4,5],160,dict(width=48,height=48,population=200,predators=20,cap=600)),
        ('mating-mode','evolution-islands','mating',['asexual','sexual'],[1,2,3,4,5],160,dict(width=48,height=48,population=200,predators=20,cap=600)),
        ('genotype-encoding','evolution-islands','encoding',['real','fixed8'],[1,2,3,4,5],160,dict(width=48,height=48,population=200,predators=20,cap=600)),
    ]
    json_write(root/'methodology.json',dict(command='python -m examples.campaign_g_experiments <new-directory>',comparisons=[dict(name=n,preset=p,key=k,values=v,seeds=s,steps=t,overrides=o) for n,p,k,v,s,t,o in specifications],interpretation='Exploratory toy-model comparisons. CA initial rings are deterministic and seed-independent; report n=1 per condition. Patch seed added after the initial ring-degeneration experiment; initialization comparison is explicitly exploratory. Matched seeds elsewhere; quantization changes expressed initial phenotype by design. No statistical significance or adaptation claim.'))
    for name,p,key,values,seeds,steps,overrides in specifications:
        sweep(p,key,values,seeds,steps,root/name,overrides=overrides)
    # Render one genuine clip of Gray–Scott pattern development, stride separate from FPS.
    m,c=preset('gray-scott-garden',dict(width=128,height=128));run(initialize(m,c,42),1000,root/'film-gray-scott',20,style='documentary')
    if shutil.which('ffmpeg'):export(root/'film-gray-scott','mp4',24)
    # Actual default-preset final frames for visual inspection, not illustrations.
    for name,steps in [('lenia-duet',80),('smoothlife-bloom',200),('smoothlife-rings',180),('gray-scott',1000),('gray-scott-garden',1000),('boid-flock',120),('evolution-islands',200),('evolution-clonal',200)]:
        m,c=preset(name);run(initialize(m,c,42),steps,root/('visual-'+name))

if __name__=='__main__':main(sys.argv[1])
