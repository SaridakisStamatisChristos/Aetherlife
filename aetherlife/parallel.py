"""Bounded, spawn-based independent replicate execution with stable result ordering."""
import multiprocessing as mp
import os
from concurrent.futures import ProcessPoolExecutor
from .core import integer


def worker_count(workers):
    integer(workers,0,8)
    if workers:return workers
    available=getattr(os,'process_cpu_count',os.cpu_count)() or 1
    try:available=min(available,len(os.sched_getaffinity(0)))
    except AttributeError:pass
    # Cgroup v2 may limit CPU time more tightly than visible CPU count.
    try:
        from pathlib import Path
        q,p=Path('/sys/fs/cgroup/cpu.max').read_text().split()
        if q!='max':available=min(available,max(1,int(q)//int(p)))
    except (OSError,ValueError):pass
    return max(1,min(4,available))


class Batch:
    def __init__(self, workers=1):
        self.workers=worker_count(workers)
        self.pool=None

    def __enter__(self):
        if self.workers>1:self.pool=ProcessPoolExecutor(max_workers=self.workers,mp_context=mp.get_context('spawn'))
        return self

    def __exit__(self,*exc):
        if self.pool:self.pool.shutdown(wait=True,cancel_futures=True)

    def ordered(self, fn, jobs, cancel=None):
        """At most workers jobs in flight. Yield in input order, not finish order.

        Cancellation checked before each wave. Already-started independent jobs
        complete; callers must retain all their results (no speculative discards).
        """
        it=iter(jobs)
        while not (cancel and cancel()):
            from itertools import islice
            group=list(islice(it,self.workers))
            if not group:return
            if self.pool is None:
                for job in group:yield fn(job)
            else:
                futures=[self.pool.submit(fn,job) for job in group]
                for future in futures:yield future.result()
