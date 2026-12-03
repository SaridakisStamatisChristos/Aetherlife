"""Finite-horizon evolutionary diagnostics. Observers never alter simulation state/RNG.

Novelty is a first-born coarse role/genome signature, not a new function/species.
Persistence is consecutive sampled presence, not continuous individual survival.
"""
from collections import Counter
from dataclasses import replace
from pathlib import Path
import hashlib
import math
import numpy as np

from .core import integer, number, config, digest
from .models import initialize, step, metrics
from .storage import atomic, checkpoint, restore, csv_write, json_write, hash_array
from .research import _keys, _seeds, _base, _budget, _manifest, _finish, niches, paired_statistics, holm
from .parallel import Batch, worker_count

# Fixed standardized five-choice movement contexts: resource, avoidance, noise.
# These are explicit diagnostic probes, not observations of environmental behavior.
PROBES = np.array([
    [[.2,.9,.4,.1,.6],[0,.8,0,.4,.2],[.4,.1,.7,.5,.3]],
    [[.4,.8,.2,.6,.1],[0,.9,.2,0,.1],[.3,.1,.9,.4,.7]],
    [[.2,.4,.8,.6,.3],[.1,0,1,.4,.2],[.9,.2,.1,.7,.5]],
    [[.5,.4,.3,.2,.1],[.9,.4,.1,0,.3],[.1,.2,.4,.7,.9]],
], dtype=np.float64)
PROBES.setflags(write=False)
METRICS=('late_confirmed','late_birth_signatures','late_mean_turnover','final_alive','final_effective_diversity','final_repertoire','peak_probe_loci')


def signatures(genes, roles, bins):
    """Role + five base-bins digits, right edge 1 included in the final bin."""
    integer(bins,2,8)
    g=np.asarray(genes);r=np.asarray(roles)
    if g.ndim!=2 or g.shape[1]!=5 or r.shape!=(len(g),) or not np.isfinite(g).all() or np.any((g<0)|(g>1)) or not np.isin(r,[0,1]).all():
        raise ValueError('invalid genome/role arrays')
    digits=np.minimum((g*bins).astype(np.int64),bins-1)
    return r.astype(np.int64)*bins**5+digits@np.array([bins**i for i in range(4,-1,-1)],dtype=np.int64)


def responses(g):
    """Deterministic standardized choices: movement, willingness, reproduction.

    Movement uses the ecology score expression with supplied normalized features;
    four contexts have fixed willingness draws; four energy probes use the actual
    gene-3 threshold (ignoring environment-specific offspring cost).
    """
    score=(g[:,None,0,None]*PROBES[None,:,0,:]
           -g[:,None,1,None]*PROBES[None,:,1,:]
           +g[:,None,2,None]*PROBES[None,:,2,:])
    choice=np.argmax(score,axis=2)
    choice=np.where(g[:,4,None]>np.array([.15,.35,.65,.85]),choice,0)
    reproduction=np.array([2.5,3.5,4.5,5.5])[None,:]>=2+4*g[:,3,None]
    return np.concatenate([choice,reproduction],axis=1).astype(np.int8)


def functional_probes(genes):
    """Repertoire and number of loci sensitive to replacement by 0.5. Bounded proxies."""
    if not len(genes):return 0,None,None
    original=responses(genes);sensitive=np.zeros(len(genes),dtype=np.int8)
    for i in range(5):
        altered=genes.copy();altered[:,i]=.5
        sensitive+=np.any(responses(altered)!=original,axis=1)
    return int(len(np.unique(original,axis=0))),float(sensitive.mean()),int(sensitive.max())


def distribution_stats(counts, previous):
    n=sum(counts.values());old=sum(previous.values()) if previous is not None else 0
    entropy=-sum((v/n)*math.log(v/n) for v in counts.values()) if n else None
    if previous is None:turnover=None
    elif not n and not old:turnover=0.
    elif not n or not old:turnover=1.
    else:turnover=.5*sum(abs(counts.get(k,0)/n-previous.get(k,0)/old) for k in sorted(counts.keys()|previous.keys()))
    return entropy,math.exp(entropy) if n else 0.,turnover


class Observer:
    def __init__(self,bins,persistence):
        self.bins=integer(bins,2,8);self.persistence=integer(persistence,2,20)
        self.seen=set();self.events={};self.streak={};self.previous=None;self.next_id=0;self.tick=-1
        self.founders=0;self.births=0;self.confirmed=0

    def observe(self,s,sample=False):
        if s.tick!=self.tick+1:raise ValueError('observer requires every completed tick from zero')
        a=s.arrays;codes=signatures(a['genes'],a['role'],self.bins)
        i=int(np.searchsorted(a['id'],self.next_id));new=a['id'][i:]
        if not np.array_equal(new,np.arange(self.next_id,s.extra['next_id'])):raise ValueError('missing newborns')
        self.next_id=s.extra['next_id'];self.tick=s.tick
        for k,j in zip(codes[i:].tolist(),new.tolist()):
            if k in self.seen:continue
            self.seen.add(k)
            if s.tick==0:self.founders+=1;continue
            lineage=s.extra['lineage'][j]
            self.events[k]={'signature':k,'first_tick':s.tick,'first_id':j,'parent':lineage[1],
                            'second_parent':s.extra['second_parents'][j] if 'second_parents' in s.extra else -1,
                            'depth':lineage[3],'confirmed_tick':None}
            self.births+=1
        if not sample:return None,None
        counts=Counter(codes.tolist())
        active={k:self.streak.get(k,0)+1 for k in sorted(counts) if k in self.events and self.events[k]['confirmed_tick'] is None}
        for k,v in active.items():
            if v>=self.persistence:
                self.events[k]['confirmed_tick']=s.tick;self.confirmed+=1
        self.streak={k:v for k,v in active.items() if self.events[k]['confirmed_tick'] is None}
        entropy,effective,turnover=distribution_stats(counts,self.previous);self.previous=counts
        repertoire,mean_loci,max_loci=functional_probes(a['genes']);m=metrics(s);n=niches(s)
        row=dict(tick=s.tick,alive=len(codes),foragers=m['foragers'],predators=m['predators'],
                 generation=m['generation'],births_total=s.extra['next_id']-s.cfg['population'],
                 mutation_attempts=s.extra['mutations'],founder_signatures=self.founders,
                 cumulative_birth_signatures=self.births,cumulative_confirmed=self.confirmed,
                 occupied_signatures=len(counts),signature_entropy=entropy,effective_diversity=effective,
                 turnover=turnover,probe_repertoire=repertoire,mean_probe_loci=mean_loci,max_probe_loci=max_loci,
                 spatial_entropy=n['spatial_entropy'],role_overlap=n['role_overlap'],trait_diversity=n['trait_diversity'])
        return row,[{'tick':s.tick,'signature':k,'count':v} for k,v in sorted(counts.items())]


def validate_plan(plan):
    _keys(plan,('schema','preset','seeds','steps','sample_every','bins','persistence','conditions','comparisons'),('config','checkpoint_every','bootstrap_seed'))
    model,base=_base(plan);seeds=_seeds(plan['seeds']);steps=integer(plan['steps'],10,10000)
    stride=integer(plan['sample_every'],1,steps);bins=integer(plan['bins'],2,8);persistence=integer(plan['persistence'],2,20)
    if steps%stride or steps//stride+1>501 or steps//stride<persistence:raise ValueError('sample interval must divide horizon; 2..501 samples and persistence window required')
    cp=integer(plan.get('checkpoint_every',0),0,steps)
    if cp and (steps%cp or steps//cp>8):raise ValueError('checkpoint interval must divide horizon with <=8 checkpoints')
    bootstrap=integer(plan.get('bootstrap_seed',0),0,2**64-1)
    conditions=plan['conditions']
    if not isinstance(conditions,list) or not 2<=len(conditions)<=6:raise ValueError('expected 2..6 conditions')
    import re
    arms={}
    for item in conditions:
        _keys(item,('id','overrides'));name=item['id'];over=item['overrides']
        if not isinstance(name,str) or not re.fullmatch('[a-z][a-z0-9-]{0,31}',name) or name in arms:raise ValueError('invalid/duplicate condition id')
        if not isinstance(over,dict) or set(over)-{'mutation_p','mutation_sigma','mating','regrowth','resource_contrast'}:raise ValueError('condition would change founder contract or unsupported parameter')
        c=config(model,{**base,**over});_budget(c,steps,len(conditions)*len(seeds));arms[name]=c
    if (steps//stride+1)*base['cap']>250000 or (steps//stride+1)*base['cap']*len(arms)*len(seeds)>2000000:
        raise ValueError('sample count artifact budget exceeded')
    if len(set(digest(c) for c in arms.values()))!=len(arms):raise ValueError('duplicate condition configs')
    comparisons=plan['comparisons']
    if not isinstance(comparisons,list) or not 1<=len(comparisons)<=16:raise ValueError('expected 1..16 comparisons')
    seen=set()
    for test in comparisons:
        _keys(test,('control','treatment','metric','alternative'))
        a,b,m,v=(test[k] for k in ('control','treatment','metric','alternative'))
        if not all(isinstance(x,str) for x in (a,b,m,v)) or a not in arms or b not in arms or a==b or m not in METRICS or v not in ('two-sided','greater','less'):raise ValueError('invalid comparison')
        key=(frozenset((a,b)),m)
        if key in seen:raise ValueError('duplicate pair/metric comparison')
        seen.add(key)
    return model,arms,seeds,steps,stride,bins,persistence,cp,bootstrap


def _state_hash(s):
    return digest(dict(model=s.model,config=s.cfg,seed=s.seed,tick=s.tick,extra=s.extra,
                       arrays={k:hash_array(v) for k,v in s.arrays.items()},rng={k:v.bit_generator.state for k,v in s.rng.items()}))


def _canonical_checkpoint(s):
    # The legacy restore constructs arrays from a set. Normalize only the
    # research export, not the existing checkpoint contract or physics.
    return checkpoint(replace(s,arrays=dict(sorted(s.arrays.items()))))


def _replicate(job):
    model,c,name,seed,steps,stride,bins,persistence,cp,path=job
    path=Path(path);path.mkdir(parents=True,exist_ok=False)
    s=initialize(model,c,seed);obs=Observer(bins,persistence);rows=[];counts=[];extinction=None
    founder_hash=digest({k:hash_array(v) for k,v in s.arrays.items()})
    for t in range(steps+1):
        if t:step(s)
        if extinction is None and not len(s.arrays['id']):extinction=t
        row,frequency=obs.observe(s,t%stride==0)
        if row is not None:rows.append(row);counts.extend(frequency)
        if cp and t and t%cp==0:
            data=_canonical_checkpoint(s);atomic(path/f'checkpoint-{t:05d}.npz',data)
            resumed=restore(data)
            if _state_hash(resumed)!=_state_hash(s):raise ArithmeticError('checkpoint roundtrip mismatch')
            s=resumed
    half=steps/2;events=sorted(obs.events.values(),key=lambda e:(e['first_tick'],e['first_id']))
    late=[e for e in events if e['first_tick']>half]
    late_confirmed=sum(e['confirmed_tick'] is not None for e in late)
    late_rows=[r for r in rows if r['tick']>half]
    result=dict(condition=name,seed=seed,steps=steps,founder_hash=founder_hash,state_hash=_state_hash(s),
        birth_signatures=len(events),confirmed_signatures=obs.confirmed,late_birth_signatures=len(late),late_confirmed=late_confirmed,
        late_mean_turnover=float(np.mean([r['turnover'] for r in late_rows])),final_alive=rows[-1]['alive'],
        final_effective_diversity=rows[-1]['effective_diversity'],final_repertoire=rows[-1]['probe_repertoire'],
        peak_probe_loci=max((r['max_probe_loci'] or 0) for r in rows),final_generation=rows[-1]['generation'],
        total_births=rows[-1]['births_total'],extinct=rows[-1]['alive']==0,structural_loci=5,
        signature_ceiling=2*bins**5,first_extinction_tick=extinction)
    csv_write(path/'samples.csv',rows)
    if counts:csv_write(path/'counts.csv',counts)
    else:atomic(path/'counts.csv',b'tick,count,signature\r\n')
    # Empty event set is a valid result; JSON preserves exact null vs tick semantics.
    json_write(path/'innovations.json',events);json_write(path/'summary.json',result)
    atomic(path/'final.npz',_canonical_checkpoint(s));return result


def longitudinal(plan,out,workers=1):
    model,arms,seeds,steps,stride,bins,persistence,cp,bootstrap=validate_plan(plan);workers=worker_count(workers)
    out,m=_manifest(out,'longitudinal',plan);m['workers']=workers
    try:
        jobs=[(model,c,name,seed,steps,stride,bins,persistence,cp,str(out/'replicates'/name/str(seed))) for name,c in arms.items() for seed in seeds]
        with Batch(workers) as batch:rows=list(batch.ordered(_replicate,jobs))
        for seed in seeds:
            if len({r['founder_hash'] for r in rows if r['seed']==seed})!=1:raise ArithmeticError('matched founder mismatch')
        csv_write(out/'replicates.csv',rows)
        by={(r['condition'],r['seed']):r for r in rows};tests=[]
        for i,spec in enumerate(plan['comparisons']):
            a,b,k=(spec[f] for f in ('control','treatment','metric'))
            stat=paired_statistics([by[a,s][k] for s in seeds],[by[b,s][k] for s in seeds],spec['alternative'],(bootstrap+i)%(2**64))
            tests.append({**spec,**stat})
        for test,p in zip(tests,holm([t['p_exact'] for t in tests])):test['p_holm']=p
        aggregates={name:{k:float(np.mean([by[name,s][k] for s in seeds])) for k in METRICS} for name in arms}
        report=dict(schema=1,replicates=len(rows),total_ticks=len(rows)*steps,conditions=aggregates,comparisons=tests,
                    structural_loci=5,signature_ceiling=2*bins**5,observed_horizon=steps,
                    open_ended_evolution='not_established',late_window='birth tick > horizon/2; confirmation by end',
                    caveat='Fixed five-locus architecture; coarse signatures and probe responses are bounded diagnostics, not functional innovation or unbounded complexity.')
        json_write(out/'summary.json',report);m['status']='complete';_finish(out,m);return report
    except Exception as e:
        m.update(status='failed',failure=str(e));_finish(out,m);raise
