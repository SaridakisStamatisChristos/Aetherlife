"""Produce actual clean scientific films and validated narration handoffs.

Source runs are fresh deterministic simulations. The optional previous research
root may point at a complete Campaign I scientific run, for briefing its results.
No external renderer, API, TTS or GPU is necessary.
"""
import argparse
import json
from pathlib import Path
from aetherlife.core import preset
from aetherlife.models import initialize
from aetherlife.storage import run,json_write
from aetherlife.cinema import produce
from aetherlife.brief import brief
from aetherlife.experiments import sweep


def main(root,research=None):
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    specifications=[
        ('reaction-diffusion','gray-scott-garden',1000,20,'landscape',0,500,1000),
        ('evolution','evolution-islands',160,4,'portrait',0,80,160),
    ];reports={}
    for name,p,steps,stride,fmt,a,b,c in specifications:
        m,cfg=preset(p);source=root/(name+'-source');run(initialize(m,cfg,42),steps,source,stride)
        plan=dict(schema=1,format=fmt,fps=24,shots=[
            dict(first_tick=a,last_tick=b,frames=96,camera_start=[.5,.5,1.],camera_end=[.5,.5,1.35]),
            dict(first_tick=b,last_tick=c,frames=96,camera_start=[.5,.5,1.35],camera_end=[.65,.42,1.8]),
        ])
        json_write(root/(name+'-plan.json'),plan)
        out=root/(name+'-cinema');manifest=produce(source,out,plan,video=True)
        reports[name]={'model':m,'summary':json.loads((source/'summary.json').read_text()),'video':manifest['video'],'source_manifest_sha256':manifest['source_manifest_sha256'],'scene_sha256':manifest['checksums']['scene-interchange.json']}
    source=root/'sweep-source';sweep('scarcity-evolution','regrowth',[.01,.08],[1,2,3],50,source,overrides=dict(width=32,height=32,population=80,cap=300))
    reports['sweep']=brief(source,root/'sweep-brief','alive')
    if research is not None:
        research=Path(research)
        for kind in ('discovery','hypotheses'):
            reports[kind]=brief(research/(kind+'-serial'),root/(kind+'-brief'))
    json_write(root/'report.json',reports)
    return reports

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out');p.add_argument('--research');a=p.parse_args();main(a.out,a.research)
