"""Equivalent full-step and independent replicate benchmarks; no absolute CI thresholds."""
import hashlib,json,os,platform,statistics,time
from pathlib import Path
import numpy as np
from aetherlife.acceleration import hardware
from aetherlife.models import initialize,step
from aetherlife.storage import checkpoint
from aetherlife.parallel import Batch
from aetherlife.research import _evaluate_job


def benchmark():
    info=hardware();results=[];previous={k:os.environ.get(k) for k in ('AETHERLIFE_BACKEND','AETHERLIFE_BOIDS_BACKEND')}
    try:
        cpu_backends=['numpy','vectorized']+(['scalar','native'] if info['native'] else [])+(['numba'] if info['numba_installed'] else [])
        for model,cfg,n,backends,key in [
            ('life',{'width':256,'height':256},100,cpu_backends,'AETHERLIFE_BACKEND'),
            ('life',{'width':1024,'height':1024},40,cpu_backends,'AETHERLIFE_BACKEND'),
            ('boids',{'boid_count':1024},10,['numpy']+(['numba'] if info['numba_installed'] else []),'AETHERLIFE_BOIDS_BACKEND')]:
            refs=None;baseline=None
            for backend in backends:
                os.environ[key]=backend;times=[];hashes=[]
                s=initialize(model,cfg,42);t=time.perf_counter();step(s);first=time.perf_counter()-t
                for seed in [42,43,44,45,46]:
                    s=initialize(model,cfg,seed)
                    for _ in range(3):step(s)
                    t=time.perf_counter()
                    for _ in range(n):step(s)
                    times.append(time.perf_counter()-t);hashes.append(hashlib.sha256(checkpoint(s)).hexdigest())
                rate=n/statistics.median(times)
                if refs is None:refs=hashes;baseline=rate
                if hashes!=refs:raise ArithmeticError('backend benchmark state differs from reference')
                results.append(dict(model=model,config=cfg,backend=backend,seeds=[42,43,44,45,46],ticks_per_trial=n,seconds=times,ticks_per_second=rate,speedup=rate/baseline,first_step_seconds=first,checkpoint_hashes=hashes))
        c=initialize('evolution',{'width':64,'height':64,'population':300,'predators':30,'cap':800,'lineage_limit':200000},0).cfg
        jobs=[('evolution',c,seed,100,False) for seed in range(8)]
        parallel=[];reference=None;baseline=None;warm_baseline=None
        for workers in [1,2,4]:
            times=[];hashes=[]
            # Cold throughput includes pool startup and shutdown. A warm pool
            # measures repeated batches without paying startup for each batch.
            for _ in range(3):
                t=time.perf_counter()
                with Batch(workers) as batch:rows=list(batch.ordered(_evaluate_job,jobs))
                times.append(time.perf_counter()-t);hashes=[d['state_hash'] for d,_ in rows]
                if reference is None:reference=hashes
                if hashes!=reference:raise ArithmeticError('parallel benchmark state differs from reference')
            warm=[]
            with Batch(workers) as batch:
                rows=list(batch.ordered(_evaluate_job,jobs))
                if [d['state_hash'] for d,_ in rows]!=reference:raise ArithmeticError('parallel warmup mismatch')
                for _ in range(3):
                    t=time.perf_counter();rows=list(batch.ordered(_evaluate_job,jobs));warm.append(time.perf_counter()-t)
                    if [d['state_hash'] for d,_ in rows]!=reference:raise ArithmeticError('parallel warm benchmark mismatch')
            med=statistics.median(times);warm_med=statistics.median(warm)
            if baseline is None:baseline=med;warm_baseline=warm_med
            parallel.append(dict(workers=workers,seconds=times,median_seconds=med,speedup=baseline/med,warm_seconds=warm,warm_median_seconds=warm_med,warm_speedup=warm_baseline/warm_med,state_hashes=hashes))
        cpu=platform.processor() or (next((l.split(':',1)[1].strip() for l in Path('/proc/cpuinfo').read_text().splitlines() if l.startswith('model name')),'unknown') if Path('/proc/cpuinfo').exists() else 'unknown')
        return dict(platform=platform.platform(),cpu=cpu,python=platform.python_version(),numpy=np.__version__,hardware=info,simulation=results,parallel_config=c,parallel_seeds=list(range(8)),parallel_ticks=100,parallel=parallel)
    finally:
        for key,val in previous.items():
            if val is None:os.environ.pop(key,None)
            else:os.environ[key]=val

if __name__=='__main__':print(json.dumps(benchmark(),indent=2))
