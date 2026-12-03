"""Independent scalar measurement audit of complete K artifacts.

Uses the original model step as the simulation authority; no Observer,
quantizer, functional-probe implementation or K aggregation is imported.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path
import numpy as np
from aetherlife.core import config, preset, digest
from aetherlife.models import initialize, step
from aetherlife.storage import load, hash_array
from aetherlife.research import read_plan


def require(ok,message):
    if not ok:raise ValueError(message)


def read(path):return json.loads(path.read_text(encoding='utf8'))


def csv_rows(path):
    with path.open(newline='',encoding='utf8') as f:return list(csv.DictReader(f))


def signature(g,role,b):
    n=int(role)
    for value in g:n=n*b+min(b-1,math.floor(float(value)*b))
    return n


def audit(root):
    root=Path(root);manifest=read(root/'manifest.json');plan=read_plan(root/'plan.json')
    require(manifest['kind']=='longitudinal' and manifest['status']=='complete' and manifest['plan_hash']==digest(plan),'incomplete study or plan mismatch')
    paths={p.relative_to(root).as_posix():p for p in root.rglob('*') if p.is_file() and p!=root/'manifest.json'}
    require(paths.keys()==manifest['checksums'].keys(),'file set mismatch')
    for k,p in paths.items():require(not p.is_symlink() and hashlib.sha256(p.read_bytes()).hexdigest()==manifest['checksums'][k],f'checksum mismatch {k}')
    model,base=preset(plan['preset'],plan.get('config',{}));seeds=plan['seeds'];bins=plan['bins'];stride=plan['sample_every'];steps=plan['steps'];pers=plan['persistence'];rows={};total_events=0;total_samples=0;total_ticks=0
    for condition in plan['conditions']:
        name=condition['id'];c=config(model,{**base,**condition['overrides']})
        for seed in seeds:
            path=root/'replicates'/name/str(seed);summary=read(path/'summary.json');saved_counts=defaultdict(Counter)
            for row in csv_rows(path/'counts.csv'):
                t,k,n=map(int,(row['tick'],row['signature'],row['count']));require(k not in saved_counts[t] and n>0,'duplicate or invalid count');saved_counts[t][k]=n
            saved_samples=csv_rows(path/'samples.csv');require([int(r['tick']) for r in saved_samples]==list(range(0,steps+1,stride)),'sample times')
            saved_events=read(path/'innovations.json');seen=set();events={};history=[];previous=None;extinct=None
            s=initialize(model,c,seed)
            founder=digest({k:hash_array(v) for k,v in s.arrays.items()});require(summary['founder_hash']==founder,'founder hash')
            for t in range(steps+1):
                if t:step(s)
                a=s.arrays;counts=Counter()
                if extinct is None and not len(a['id']):extinct=t
                # Independent scalar iteration over every individual, not newborn selection.
                for g,r,i in zip(a['genes'],a['role'],a['id']):
                    k=signature(g,r,bins);counts[k]+=1
                    if k not in seen:
                        seen.add(k)
                        if t:
                            rec=s.extra['lineage'][int(i)];events[k]={'signature':k,'first_tick':t,'first_id':int(i),'parent':rec[1],'second_parent':s.extra['second_parents'][int(i)] if model=='evolution' else -1,'depth':rec[3],'confirmed_tick':None}
                if t%stride:continue
                require(counts==saved_counts.pop(t,Counter()),f'frequency mismatch {name}/{seed}/{t}')
                history.append(set(counts))
                if len(history)>=pers:
                    common=set.intersection(*history[-pers:])
                    for k in common:
                        if k in events and events[k]['confirmed_tick'] is None:events[k]['confirmed_tick']=t
                row=saved_samples[t//stride];n=sum(counts.values());require(int(row['alive'])==n,'sample population')
                require(int(row['cumulative_birth_signatures'])==len(events),'birth novelty count')
                require(int(row['cumulative_confirmed'])==sum(e['confirmed_tick'] is not None for e in events.values()),'confirmed novelty count')
                entropy=-math.fsum((v/n)*math.log(v/n) for v in counts.values()) if n else None
                require((not row['signature_entropy']) if entropy is None else abs(float(row['signature_entropy'])-entropy)<1e-10,'entropy')
                if previous is not None:
                    old=sum(previous.values());tv=(1-math.fsum(min(counts[k]/n,previous[k]/old) for k in counts.keys()&previous.keys())) if n and old else float(bool(n)!=bool(old))
                    require(abs(float(row['turnover'])-tv)<1e-10,'turnover')
                previous=counts;total_samples+=1
            require(not saved_counts,'extra count times')
            require(saved_events==sorted(events.values(),key=lambda e:(e['first_tick'],e['first_id'])),'innovation provenance')
            last=load(path/'final.npz');require(last.tick==steps and last.extra==s.extra and last.cfg==s.cfg and all(np.array_equal(last.arrays[k],v) for k,v in s.arrays.items()) and all(last.rng[k].bit_generator.state==v.bit_generator.state for k,v in s.rng.items()),'uninterrupted replay differs')
            late=[e for e in events.values() if 2*e['first_tick']>steps];confirmed=sum(e['confirmed_tick'] is not None for e in late)
            require(summary['late_confirmed']==confirmed and summary['late_birth_signatures']==len(late) and summary['first_extinction_tick']==extinct,'replicate summary')
            rows[name,seed]=summary;total_events+=len(events);total_ticks+=steps
    report=read(root/'summary.json');tests=report['comparisons'];ps=[]
    for spec,test in zip(plan['comparisons'],tests):
        a,b,k=(spec[f] for f in ('control','treatment','metric'));d=[rows[b,s][k]-rows[a,s][k] for s in seeds]
        observed=sum(d);tol=8*np.finfo(float).eps*sum(map(abs,d));hits=0
        for signs in itertools.product((-1,1),repeat=len(d)):
            x=sum(v*sign for v,sign in zip(d,signs));alt=spec['alternative']
            hits+=x>=observed-tol if alt=='greater' else x<=observed+tol if alt=='less' else abs(x)>=abs(observed)-tol
        p=hits/(2**len(d));require(p==test['p_exact'],'paired p-value');ps.append(p)
    require(len(tests)==len(plan['comparisons']),'missing comparison')
    prior=0.
    for i,j in enumerate(sorted(range(len(ps)),key=lambda i:(ps[i],i))):
        prior=max(prior,min(1.,(len(ps)-i)*ps[j]));require(tests[j]['p_holm']==prior,'Holm adjustment')
    require(report['total_ticks']==total_ticks and report['replicates']==len(rows),'report budget')
    return dict(replicates=len(rows),uninterrupted_replay_ticks=total_ticks,verified_samples=total_samples,verified_innovations=total_events,verified_payloads=len(paths),comparisons=len(tests))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('run');args=p.parse_args();print(json.dumps(audit(args.run),sort_keys=True))
