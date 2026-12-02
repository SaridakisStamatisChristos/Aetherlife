"""Independent scalar ecological tick oracle (deliberately O(N²) for tiny worlds)."""
import copy,math
import numpy as np
import pytest
from aetherlife.models import initialize,step
from aetherlife.storage import checkpoint,restore


def reference(s):
    c=s.cfg; a=s.arrays; h,w=a['field'].shape
    agents=[{k:(v[i].tolist() if v.ndim>1 else v[i].item()) for k,v in a.items() if k!='field'} for i in range(len(a['id']))]
    R=a['field'].tolist(); initial=sum(map(sum,R))+sum(x['energy'] for x in agents); added=0.
    for y in range(h):
        for x in range(w):
            v=R[y][x]; R[y][x]=min(c['rmax'],v+c['regrowth']);added+=R[y][x]-v
    noise=s.rng['move'].random((len(agents),5)); attempts=s.rng['move'].random(len(agents)); proposals=[]
    for i,ag in enumerate(agents):
        y,x=ag['pos']; scored=[]; choices=[];g=ag['genes']
        for k,(dy,dx) in enumerate(((0,0),(0,1),(0,-1),(1,0),(-1,0))):
            yy,xx=y+dy,x+dx
            if c['boundary']=='torus':yy%=h;xx%=w
            else:yy=max(0,min(h-1,yy));xx=max(0,min(w-1,xx))
            choices.append([yy,xx]);f=sum(b['role']==0 and b['pos']==[yy,xx] for b in agents);p=sum(b['role']==1 and b['pos']==[yy,xx] for b in agents)
            att=R[yy][xx]/c['rmax'] if ag['role']==0 else math.log1p(f);scored.append(g[0]*att-g[1]*math.log1p(p)+g[2]*noise[i,k])
        best=max(range(5),key=lambda j:scored[j]);proposals.append(choices[best] if attempts[i]<g[4] else choices[0])
    moved=[]
    for ag,pos in zip(agents,proposals):moved.append(ag['pos']!=pos);ag['pos']=pos
    for y in range(h):
        for x in range(w):
            occupants=[ag for ag in agents if ag['role']==0 and ag['pos']==[y,x]]
            if occupants:
                share=min(c['intake'],R[y][x]/len(occupants));R[y][x]=max(0,R[y][x]-share*len(occupants))
                for ag in occupants:ag['energy']+=share
    preys=[i for i,ag in enumerate(agents) if ag['role']==0];predators=[i for i,ag in enumerate(agents) if ag['role']==1]
    order=list(s.rng['predation'].permutation(preys)); pred_order=s.rng['predation'].permutation(predators);eaten=set();predloss=0.
    for i in pred_order:
        prey=next((j for j in reversed(order) if j not in eaten and agents[j]['pos']==agents[i]['pos']),None)
        if prey is not None:
            gain=agents[prey]['energy'];agents[i]['energy']+=gain*c['efficiency'];predloss+=gain*(1-c['efficiency']);agents[prey]['energy']=0.;eaten.add(prey)
    cost=deathloss=0.;other=0;survivors=[]
    for i,ag in enumerate(agents):
        if i in eaten:continue
        loss=min(ag['energy'],c['metabolism']+c['move_cost']*moved[i]);ag['energy']-=loss;cost+=loss;ag['age']+=1
        if ag['energy']<=0 or ag['age']>=c['lifespan']:deathloss+=ag['energy'];other+=1
        else:survivors.append(ag)
    eligible=[i for i,ag in enumerate(survivors) if ag['energy']>=max(2+4*ag['genes'][3],c['offspring_energy']+c['overhead'])]
    parent_indices=s.rng['birth'].permutation(eligible)[:max(0,c['cap']-len(survivors))];b=len(parent_indices); mask=s.rng['mutation'].random((b,5))<c['mutation_p'];noise=s.rng['mutation'].normal(0,c['mutation_sigma'],(b,5));kids=[]
    for j,i in enumerate(parent_indices):
        parent=survivors[i];parent['energy']-=c['offspring_energy']+c['overhead'];kid=copy.deepcopy(parent);kid.update(id=s.extra['next_id']+j,parent=parent['id'],depth=parent['depth']+1,age=0,energy=c['offspring_energy'],genes=[min(1,max(0,g+float(mask[j,k])*noise[j,k])) for k,g in enumerate(parent['genes'])]);kids.append(kid)
        s.extra['lineage'].append([kid['id'],kid['parent'],s.tick+1,kid['depth'],kid['role']])
    agents=survivors+kids;s.extra['next_id']+=b;s.extra['mutations']+=int(mask.sum());a['field']=np.array(R)
    for k in a:
        if k!='field':a[k]=np.array([ag[k] for ag in agents],dtype=a[k].dtype).reshape((-1,a[k].shape[1]) if a[k].ndim==2 else (-1,))
    total=sum(map(sum,R))+sum(x['energy'] for x in agents);overhead=b*c['overhead'];residual=total-initial-added+cost+predloss+deathloss+overhead;s.extra['ledger']=dict(regrowth=added,metabolic_movement=cost,predation_loss=predloss,death_loss=deathloss,overhead=overhead,residual=residual,births=b,predation_deaths=len(eaten),other_deaths=other);s.tick+=1

@pytest.mark.parametrize('boundary',['dead','torus'])
@pytest.mark.parametrize('seed',range(8))
def test_randomized_reference(boundary,seed):
    n=seed*3;cfg=dict(width=5,height=4,population=n,predators=n//3,cap=40,boundary=boundary,regrowth=.0 if seed%2 else .08,metabolism=.08,move_cost=.04,lifespan=10+seed,mutation_p=.0 if seed%3==0 else .7)
    fast=initialize('genetics',cfg,seed);slow=restore(checkpoint(fast))
    for tick in range(25):
        step(fast);reference(slow)
        for k in fast.arrays:
            if fast.arrays[k].dtype.kind in 'iu':assert np.array_equal(fast.arrays[k],slow.arrays[k]),(seed,tick,k)
            else:assert np.allclose(fast.arrays[k],slow.arrays[k],rtol=0,atol=2e-13),(seed,tick,k)
        for k in ('lineage','next_id','mutations'):assert fast.extra[k]==slow.extra[k]
        for k,v in fast.extra['ledger'].items():assert v==pytest.approx(slow.extra['ledger'][k],abs=2e-12)
        assert {k:g.bit_generator.state for k,g in fast.rng.items()}=={k:g.bit_generator.state for k,g in slow.rng.items()}
