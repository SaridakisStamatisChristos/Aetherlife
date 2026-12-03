"""Finite-horizon observer contracts, independent oracles and artifact verification."""
from collections import Counter
from copy import deepcopy
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path

import numpy as np
import pytest
from aetherlife.core import config, digest
from aetherlife.models import initialize, step
from aetherlife.storage import checkpoint, load
from aetherlife.longitudinal import (Observer, signatures, responses, functional_probes,
                                    distribution_stats, validate_plan, longitudinal, PROBES)
from aetherlife.cli import main


def plan():
    p=json.loads((Path(__file__).parents[1]/'examples/plans/longitudinal.json').read_text())
    p.update(steps=20,sample_every=2,persistence=2,checkpoint_every=10,seeds=[1,2])
    p['config'].update(width=8,height=8,population=8,predators=1,cap=16,lineage_limit=1000)
    return p


@pytest.mark.parametrize('bins',[2,3,4,8])
def test_signature_scalar_oracle(bins):
    rng=np.random.default_rng(42);g=np.vstack([rng.random((100,5)),np.zeros((1,5)),np.ones((1,5)),np.full((1,5),1/bins)])
    r=rng.integers(0,2,len(g));actual=signatures(g,r,bins);expected=[]
    for genes,role in zip(g,r):
        x=int(role)
        for v in genes:x=x*bins+min(bins-1,math.floor(v*bins))
        expected.append(x)
    assert actual.tolist()==expected and np.all((actual>=0)&(actual<2*bins**5))
    assert len(signatures(np.empty((0,5)),np.empty(0),bins))==0


@pytest.mark.parametrize('genes,roles,bins',[(np.ones((2,4)),[0,1],4),([[0]*5],[2],4),([[1.1]*5],[0],4),([[float('nan')]*5],[0],4),([[0]*5],[0],True),([[0]*5],[0],9)])
def test_bad_signature_inputs(genes,roles,bins):
    with pytest.raises(ValueError):signatures(genes,roles,bins)


def scalar_response(g):
    out=[]
    for j,(attract,avoid,noise) in enumerate(PROBES.tolist()):
        v=[g[0]*x-g[1]*y+g[2]*z for x,y,z in zip(attract,avoid,noise)]
        out.append(v.index(max(v)) if g[4]>[.15,.35,.65,.85][j] else 0)
    out += [int(e>=2+4*g[3]) for e in [2.5,3.5,4.5,5.5]]
    return out


def test_probe_oracle_and_structural_bound():
    g=np.random.default_rng(1).random((100,5));ref=[scalar_response(x.tolist()) for x in g]
    assert responses(g).tolist()==ref
    scores=[]
    for row,expected in zip(g.tolist(),ref):
        score=0
        for i in range(5):
            v=row.copy();v[i]=.5;score+=scalar_response(v)!=expected
        scores.append(score)
    n,mean,peak=functional_probes(g);assert n==len(set(map(tuple,ref))) and mean==pytest.approx(sum(scores)/len(g)) and peak==max(scores)<=5
    assert functional_probes(np.empty((0,5)))==(0,None,None)


@pytest.mark.parametrize('counts,previous,expected',[(Counter({1:2,2:2}),None,None),(Counter({1:2}),Counter({1:8}),0),(Counter({2:1}),Counter({1:1}),1),(Counter({1:1,2:1}),Counter({1:1}),.5),(Counter(),Counter({1:2}),1),(Counter(),Counter(),0)])
def test_turnover(counts,previous,expected):
    entropy,effective,t=distribution_stats(counts,previous)
    assert t==expected
    if counts:assert effective==pytest.approx(math.exp(entropy))
    else:assert entropy is None and effective==0


def test_observer_exact_births_and_noninterference():
    cfg=config('evolution',dict(width=8,height=8,population=12,predators=0,cap=36,regrowth=.5,mutation_p=.3,lineage_limit=5000,mating='asexual'))
    s=initialize('evolution',cfg,123);o=Observer(4,3);reference=initialize('evolution',cfg,123)
    seen=set();events={};history=[];first_founders=0
    for t in range(101):
        if t:step(s);step(reference)
        before=checkpoint(s);row,counts=o.observe(s,t%5==0);assert checkpoint(s)==before
        a=s.arrays;current=Counter()
        for g,role,ident in zip(a['genes'],a['role'],a['id']):
            code=int(role)
            for v in g:code=code*4+min(3,int(v*4))
            current[code]+=1
            if code not in seen:
                seen.add(code)
                if t:events[code]=[t,int(ident),None]
                else:first_founders+=1
        if row:
            history.append(current)
            if len(history)>=3:
                for code,e in events.items():
                    if e[2] is None and all(x.get(code,0)>0 for x in history[-3:]):e[2]=t
            assert row['alive']==sum(current.values())
            assert row['founder_signatures']==first_founders
            assert row['cumulative_confirmed']==sum(e[2] is not None for e in events.values())
            assert {x['signature']:x['count'] for x in counts}==current
    assert checkpoint(s)==checkpoint(reference)
    assert events and {k:[v['first_tick'],v['first_id'],v['confirmed_tick']] for k,v in o.events.items()}==events
    with pytest.raises(ValueError):o.observe(s,True)


def test_no_mutation_asexual_no_new_signature(tmp_path):
    p=plan();p['conditions']=[{'id':'control','overrides':{'mating':'asexual','mutation_p':0}},{'id':'treatment','overrides':{'mating':'asexual','mutation_p':0,'regrowth':1}}]
    p['comparisons']=[dict(control='control',treatment='treatment',metric='late_confirmed',alternative='greater')]
    longitudinal(p,tmp_path/'run')
    for x in (tmp_path/'run'/'replicates').glob('*/*/innovations.json'):assert json.loads(x.read_text())==[]


def test_empty_and_exact_extinction_tick(tmp_path):
    p=plan();p['config'].update(population=0,predators=0)
    out=tmp_path/'empty';r=longitudinal(p,out)
    assert r['open_ended_evolution']=='not_established'
    for d in (out/'replicates').glob('*/*'):
        x=json.loads((d/'summary.json').read_text());assert x['first_extinction_tick']==0 and x['extinct'] and x['final_alive']==0
        assert list(csv.DictReader((d/'counts.csv').open()))==[]
        assert load(d/'final.npz').tick==20
    p['config'].update(population=4,predators=0,lifespan=1)
    out=tmp_path/'extinct';longitudinal(p,out)
    for d in (out/'replicates').glob('*/*'):
        assert json.loads((d/'summary.json').read_text())['first_extinction_tick']==1


@pytest.mark.parametrize('change',[lambda p:p.update(schema=2),lambda p:p.update(steps=10001),lambda p:p.update(sample_every=3),lambda p:p.update(persistence=20),lambda p:p.update(checkpoint_every=3),lambda p:p.update(seeds=[1,1]),lambda p:p.update(bins=9),lambda p:p.update(preset='life-classics'),lambda p:p['conditions'][0].update(id='../bad'),lambda p:p['conditions'][0].update(overrides={'population':1}),lambda p:p['conditions'][1].update(overrides={}),lambda p:p['comparisons'][0].update(metric='made-up'),lambda p:p['comparisons'][0].update(control='wrong'),lambda p:p['comparisons'].append(p['comparisons'][0]),lambda p:p['config'].update(lineage_limit=20),lambda p:p.update(unknown=1),lambda p:p['conditions'][0].update(overrides={'mutation_p':float('inf')}),lambda p:p.update(steps=True)])
def test_reject_plan(change,tmp_path):
    p=plan();change(p)
    with pytest.raises(ValueError):longitudinal(p,tmp_path/'invalid')
    assert not (tmp_path/'invalid').exists()


def test_parallel_and_checkpoint_reproducibility(tmp_path):
    p=plan();a=tmp_path/'a';b=tmp_path/'b';r=longitudinal(p,a);r2=longitudinal(p,b,workers=2);assert r==r2
    ma=json.loads((a/'manifest.json').read_text());mb=json.loads((b/'manifest.json').read_text());assert ma['checksums']==mb['checksums'] and ma['status']==mb['status']=='complete'
    assert set(ma['checksums'])=={x.relative_to(a).as_posix() for x in a.rglob('*') if x.is_file() and x.name!='manifest.json'}
    for k,v in ma['checksums'].items():assert hashlib.sha256((a/k).read_bytes()).hexdigest()==v
    p['checkpoint_every']=0;c=tmp_path/'c';assert longitudinal(p,c)==r
    for f in a.rglob('final.npz'):assert f.read_bytes()==(c/f.relative_to(a)).read_bytes()
    with pytest.raises(FileExistsError):longitudinal(p,a)


def test_cli_and_failed_manifest(tmp_path,monkeypatch):
    p=plan();file=tmp_path/'plan.json';file.write_text(json.dumps(p));out=tmp_path/'run';main(['longitudinal','--plan',str(file),'--out',str(out)])
    assert json.loads((out/'manifest.json').read_text())['status']=='complete'
    import aetherlife.longitudinal as mod
    def fail(_):raise ArithmeticError('injected')
    monkeypatch.setattr(mod,'_replicate',fail)
    with pytest.raises(ArithmeticError):longitudinal(p,tmp_path/'failed')
    assert json.loads((tmp_path/'failed'/'manifest.json').read_text())['status']=='failed'


def test_audit_and_rehashed_tamper(tmp_path):
    from examples.audit_longitudinal import audit
    p=plan();out=tmp_path/'run';longitudinal(p,out)
    report=audit(out);assert report['replicates']==6 and report['uninterrupted_replay_ticks']==120
    file=out/'replicates'/'sexual-mutation'/'1'/'samples.csv'
    with file.open(newline='') as f:rows=list(csv.DictReader(f))
    rows[0]['alive']='999'
    with file.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
    m=out/'manifest.json';manifest=json.loads(m.read_text());manifest['checksums'][file.relative_to(out).as_posix()]=hashlib.sha256(file.read_bytes()).hexdigest();m.write_text(json.dumps(manifest))
    with pytest.raises(ValueError,match='sample population'):audit(out)
