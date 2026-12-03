"""Bounded reproducible ecological discovery and hypothesis experiments.

All research policies are external to simulation state; no change to model RNGs.
"""
from dataclasses import dataclass
from itertools import product
from pathlib import Path
import hashlib
import io
import json
import math
import platform
import statistics

import numpy as np
from PIL import Image, ImageDraw

from . import __version__
from .core import ECOLOGY_MODELS, canonical, config, digest, integer, number, preset
from .models import initialize, metrics, step
from .storage import atomic, checkpoint, csv_write, hash_array, json_write, png
from .parallel import Batch, worker_count

SCHEMA = 1
MAX_WORK = 120_000_000  # conservative serial cell/agent-tick budget proxy
METHODS = ('random', 'novelty', 'map-elites')
DESCRIPTORS = ('spatial_entropy', 'trait_diversity')
METRICS = ('quality', 'alive', 'foragers', 'predators', 'generation', 'spatial_entropy',
           'trait_diversity', 'role_overlap', 'forager_resource', 'predator_resource',
           'forager_entropy', 'predator_entropy', 'sexual_births_total')


def _keys(obj, required, optional=()):
    if not isinstance(obj, dict) or set(required)-obj.keys() or obj.keys()-set(required)-set(optional):
        raise ValueError(f'expected keys {required}, optional {optional}')
    return obj


def read_plan(path):
    with open(path, 'rb') as f:
        raw = f.read(262145)
    if len(raw) > 262144:
        raise ValueError('plan exceeds 256 KiB')
    def pairs(items):
        out = {}
        for k, v in items:
            if k in out:
                raise ValueError('duplicate JSON key: '+k)
            out[k] = v
        return out
    def invalid_constant(value):
        raise ValueError('nonfinite JSON: '+value)
    try:
        return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid_constant)
    except RecursionError as exc:
        raise ValueError('plan nesting too deep') from exc


def _seeds(items, lo=2, hi=16):
    if not isinstance(items, list) or not lo <= len(items) <= hi:
        raise ValueError(f'expected {lo}..{hi} replicate seeds')
    seeds = [integer(i, 0, 2**64-1) for i in items]
    if len(set(seeds)) != len(seeds):
        raise ValueError('duplicate replicate seed')
    return seeds


def _base(plan):
    if integer(plan['schema'], 1, 1) != SCHEMA:
        raise ValueError('unknown research schema')
    if not isinstance(plan['preset'], str):
        raise ValueError('preset must be a string')
    model, base = preset(plan['preset'], plan.get('config', {}))
    if model not in ECOLOGY_MODELS:
        raise ValueError('research currently supports ecology, genetics and evolution')
    if base['cap'] > 2000 or max(base['width'], base['height']) > 128:
        raise ValueError('research cap <=2000 and dimensions <=128 required')
    return model, base


def _budget(c, steps, evaluations):
    if (c['width']*c['height']+c['cap'])*steps*evaluations > MAX_WORK:
        raise ValueError('research work budget exceeded')
    if c['population'] + c['cap']*steps > c['lineage_limit']:
        # Worst-case births <= cap each tick. Reject plans that could exhaust lineage.
        raise ValueError('research lineage budget below conservative birth bound')


def _entropy(counts):
    total = int(counts.sum())
    if not total:
        return None
    p = counts[counts > 0] / total
    return float(np.clip(-np.sum(p*np.log(p))/math.log(len(counts)), 0, 1))


def niches(s):
    """Coarse spatial occupation (4x4 or smaller), not resource flux or species inference."""
    if s.model not in ECOLOGY_MODELS:
        raise ValueError('niche metrics require ecology')
    a, c = s.arrays, s.cfg
    h, w = c['height'], c['width']
    by, bx = min(h, 4), min(w, 4)
    pos = a['pos']; role = a['role']; n = len(role)
    cells = (pos[:, 0]*by//h)*bx + pos[:, 1]*bx//w
    counts = [np.bincount(cells[role == r], minlength=by*bx) for r in (0, 1)]
    distributions = [x/x.sum() if x.sum() else None for x in counts]
    overlap = None if any(x is None for x in distributions) else float(np.clip(np.minimum(*distributions).sum(), 0, 1))
    affinity = [float(a['field'][tuple(pos[role == r].T)].mean()/c['rmax']) if np.any(role == r) else None for r in (0, 1)]
    diversity = float(np.clip(4*a['genes'].var(axis=0).mean(), 0, 1)) if n else 0.
    return dict(spatial_entropy=_entropy(counts[0]+counts[1]) or 0., trait_diversity=diversity,
                role_overlap=overlap, forager_resource=affinity[0], predator_resource=affinity[1],
                forager_entropy=_entropy(counts[0]), predator_entropy=_entropy(counts[1]),
                niche_grid=[by,bx], forager_counts=counts[0].tolist(), predator_counts=counts[1].tolist())


def evaluate(model, c, seed, steps):
    integer(steps, 1, 500)
    if model not in ECOLOGY_MODELS:
        raise ValueError('research requires ecology')
    s = initialize(model, c, seed)
    tail = max(1, (steps+3)//4); alive = 0
    for t in range(steps):
        step(s)
        if t >= steps-tail:
            alive += len(s.arrays['id'])
    d = {**metrics(s), **niches(s), 'quality': alive/(tail*c['cap'])}
    d['state_hash'] = digest(dict(arrays={k:hash_array(v) for k,v in s.arrays.items()},
                                 extra=s.extra, tick=s.tick, rng={k:v.bit_generator.state for k,v in s.rng.items()},
                                 config=s.cfg, seed=seed, model=model))
    return d, s


def _evaluate_job(job):
    model,c,seed,steps,keep=job
    d,s=evaluate(model,c,seed,steps)
    return d,s if keep else None


@dataclass(frozen=True)
class Candidate:
    index: int
    genome: tuple
    descriptor: tuple
    quality: float


def novelty_score(descriptor, others, k):
    """Euclidean distance in the normalized two-dimensional behavior space."""
    integer(k, 1, 32)
    if not others:
        return 0.
    ds = sorted(math.dist(descriptor, x) for x in others)
    return statistics.mean(ds[:k])


class Archive:
    def __init__(self, bins):
        self.bins = integer(bins, 2, 32)
        self.cells = {}

    def cell(self, descriptor):
        if len(descriptor) != 2:
            raise ValueError('descriptor dimension must be two')
        return tuple(min(self.bins-1, int(number(x, 0, 1)*self.bins)) for x in descriptor)

    def offer(self, candidate):
        number(candidate.quality, 0, 1)
        cell = self.cell(candidate.descriptor)
        old = self.cells.get(cell)
        # First arrival wins exact ties. No archive quality decreases.
        if old is None or candidate.quality > old.quality:
            self.cells[cell] = candidate
            return True
        return False

    def summary(self):
        return dict(occupied=len(self.cells), coverage=len(self.cells)/self.bins**2,
                    qd_score=math.fsum(c.quality for c in self.cells.values()),
                    best_quality=max((c.quality for c in self.cells.values()), default=None))


def _mean(rows, key):
    vals = [r.get(key) for r in rows]
    return statistics.mean(vals) if all(v is not None for v in vals) else None


def _search_spec(plan):
    _keys(plan, ('schema','preset','parameters','training_seeds','holdout_seeds','steps','evaluations','search_seed'),
          ('config','bins','k','holdout_elites','methods'))
    model, base = _base(plan)
    train, holdout = _seeds(plan['training_seeds']), _seeds(plan['holdout_seeds'])
    if set(train) & set(holdout):
        raise ValueError('training and holdout seeds must be disjoint')
    steps = integer(plan['steps'], 1, 500); budget = integer(plan['evaluations'], 2, 256)
    seed = integer(plan['search_seed'], 0, 2**64-1)
    bins = integer(plan.get('bins', 8), 2, 32); k = integer(plan.get('k', 5), 1, 32)
    top = integer(plan.get('holdout_elites', 3), 1, min(16,budget))
    methods = plan.get('methods', list(METHODS))
    if not isinstance(methods,list) or not methods or any(m not in METHODS for m in methods) or len(set(methods))!=len(methods):
        raise ValueError('invalid search methods')
    params = plan['parameters']
    if not isinstance(params,dict) or not 1<=len(params)<=8:
        raise ValueError('expected 1..8 parameter dimensions')
    keys = sorted(params); choices = []
    for key in keys:
        vals = params[key]
        if key not in base or key in ('width','height','population','predators','cap','lineage_limit') or not isinstance(vals,list) or not 2<=len(vals)<=16:
            raise ValueError('invalid parameter axis: '+key)
        if any(type(x) not in (int,float,str) for x in vals) or len({canonical(x) for x in vals})!=len(vals):
            raise ValueError('axis values must be distinct scalar values')
        # Model validation canonicalizes int/float equivalence through equality below.
        if any(vals[i]==vals[j] for i in range(len(vals)) for j in range(i)):
            raise ValueError('equivalent axis values')
        choices.append(vals)
    size = math.prod(map(len,choices))
    if not budget<=size<=4096:
        raise ValueError('parameter grid must contain budget..4096 combinations')
    genomes = list(product(*(range(len(v)) for v in choices)))
    configs = {g:config(model,{**base,**{key:vals[i] for key,vals,i in zip(keys,choices,g)}}) for g in genomes}
    _budget(base,steps,len(methods)*(budget*len(train)+top*len(holdout)))
    return model,base,train,holdout,steps,budget,seed,bins,k,top,methods,keys,choices,genomes,configs


def _pick(method, history, archive, unseen, choices, rng, k):
    if not history or method=='random':
        pool=sorted(unseen)
        return pool[int(rng.integers(len(pool)))], None
    if method=='map-elites':
        parents=[archive.cells[x] for x in sorted(archive.cells)]
        parent=parents[int(rng.integers(len(parents)))]
    else:
        # Recompute novelty against all other previously evaluated candidates;
        # choose best of a seeded tournament (three draws without replacement).
        pool=rng.choice(len(history), size=min(3,len(history)), replace=False)
        parent=max((history[int(i)] for i in pool),key=lambda c:(novelty_score(c.descriptor,[x.descriptor for x in history if x.index!=c.index],k),-c.index))
    neighbors=[]
    for i,axis in enumerate(choices):
        for j in range(len(axis)):
            if j!=parent.genome[i]:
                g=parent.genome[:i]+(j,)+parent.genome[i+1:]
                if g in unseen:neighbors.append(g)
    if neighbors:
        return neighbors[int(rng.integers(len(neighbors)))],parent.index
    pool=sorted(unseen)
    return pool[int(rng.integers(len(pool)))],None


def _manifest(out, kind, plan):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    m=dict(schema=SCHEMA,kind=kind,status='running',version=__version__,model_version=1,
           plan_hash=digest(plan),numpy=np.__version__,python=platform.python_version(),platform=platform.platform(),rng='PCG64')
    json_write(out/'plan.json',plan);json_write(out/'manifest.json',m)
    return out,m


def _finish(out, manifest):
    manifest['checksums']={p.relative_to(out).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in sorted(out.rglob('*')) if p.is_file() and p!=out/'manifest.json'}
    json_write(out/'manifest.json',manifest)


def _archive_png(archive):
    n=archive.bins; scale=max(16, 320//n); size=n*scale
    im=Image.new('RGB',(size+100,size+105),'#111b29');d=ImageDraw.Draw(im)
    d.text((48,15),'Quality-diversity | terminal niche descriptors',fill='#e8f0f7')
    for x in range(n):
        for y in range(n):
            c=archive.cells.get((x,y)); q=c.quality if c else 0
            color=(int(30+40*q),int(70+150*q),int(90+120*q)) if c else (27,39,55)
            left=48+x*scale; top=42+(n-1-y)*scale
            d.rectangle((left,top,left+scale-2,top+scale-2),fill=color)
    d.text((48,42+size+8),'Spatial entropy  0 -> 1',fill='#e8f0f7')
    d.text((48,42+size+25),'Trait diversity rises bottom -> top',fill='#bac9d8')
    d.text((48,42+size+42),f'{len(archive.cells)}/{n*n} occupied | brighter = higher quality',fill='#bac9d8')
    b=io.BytesIO();im.save(b,format='PNG');return b.getvalue()


def discover(plan, out, workers=1):
    workers=worker_count(workers)
    spec=_search_spec(plan)
    model,base,train,holdout,steps,budget,seed,bins,k,top,methods,keys,choices,genomes,configs=spec
    out,m=_manifest(out,'discovery',plan); candidates=[]; replicates=[]; elites=[]; summary={}; held=[]
    m.update(training_evaluations=0,holdout_evaluations=0,workers=workers)
    try:
        with Batch(workers) as batch:
            for method in methods:
                # Equal search RNG initial state, distinct from all model streams.
                rng=np.random.Generator(np.random.PCG64(np.random.SeedSequence([seed, 0x4841])))
                unseen=set(genomes); history=[]; archive=Archive(bins)
                for i in range(budget):
                    g,parent=_pick(method,history,archive,unseen,choices,rng,k);unseen.remove(g);c=configs[g]; rows=[]
                    for s,(d,_) in zip(train,batch.ordered(_evaluate_job,[(model,c,s,steps,False) for s in train])):
                        rows.append(d)
                        replicates.append(dict(method=method,phase='train',candidate=i,seed=s,**d));m['training_evaluations']+=1
                    desc=tuple(_mean(rows,key) for key in DESCRIPTORS); quality=_mean(rows,'quality')
                    candidate=Candidate(i,g,desc,quality); novelty=novelty_score(desc,[x.descriptor for x in history],k)
                    replaced=archive.offer(candidate); history.append(candidate)
                    candidates.append(dict(method=method,candidate=i,parent=parent,genome=list(g),config=c,config_hash=digest(c),descriptor=list(desc),quality=quality,novelty_at_insert=novelty,cell=list(archive.cell(desc)),archive_updated=replaced,**archive.summary()))
                ranking=sorted(archive.cells.values(),key=lambda x:(-x.quality,x.index))
                # Held-out budget is equal even if fewer cells are occupied: fill with best
                # remaining distinct candidates, explicitly marking nonelite selections.
                ids={x.index for x in ranking}; selected=(ranking+sorted((x for x in history if x.index not in ids),key=lambda x:(-x.quality,x.index)))[:top]
                for cell,candidate in sorted(archive.cells.items()):
                    elites.append(dict(method=method,cell=list(cell),candidate=candidate.index,quality=candidate.quality,descriptor=list(candidate.descriptor)))
                for rank,candidate in enumerate(selected):
                    rows=[]
                    jobs=[(model,configs[candidate.genome],s,steps,rank==0 and j==0) for j,s in enumerate(holdout)]
                    for j,(s,(d,state)) in enumerate(zip(holdout,batch.ordered(_evaluate_job,jobs))):
                        rows.append(d)
                        replicates.append(dict(method=method,phase='holdout',candidate=candidate.index,seed=s,**d));m['holdout_evaluations']+=1
                        if rank==0 and j==0:
                            atomic(out/f'{method}-heldout.npz',checkpoint(state));atomic(out/f'{method}-heldout.png',png(state))
                    held.append(dict(method=method,candidate=candidate.index,rank=rank,elite=candidate.index in ids,train_quality=candidate.quality,holdout_quality=_mean(rows,'quality'),holdout_descriptor=[_mean(rows,key) for key in DESCRIPTORS]))
                summary[method]={**archive.summary(),'holdout_mean_quality':statistics.mean(r['holdout_quality'] for r in held if r['method']==method)}
                atomic(out/f'{method}-archive.png',_archive_png(archive))
            m['status']='complete'
    except BaseException as e:
        m.update(status='failed',failure=str(e));raise
    finally:
        json_write(out/'candidates.json',candidates);json_write(out/'archive.json',elites);json_write(out/'holdout.json',held);json_write(out/'summary.json',summary)
        csv_write(out/'replicates.csv',replicates);_finish(out,m)
    return summary


def paired_statistics(a,b,alternative='two-sided',bootstrap_seed=0,draws=2000):
    """Treatment minus control. Exact sign-flips under paired exchangeability."""
    if alternative not in ('two-sided','greater','less') or len(a)!=len(b) or not 2<=len(a)<=16:
        raise ValueError('invalid paired comparison')
    integer(bootstrap_seed,0,2**64-1);integer(draws,100,10000)
    a=np.asarray(a,dtype=float);b=np.asarray(b,dtype=float)
    if a.shape!=(len(a),) or b.shape!=a.shape or not np.isfinite(a).all() or not np.isfinite(b).all() or np.any(np.abs(a)>1e12) or np.any(np.abs(b)>1e12):
        raise ValueError('paired values must be finite scalar observations within +/-1e12')
    a=a.tolist();b=b.tolist();d=np.asarray(b)-np.asarray(a)
    n=len(d);obs=float(d.mean());hits=0;total=1<<n
    # Bounded batches; compare sums with roundoff tolerance, not rounded scores.
    observed=float(d.sum());tol=8*np.finfo(float).eps*float(np.abs(d).sum())
    for start in range(0,total,1024):
        indices=np.arange(start,min(start+1024,total),dtype=np.uint64)[:,None]
        signs=1.-2.*((indices>>np.arange(n,dtype=np.uint64))&1)
        sums=np.sum(signs*d,axis=1)
        if alternative=='greater':hits+=int(np.sum(sums>=observed-tol))
        elif alternative=='less':hits+=int(np.sum(sums<=observed+tol))
        else:hits+=int(np.sum(np.abs(sums)>=abs(observed)-tol))
    rng=np.random.Generator(np.random.PCG64(bootstrap_seed))
    samples=d[rng.integers(0,n,(draws,n))].mean(axis=1)
    return dict(n=n,control_mean=statistics.mean(a),treatment_mean=statistics.mean(b),mean_difference=obs,
                median_difference=float(np.median(d)),difference_sd=float(d.std(ddof=1)),
                bootstrap_ci95=np.quantile(samples,[.025,.975]).tolist(),bootstrap_seed=bootstrap_seed,bootstrap_draws=draws,
                p_exact=hits/total,alternative=alternative,differences=d.tolist())


def holm(ps):
    if not ps:return []
    for p in ps:number(p,0,1)
    result=[0.]*len(ps);prev=0.
    for rank,i in enumerate(sorted(range(len(ps)),key=lambda i:(ps[i],i))):
        prev=max(prev,min(1.,(len(ps)-rank)*ps[i]));result[i]=prev
    return result


def _hypothesis_spec(plan):
    _keys(plan,('schema','preset','seeds','steps','bootstrap_seed','hypotheses'),('config','alpha','bootstrap_draws','ablations'))
    model,base=_base(plan);seeds=_seeds(plan['seeds']);steps=integer(plan['steps'],1,500)
    bootstrap_seed=integer(plan['bootstrap_seed'],0,2**64-1);draws=integer(plan.get('bootstrap_draws',2000),100,10000)
    alpha=number(plan.get('alpha',.05),1e-6,.5);items=plan['hypotheses'];ablations=plan.get('ablations',[])
    if not isinstance(items,list) or not isinstance(ablations,list) or not 1<=len(items)+len(ablations)<=24:
        raise ValueError('expected 1..24 hypotheses/ablations')
    forbidden={'width','height','population','predators','cap','lineage_limit'};specs=[];names=set()
    def condition(overrides):
        if not isinstance(overrides,dict) or set(overrides)&forbidden:raise ValueError('invalid condition overrides')
        return config(model,{**base,**overrides})
    for kind,group in [('hypothesis',items),('ablation',ablations)]:
        for item in group:
            required=('name','metric','control','treatment') if kind=='hypothesis' else ('name','metric','key','disabled_value')
            _keys(item,required,('alternative',))
            name=item['name'];metric=item['metric'];alt=item.get('alternative','two-sided')
            if not isinstance(name,str) or not 1<=len(name)<=120 or name in names or metric not in METRICS or alt not in ('two-sided','greater','less'):
                raise ValueError('invalid or duplicate hypothesis')
            names.add(name)
            if kind=='hypothesis':c,t=condition(item['control']),condition(item['treatment'])
            else:
                if not isinstance(item['key'],str) or item['key'] not in base:raise ValueError('unknown ablation parameter')
                c,t=condition({item['key']:item['disabled_value']}),base
            if metric=='sexual_births_total' and model!='evolution':raise ValueError('metric only available for evolution')
            if c==t:raise ValueError('identical conditions')
            specs.append((name,kind,metric,alt,c,t))
    _budget(base,steps,2*len(specs)*len(seeds))
    return model,seeds,steps,bootstrap_seed,draws,alpha,specs


def hypotheses(plan,out,workers=1):
    workers=worker_count(workers)
    model,seeds,steps,bootstrap_seed,draws,alpha,specs=_hypothesis_spec(plan)
    out,m=_manifest(out,'hypotheses',plan);rows=[];results=[];m.update(evaluations=0,workers=workers)
    try:
        with Batch(workers) as batch:
            for i,(name,kind,metric,alt,c,t) in enumerate(specs):
                groups=[]
                for label,cfg in [('control',c),('treatment',t)]:
                    vals=[]
                    for seed,(d,_) in zip(seeds,batch.ordered(_evaluate_job,[(model,cfg,seed,steps,False) for seed in seeds])):
                        vals.append(d.get(metric));rows.append(dict(name=name,kind=kind,condition=label,seed=seed,config_hash=digest(cfg),**d));m['evaluations']+=1
                    groups.append(vals)
                item=dict(name=name,kind=kind,metric=metric,control=c,treatment=t,alternative=alt)
                if any(v is None for g in groups for v in g):
                    item.update(status='undefined',reason='metric absent in at least one matched replicate; no deletion or imputation',p_exact=None)
                else:
                    item.update(status='tested',**paired_statistics(*groups,alt,(bootstrap_seed+i)%(2**64),draws))
                results.append(item)
            # Undefined hypotheses conservatively count as p=1 in the declared family.
            adjusted=holm([r['p_exact'] if r['p_exact'] is not None else 1. for r in results])
            for r,p in zip(results,adjusted):r.update(p_holm=p if r['status']=='tested' else None,reject_null=r['status']=='tested' and p<=alpha)
            m.update(status='complete',alpha=alpha,declared_tests=len(specs))
    except BaseException as e:
        m.update(status='failed',failure=str(e));raise
    finally:
        csv_write(out/'replicates.csv',rows);json_write(out/'results.json',results);_finish(out,m)
    return results
