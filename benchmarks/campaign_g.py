"""Measured five-trial CPU timings for new kernels. No SOTA comparison."""
import json, os, platform, statistics, time
from pathlib import Path
import numpy as np
from aetherlife.core import preset
from aetherlife.models import initialize,step
from aetherlife.storage import checkpoint,png


def benchmark():
    cases=[('lenia-duet',{},100),('smoothlife-bloom',{},100),('gray-scott',{},200),('boid-flock',{},30),('boid-flock',{'boid_count':1024},10),('evolution-islands',{'population':1000,'predators':100,'cap':1000},100)]
    results=[]
    for name,overrides,n in cases:
        trials=[];serial=[];render=[];m,c=preset(name,overrides)
        for seed in [42,43,44,45,46]:
            s=initialize(m,c,seed)
            for _ in range(5):step(s)
            start=time.perf_counter()
            for _ in range(n):step(s)
            trials.append((time.perf_counter()-start)/n)
            start=time.perf_counter();checkpoint(s);serial.append(time.perf_counter()-start)
            start=time.perf_counter();png(s);render.append(time.perf_counter()-start)
        results.append(dict(preset=name,config=c,ticks_per_trial=n,seeds=[42,43,44,45,46],seconds_per_tick=trials,median_ticks_per_second=1/statistics.median(trials),p95_trial_seconds_per_tick=float(np.percentile(trials,95)),checkpoint_seconds=serial,png_seconds=render))
    cpu=platform.processor() or (next((l.split(':',1)[1].strip() for l in Path('/proc/cpuinfo').read_text().splitlines() if l.startswith('model name')),'unknown') if Path('/proc/cpuinfo').exists() else 'unknown')
    return dict(cpu=cpu,platform=platform.platform(),logical_cpus=os.cpu_count(),python=platform.python_version(),numpy=np.__version__,results=results)

if __name__=='__main__':print(json.dumps(benchmark(),indent=2))
