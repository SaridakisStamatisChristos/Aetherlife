"""Matched-seed comparisons with individual run artifacts."""
from pathlib import Path
import statistics as stat
import hashlib
from .core import preset,config,integer
from .models import initialize
from .storage import run,json_write,csv_write
from .parallel import Batch, worker_count

def _replicate(job):
    model,c,seed,steps,out=job
    return run(initialize(model,c,seed),steps,out)

def sweep(name,key,values,seeds,steps,out,cancel=None,progress=None,overrides=None,workers=1):
    workers=worker_count(workers)
    model,base=preset(name,overrides);key={'resource.regrowth':'regrowth','genetics.mutation_p':'mutation_p'}.get(key,key)
    if key not in base or not isinstance(values,list) or not isinstance(seeds,list) or not 1<=len(values)<=20 or not 1<=len(seeds)<=30 or len(values)*len(seeds)>100: raise ValueError('invalid sweep dimensions or parameter')
    integer(steps,1,10000)
    if len(values)*len(seeds)*steps>200000: raise ValueError('sweep tick budget exceeded')
    for seed in seeds: integer(seed,0,2**64-1)
    if len(set(seeds))!=len(seeds): raise ValueError('duplicate replicate seed')
    configs=[config(model,{**base,key:v}) for v in values]
    if model=='life':
        from .acceleration import resolve
        resolve()
    elif model=='boids':
        from .acceleration import resolve_boids
        resolve_boids()
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    manifest=dict(preset=name,base_config=base,key=key,values=values,seeds=seeds,steps=steps,status='running',completed=0,workers=workers);json_write(out/'manifest.json',manifest);rows=[];summary=[]
    try:
        with Batch(workers) as batch:
            for i,c in enumerate(configs):
                group=[]
                if workers==1:
                    def serial():
                        for j,seed in enumerate(seeds):
                            if cancel and cancel():return
                            yield run(initialize(model,c,seed),steps,out/f'condition-{i:02d}-replicate-{j:02d}',cancel=cancel)
                    results=serial()
                else:
                    jobs=[(model,c,seed,steps,out/f'condition-{i:02d}-replicate-{j:02d}') for j,seed in enumerate(seeds)]
                    results=batch.ordered(_replicate,jobs,cancel)
                for j,result in enumerate(results):
                    if result['tick']!=steps:break
                    row=dict(condition=i,value=values[i],seed=seeds[j],**result);rows.append(row);group.append(row);manifest['completed']+=1
                    if progress:progress(manifest['completed'],len(configs)*len(seeds))
                if group:
                    for metric in sorted(set.intersection(*(set(r) for r in group))-{'condition','value','seed','tick'}):
                        nums=[r[metric] for r in group];summary.append(dict(condition=i,value=values[i],metric=metric,n=len(nums),mean=stat.mean(nums),median=stat.median(nums),sd=stat.stdev(nums) if len(nums)>1 else 0.,minimum=min(nums),maximum=max(nums),extinction_frequency=sum(x==0 for x in nums)/len(nums) if metric=='alive' else None))
                if cancel and cancel():break
        manifest['status']='complete' if manifest['completed']==len(configs)*len(seeds) else 'cancelled'
    except Exception as e:manifest.update(status='failed',failure=str(e));raise
    finally:
        csv_write(out/'replicates.csv',rows);csv_write(out/'aggregate.csv',summary);manifest['checksums']={f:hashlib.sha256((out/f).read_bytes()).hexdigest() for f in ('replicates.csv','aggregate.csv')};json_write(out/'manifest.json',manifest)
    return summary
