"""Narration-ready descriptions of checksum-verified research artifacts.

No new inferential statistics, causal claims or LLM generation. Reports keep
negative and undefined outcomes, and distinguish paired tests from sweeps.
"""
import csv
import io
import json
import math
import statistics
from pathlib import Path
from .cinema import bounded_read,sha,write_narration_inputs
from .core import digest,integer,number
from .storage import json_write,atomic


def label(value,limit=120):
    if not isinstance(value,str):raise ValueError('invalid label')
    value=' '.join(value.split())
    if not 1<=len(value)<=limit or any(ord(c)<32 for c in value):raise ValueError('label length or characters')
    return value


def close(a,b):
    return math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-12)


def brief(path,out,metric=None):
    path=Path(path);raw=bounded_read(path/'manifest.json',8*1024**2)
    try:
        m=json.loads(raw)
        if m['status']!='complete' or not isinstance(m['checksums'],dict):raise ValueError('complete experiment required')
        def checked(name):
            b=bounded_read(path/name,64*1024**2)
            if sha(b)!=m['checksums'].get(name):raise ValueError('experiment integrity mismatch: '+name)
            return b
        def load(name):return json.loads(checked(name))
        kind=m.get('kind','sweep');rows=[];lines=[]
        if kind in ('hypotheses','discovery'):
            if m['schema']!=1 or m['model_version']!=1:raise ValueError('unsupported research schema')
            plan=load('plan.json')
            if digest(plan)!=m['plan_hash']:raise ValueError('research plan hash mismatch')
            if metric is not None:raise ValueError('--metric applies only to sweeps')
            rep=list(csv.DictReader(io.StringIO(checked('replicates.csv').decode('utf8'))))
            if any(int(r['tick'])!=plan['steps'] for r in rep):raise ValueError('research replicate tick mismatch')
        if kind=='hypotheses':
            alpha=number(m['alpha'],1e-6,.5);results=load('results.json')
            if len(results)!=integer(m['declared_tests'],1,24):raise ValueError('test family mismatch')
            n=len(plan['seeds']);integer(n,2,16)
            names=[r['name'] for r in plan['hypotheses']+plan.get('ablations',[])]
            if [r['name'] for r in results]!=names or len(set(names))!=len(names) or len(rep)!=2*n*len(names) or m['evaluations']!=len(rep):raise ValueError('declared test or replicate mismatch')
            from .research import holm
            adjusted=holm([r['p_exact'] if r['p_exact'] is not None else 1. for r in results])
            lines.append(f'Paired experiment with {n} matched simulation seeds per comparison, {len(results)} declared tests and Holm family threshold {alpha:g}.')
            for r,adj in zip(results,adjusted):
                name=label(r['name']);met=label(r['metric'],60)
                groups=[]
                for condition in ('control','treatment'):
                    rr=[row for row in rep if row['name']==r['name'] and row['condition']==condition]
                    if len(rr)!=n or {int(row['seed']) for row in rr}!=set(plan['seeds']):raise ValueError('paired seed mismatch')
                    by_seed={int(row['seed']):row[met] for row in rr};groups.append([None if by_seed[seed]=='' else float(by_seed[seed]) for seed in plan['seeds']])
                undefined=any(v is None for group in groups for v in group)
                if r['status']=='undefined':
                    if not undefined or r['p_exact'] is not None or r['p_holm'] is not None or r['reject_null'] is not False:raise ValueError('invalid undefined test')
                    text=f'{name}: {met} was undefined in at least one matched run; no significance result was produced.'
                    rows.append(dict(name=name,metric=met,status='undefined'))
                elif r['status']=='tested':
                    if r['n']!=n or undefined:raise ValueError('pair count or metric mismatch')
                    p=number(r['p_holm'],0,1);p0=number(r['p_exact'],0,1);diff=number(r['mean_difference'],-2e12,2e12)
                    if not close(p,adj) or p+1e-12<p0 or r['reject_null'] is not (p<=alpha):raise ValueError('inconsistent adjusted significance')
                    ds=[b-a for a,b in zip(*groups)]
                    if not all(math.isfinite(x) for x in ds) or not close(statistics.mean(ds),diff) or len(r['differences'])!=n or not all(close(x,y) for x,y in zip(ds,r['differences'])):raise ValueError('paired effect mismatch')
                    text=f'{name}: mean paired change in {met} was {diff:.6g}, Holm-adjusted p {p:.6g}. '+('Met the declared threshold.' if p<=alpha else 'Did not meet the declared threshold.')
                    rows.append(dict(name=name,metric=met,status='tested',n=n,mean_difference=diff,p_exact=p0,p_holm=p,reject_null=p<=alpha))
                else:raise ValueError('unknown test status')
                lines.append(text)
            lines.append('Sign-flip inference depends on paired exchangeability. A non-significant result is not proof of no effect. These tests concern the simulated model only.')
        elif kind=='discovery':
            summary=load('summary.json');held=load('holdout.json');methods=plan.get('methods',['random','novelty','map-elites'])
            train=plan['training_seeds'];holdout=plan['holdout_seeds'];budget=integer(plan['evaluations'],1,10000)
            if not train or not holdout or len(set(train))!=len(train) or len(set(holdout))!=len(holdout) or set(train)&set(holdout) or len(methods)!=len(set(methods)) or set(summary)!=set(methods):raise ValueError('invalid matched search plan')
            lines.append(f'Each search strategy received {budget} candidate evaluations with {len(train)} training seeds. Selected candidates were tested on {len(holdout)} disjoint held-out seeds.')
            top=integer(plan.get('holdout_elites',3),1,16)
            if len(rep)!=len(methods)*(budget*len(train)+top*len(holdout)) or m['training_evaluations']!=len(methods)*budget*len(train) or m['holdout_evaluations']!=len(methods)*top*len(holdout) or len(held)!=len(methods)*top:raise ValueError('search evaluation count mismatch')
            archive=load('archive.json');bins=integer(plan.get('bins',8),2,32)
            if any(row['method'] not in methods or row['phase'] not in ('train','holdout') for row in rep) or any(row['method'] not in methods for row in archive):raise ValueError('unknown method or phase')
            for method in methods:
                if method not in ('random','novelty','map-elites'):raise ValueError('unknown search method')
                r=summary[method];vals=[number(x['holdout_quality'],0,1) for x in held if x['method']==method];coverage=number(r['coverage'],0,1);quality=number(r['holdout_mean_quality'],0,1)
                if len(vals)!=top or not vals or not close(statistics.mean(vals),quality):raise ValueError('held-out summary mismatch')
                cells=[tuple(x['cell']) for x in archive if x['method']==method]
                if len(cells)!=len(set(cells)) or any(len(c)!=2 or any(type(v) is not int or not 0<=v<bins for v in c) for c in cells) or len(cells)!=r['occupied'] or not close(coverage,len(cells)/(bins*bins)):raise ValueError('archive coverage mismatch')
                records=[x for x in held if x['method']==method]
                actual_train={(int(row['candidate']),int(row['seed'])) for row in rep if row['method']==method and row['phase']=='train'}
                if actual_train!={(i,s) for i in range(budget) for s in train}:raise ValueError('training replicate mismatch')
                if len({x['candidate'] for x in records})!=top:raise ValueError('duplicate held-out candidate')
                for item in records:
                    rr=[row for row in rep if row['method']==method and row['phase']=='holdout' and int(row['candidate'])==item['candidate']]
                    if len(rr)!=len(holdout) or {int(row['seed']) for row in rr}!=set(holdout) or not close(statistics.mean(number(float(row['quality']),0,1) for row in rr),item['holdout_quality']):raise ValueError('held-out replicate mismatch')
                rows.append(dict(method=method,coverage=coverage,holdout_mean_quality=quality,selected=len(vals)))
                lines.append(f'{method}: archive coverage {coverage:.2%}, mean held-out quality {quality:.6g} over {len(vals)} selected candidates.')
            lines.append('These are results of a single declared finite-budget search experiment. They do not establish superiority, adaptation or open-ended evolution.')
        elif kind=='sweep':
            seeds=m['seeds'];values=m['values'];n=integer(len(seeds),1,30);count=integer(len(values),1,20)
            if len(set(seeds))!=n or m['completed']!=n*count or n*count>100:raise ValueError('incomplete sweep')
            aggregate=list(csv.DictReader(io.StringIO(checked('aggregate.csv').decode('utf8'))));rep=list(csv.DictReader(io.StringIO(checked('replicates.csv').decode('utf8'))))
            if len(rep)!=count*n:raise ValueError('replicate count mismatch')
            available={r['metric'] for r in aggregate};metric=metric or ('alive' if 'alive' in available else 'mass')
            metric=label(metric,60);key=label(m['key'],60)
            lines.append(f'Parameter sweep of {key}, with {n} matched seeds per condition and {count} conditions. Final-tick metric: {metric}.')
            for i,v in enumerate(values):
                ar=[r for r in aggregate if int(r['condition'])==i and r['metric']==metric]
                rr=[r for r in rep if int(r['condition'])==i]
                if len(ar)!=1 or len(rr)!=n or {int(r['seed']) for r in rr}!=set(seeds) or any(int(r['tick'])!=m['steps'] for r in rr):raise ValueError('sweep aggregate mismatch')
                xs=[float(r[metric]) for r in rr];mean=statistics.mean(xs);sd=statistics.stdev(xs) if n>1 else 0.
                if not all(math.isfinite(x) and abs(x)<=1e12 for x in xs) or int(ar[0]['n'])!=n or not close(mean,float(ar[0]['mean'])) or not close(sd,float(ar[0]['sd'])):raise ValueError('sweep statistic mismatch')
                val=label(json.dumps(v,allow_nan=False),80)
                rows.append(dict(condition=i,value=v,metric=metric,n=n,mean=mean,sd=sd))
                lines.append(f'{key} = {val}: final {metric} mean {mean:.6g}, sample standard deviation {sd:.6g}, n = {n}.')
            lines.append('Descriptive comparisons only; correlated time steps were not treated as independent replicates. No causal or significance claim is made.')
        else:raise ValueError('unsupported experiment kind')
    except (KeyError,TypeError,AttributeError,UnicodeError,OverflowError,IndexError) as e:
        raise ValueError('invalid experiment artifacts') from e
    out=Path(out)
    if out.resolve().is_relative_to(path.resolve()):raise ValueError('output must be outside source experiment')
    out.mkdir(parents=True,exist_ok=False)
    result=dict(schema=1,kind=kind,source_manifest_sha256=sha(raw),observations=rows,narration=lines)
    manifest=dict(schema=1,status='running',source_manifest_sha256=sha(raw),kind=kind)
    json_write(out/'manifest.json',manifest)
    try:
        json_write(out/'brief.json',result)
        atomic(out/'narration.txt',('\n\n'.join(lines)+'\n').encode())
        write_narration_inputs(out,f'AetherLife: {kind}',lines)
        manifest.update(status='complete',checksums={p.name:sha(p.read_bytes()) for p in sorted(out.iterdir()) if p.is_file() and p.name!='manifest.json'})
    except Exception as e:
        manifest.update(status='failed',failure=str(e));json_write(out/'manifest.json',manifest);raise
    json_write(out/'manifest.json',manifest);return result
