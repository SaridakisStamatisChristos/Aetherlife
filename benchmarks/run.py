"""Run fixed workloads; repeated fresh instances; no performance claim without output."""
import json,platform,time,statistics,os,sys
from pathlib import Path
import numpy as np
from aetherlife.models import initialize,step
from aetherlife.storage import checkpoint,png

def benchmark():
    cases=[('life256','life',dict(width=256,height=256),200),('lenia128','lenia',{},100),('ecology1000','ecology',dict(population=1000,cap=1000,metabolism=0,move_cost=0,lifespan=100000),100),('dense10000','ecology',dict(width=8,height=8,population=10000,cap=10000,metabolism=0,move_cost=0,lifespan=100000),50)]
    results=[]
    for name,model,cfg,n in cases:
        trials=[];serial=[];render=[]
        for seed in [42,43,44,45,46]:
            s=initialize(model,cfg,seed)
            if name=='dense10000':s.arrays['pos'][:]=[4,4];s.arrays['genes'][:,4]=0
            for _ in range(5):step(s)
            start=time.perf_counter()
            for _ in range(n):step(s)
            elapsed=time.perf_counter()-start;trials.append(elapsed/n)
            start=time.perf_counter();checkpoint(s);serial.append(time.perf_counter()-start)
            start=time.perf_counter();png(s);render.append(time.perf_counter()-start)
        results.append(dict(name=name,config=cfg,ticks_per_trial=n,seeds=[42,43,44,45,46],seconds_per_tick=trials,median_ticks_per_second=1/statistics.median(trials),p95_trial_seconds_per_tick=float(np.percentile(trials,95)),checkpoint_seconds=serial,png_seconds=render))
    return dict(platform=platform.platform(),cpu=platform.processor() or (next((l.split(':',1)[1].strip() for l in Path('/proc/cpuinfo').read_text().splitlines() if l.startswith('model name')),'unknown') if Path('/proc/cpuinfo').exists() else 'unknown'),logical_cpus=os.cpu_count(),python=platform.python_version(),numpy=np.__version__,results=results)
if __name__=='__main__':print(json.dumps(benchmark(),indent=2))
