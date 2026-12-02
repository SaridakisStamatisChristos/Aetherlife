"""Independent checks of discovery semantics, reproducibility and research outputs."""
from copy import deepcopy
from itertools import product
import hashlib
import json
import math
from pathlib import Path
import statistics

import numpy as np
import pytest
from PIL import Image

from aetherlife.core import config, digest
from aetherlife.models import initialize, step
from aetherlife.storage import load, checkpoint, restore
from aetherlife.research import (Archive, Candidate, novelty_score, niches, evaluate,
    paired_statistics, holm, discover, hypotheses, _search_spec, _hypothesis_spec, read_plan)
from aetherlife.cli import main


def search_plan():
    return dict(schema=1,preset='evolution-islands',config=dict(width=8,height=8,population=8,predators=2,cap=20,lineage_limit=1000),
                parameters={'regrowth':[0.,.04,.08],'mutation_p':[0.,.5]},training_seeds=[2,3],holdout_seeds=[4,5],
                steps=5,evaluations=5,search_seed=11,bins=4,k=2,holdout_elites=2)


def hypothesis_plan():
    s=search_plan();return dict(schema=1,preset=s['preset'],config=s['config'],seeds=[1,2,3],steps=5,bootstrap_seed=7,
        hypotheses=[dict(name='growth',metric='quality',control={'regrowth':0.},treatment={'regrowth':.08},alternative='greater')],
        ablations=[dict(name='mutation',metric='trait_diversity',key='mutation_p',disabled_value=0.)])


def read(path):return json.loads(Path(path).read_text(encoding='utf8'))


def check_manifest(path):
    m=read(path/'manifest.json');assert m['status']=='complete'
    assert m['plan_hash']==digest(read(path/'plan.json'))
    assert set(m['checksums'])=={p.relative_to(path).as_posix() for p in path.rglob('*') if p.is_file() and p!=path/'manifest.json'}
    for key,v in m['checksums'].items():assert hashlib.sha256((path/key).read_bytes()).hexdigest()==v
    return m


def test_archive_monotonic_and_ties():
    a=Archive(4);assert a.cell((1.,1.))==(3,3) and a.cell((0.,.25))==(0,1)
    history=[Candidate(0,(0,),(.1,.2),.2),Candidate(1,(1,),(.1,.2),.1),Candidate(2,(2,),(.1,.2),.2),Candidate(3,(3,),(.1,.2),.8),Candidate(4,(4,),(1.,1.),.3)]
    assert [a.offer(c) for c in history]==[True,False,False,True,True]
    assert a.cells[(0,0)]==history[3]
    assert a.summary()==pytest.approx(dict(occupied=2,coverage=2/16,qd_score=1.1,best_quality=.8))
    for x in (-.001,1.001,float('nan'),True):
        with pytest.raises(ValueError):a.cell((x,.2))


@pytest.mark.parametrize('k',[1,2,5,32])
def test_novelty_reference(k):
    rng=np.random.default_rng(42);xs=rng.random((10,2)).tolist();query=(.2,.7)
    ds=sorted(math.sqrt(sum((a-b)**2 for a,b in zip(x,query))) for x in xs)
    assert novelty_score(query,xs,k)==pytest.approx(sum(ds[:k])/min(k,len(ds)))
    assert novelty_score(query,[],k)==0
    assert novelty_score(query,[query],k)==0


def test_niche_oracle_and_empty_roles():
    s=initialize('evolution',dict(width=8,height=8,population=4,predators=2,encoding='real'),1)
    a=s.arrays;a['pos'][:]=[[0,0],[7,7],[0,0],[0,0]];a['field'][:]=0;a['field'][0,0]=1
    a['genes'][:]=[[0]*5,[1]*5,[0]*5,[1]*5]
    n=niches(s);assert n['role_overlap']==.5 and n['forager_resource']==.5 and n['predator_resource']==1
    assert n['trait_diversity']==1 and n['forager_entropy']==pytest.approx(math.log(2)/math.log(16))
    assert n['spatial_entropy']==pytest.approx(-(.75*math.log(.75)+.25*math.log(.25))/math.log(16))
    assert sum(n['forager_counts'])==2 and sum(n['predator_counts'])==2
    a['role'][:]=0;n=niches(s);assert n['role_overlap'] is None and n['predator_entropy'] is None and n['predator_resource'] is None
    z=initialize('genetics',dict(width=3,height=3,population=0),1);n=niches(z)
    assert n['spatial_entropy']==n['trait_diversity']==0 and n['forager_resource'] is None
    with pytest.raises(ValueError):niches(initialize('life',dict(width=8,height=8),1))


def test_niche_disjoint_and_identical_distributions():
    s=initialize('ecology',dict(width=8,height=8,population=4,predators=2),2)
    s.arrays['pos'][:]=[[0,0],[0,0],[7,7],[7,7]];assert niches(s)['role_overlap']==0
    s.arrays['pos'][2:]=[0,0];assert niches(s)['role_overlap']==1


@pytest.mark.parametrize('alt',['two-sided','greater','less'])
@pytest.mark.parametrize('diff',[[1.,2.,3.,4.],[0.,0.,0.],[-1.,2.,-3.,0.,4.],[.1,.2,-.3]])
def test_exact_signflip_oracle(alt,diff):
    a=[0.]*len(diff);b=diff;res=paired_statistics(a,b,alt,3,200)
    observed=sum(diff);sums=[sum(x*y for x,y in zip(diff,signs)) for signs in product([-1,1],repeat=len(diff))]
    if alt=='two-sided':expected=sum(abs(x)>=abs(observed)-1e-14 for x in sums)/len(sums)
    elif alt=='greater':expected=sum(x>=observed-1e-14 for x in sums)/len(sums)
    else:expected=sum(x<=observed+1e-14 for x in sums)/len(sums)
    assert res['p_exact']==expected and res['mean_difference']==pytest.approx(statistics.mean(diff))
    assert res==paired_statistics(a,b,alt,3,200)
    assert res['bootstrap_ci95'][0]<=res['bootstrap_ci95'][1]


def test_holm_known_and_bounds():
    assert holm([.04,.001,.02,.02])==pytest.approx([.06,.004,.06,.06])
    assert holm([1.,0.])==[1.,0.] and holm([])==[]
    with pytest.raises(ValueError):holm([1.1])
    assert paired_statistics([0]*16,[1]*16,'greater',1,100)['p_exact']==1/65536


def test_eval_actual_trajectory_and_replay():
    c=config('genetics',dict(width=8,height=8,population=9,predators=1,cap=20))
    d,s=evaluate('genetics',c,8,9);other=initialize('genetics',c,8);alive=[]
    for _ in range(9):step(other);alive.append(len(other.arrays['id']))
    assert d['quality']==pytest.approx(sum(alive[-3:])/60)
    for k in s.arrays:np.testing.assert_array_equal(s.arrays[k],other.arrays[k])
    assert s.extra==other.extra and d==evaluate('genetics',c,8,9)[0]
    assert restore(checkpoint(s)).tick==9
    assert d['state_hash']!=evaluate('genetics',c,9,9)[0]['state_hash']


@pytest.mark.parametrize('patch',[
    {'training_seeds':[2,2]}, {'holdout_seeds':[3,4]}, {'evaluations':7}, {'evaluations':True},
    {'parameters':{'cap':[2,3]}}, {'parameters':{'regrowth':[0,0.]}}, {'parameters':{'regrowth':[0.,float('nan')]}},
    {'parameters':{'unknown':[0,1]}}, {'parameters':{'regrowth':[0.,101.]}}, {'steps':501},
    {'methods':['random','random']}, {'methods':['bad']}, {'schema':2}, {'preset':'life-classics'},
    {'config':dict(width=8,height=8,population=8,predators=2,cap=20,lineage_limit=8)},
    {'bins':33}, {'holdout_elites':6}, {'extra':1},
])
def test_invalid_search_plan(patch):
    p=search_plan();p.update(patch)
    with pytest.raises(ValueError):_search_spec(p)


def test_budget_guard():
    p=search_plan();p.update(config=dict(width=128,height=128,population=8,predators=2,cap=2000,lineage_limit=1000000),steps=400,
                              parameters={'regrowth':list(range(16)),'metabolism':list(range(16))},evaluations=100)
    with pytest.raises(ValueError,match='work budget'):_search_spec(p)


def test_discover_end_to_end_and_same_budget(tmp_path):
    p=search_plan();a=tmp_path/'a';b=tmp_path/'b';assert discover(p,a)==discover(p,b)
    m=check_manifest(a);check_manifest(b);assert m['training_evaluations']==30 and m['holdout_evaluations']==12
    for f in ('candidates.json','archive.json','holdout.json','replicates.csv','summary.json'):
        assert (a/f).read_bytes()==(b/f).read_bytes()
    candidates=read(a/'candidates.json');archives=read(a/'archive.json');held=read(a/'holdout.json')
    for method in ('random','novelty','map-elites'):
        cs=[c for c in candidates if c['method']==method];assert len(cs)==5 and len({tuple(c['genome']) for c in cs})==5
        for i,c in enumerate(cs):
            assert c['candidate']==i and c['config_hash']==digest(c['config'])
            if c['parent'] is not None:assert sum(x!=y for x,y in zip(c['genome'],cs[c['parent']]['genome']))==1
        for e in [e for e in archives if e['method']==method]:
            eligible=[c for c in cs if c['cell']==e['cell']]
            assert e['candidate']==max(eligible,key=lambda c:(c['quality'],-c['candidate']))['candidate']
        assert len([r for r in held if r['method']==method])==2
        s=load(a/f'{method}-heldout.npz');assert s.seed==4 and s.tick==5
        assert Image.open(a/f'{method}-archive.png').size[0]>300
    with pytest.raises(FileExistsError):discover(p,a)


@pytest.mark.parametrize('patch',[{'seeds':[1,1]},{'hypotheses':[],'ablations':[]},{'alpha':0.}, {'bootstrap_draws':1}])
def test_invalid_hypotheses(patch):
    p=hypothesis_plan();p.update(patch)
    with pytest.raises(ValueError):_hypothesis_spec(p)


def test_hypotheses_and_missing_metrics(tmp_path):
    p=hypothesis_plan();p['config']['predators']=0
    p['hypotheses'].append(dict(name='overlap',metric='role_overlap',control={'regrowth':0.},treatment={'regrowth':.08}))
    a=tmp_path/'hyp';r=hypotheses(p,a);m=check_manifest(a)
    assert m['evaluations']==18 and m['declared_tests']==3
    assert r[1]['status']=='undefined' and r[1]['p_holm'] is None and not r[1]['reject_null']
    assert r[2]['kind']=='ablation' and r[2]['control']['mutation_p']==0 and r[2]['treatment']['mutation_p']>0
    assert r[0]['p_holm']>=r[0]['p_exact']
    p['hypotheses'][0]['treatment']={'cap':10}
    with pytest.raises(ValueError):_hypothesis_spec(p)


def test_bad_json_and_cli(tmp_path,capsys):
    plan=tmp_path/'p.json';plan.write_text('{"a":1,"a":2}')
    with pytest.raises(ValueError,match='duplicate'):read_plan(plan)
    plan.write_text('{"x":NaN}')
    with pytest.raises(ValueError):read_plan(plan)
    plan.write_text(json.dumps(search_plan()));out=tmp_path/'result'
    main(['discover','--plan',str(plan),'--out',str(out)]);assert 'map-elites' in json.loads(capsys.readouterr().out)
    main(['niches','--checkpoint',str(out/'random-heldout.npz')]);assert 'niche_grid' in json.loads(capsys.readouterr().out)
    plan.write_text(json.dumps(hypothesis_plan()));main(['hypotheses','--plan',str(plan),'--out',str(tmp_path/'h')]);assert len(json.loads(capsys.readouterr().out))==2


def test_failed_evaluation_preserves_manifest(tmp_path,monkeypatch):
    import aetherlife.research as research
    original=research.evaluate;counter=0
    def fail(*args):
        nonlocal counter
        counter+=1
        if counter==2:raise ArithmeticError('injected deterministic failure')
        return original(*args)
    monkeypatch.setattr(research,'evaluate',fail);out=tmp_path/'partial'
    with pytest.raises(ArithmeticError):discover(search_plan(),out)
    m=read(out/'manifest.json');assert m['status']=='failed' and m['training_evaluations']==1 and 'injected' in m['failure']
    assert 'replicates.csv' in m['checksums']


@pytest.mark.parametrize('bad',[float('inf'),float('nan'),1e300,[1.,2.]])
def test_stats_adversarial_values(bad):
    with pytest.raises((ValueError,TypeError)):paired_statistics([0.,0.],[bad,0.])


def test_evaluate_invalid_inputs():
    c=config('genetics',dict(width=8,height=8,population=0))
    for t in (0,-1,501,True):
        with pytest.raises(ValueError):evaluate('genetics',c,1,t)
    with pytest.raises(ValueError):evaluate('life',config('life',{'width':8,'height':8}),1,1)
