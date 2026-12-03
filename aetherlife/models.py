"""Synchronous CA and explicitly ordered energy-accounted ecology."""
import math
from functools import lru_cache
import numpy as np
from .core import State, config, streams, ECOLOGY_MODELS
from . import advanced as adv

OFFSETS=[(y,x) for y in (-1,0,1) for x in (-1,0,1) if (y,x)!=(0,0)]
MOVES=np.array([[0,0],[0,1],[0,-1],[1,0],[-1,0]],dtype=np.int64)

def life_step(a,birth=(3,),survival=(2,3),boundary='torus'):
    n=np.zeros_like(a,dtype=np.uint8)
    if boundary=='torus':
        for y,x in OFFSETS: n+=np.roll(a,(y,x),(0,1))
    else:
        p=np.pad(a,1); h,w=a.shape
        for y,x in OFFSETS: n+=p[1+y:1+y+h,1+x:1+x+w]
    return np.where(a,np.isin(n,survival),np.isin(n,birth)).astype(np.uint8)

def life_reference(a,birth=(3,),survival=(2,3),boundary='torus'):
    h,w=a.shape; out=np.zeros_like(a)
    for y in range(h):
        for x in range(w):
            n=0
            for dy,dx in OFFSETS:
                yy,xx=y+dy,x+dx
                if boundary=='torus': n+=int(a[yy%h,xx%w])
                elif 0<=yy<h and 0<=xx<w: n+=int(a[yy,xx])
            out[y,x]=n in (survival if a[y,x] else birth)
    return out

@lru_cache(maxsize=8)
def kernel(h,w,r,c,s):
    y=np.minimum(np.arange(h),h-np.arange(h))[:,None]; x=np.minimum(np.arange(w),w-np.arange(w))[None,:]
    d=np.hypot(y,x)/r; z=-(d-c)**2/(2*s*s); z[d>1]=-np.inf
    k=np.exp(z-np.max(z)); k/=k.sum(); k.flags.writeable=False
    f=np.fft.rfft2(k); f.flags.writeable=False
    return k,f

def direct_convolution(a,k):
    out=np.zeros_like(a,dtype=float)
    for y,x in zip(*np.nonzero(k)): out+=k[y,x]*np.roll(a,(y,x),(0,1))
    return out

def initialize(model,cfg,seed):
    c=config(model,cfg); rng=streams(seed); g=rng['init']; h,w=c['height'],c['width']; extra={}
    if model=='life':
        a=(g.random((h,w))<c['density']).astype(np.uint8) if c['pattern']=='random' else np.zeros((h,w),np.uint8)
        if c['pattern'] in ('classics','blinker'): a[1,0:3]=1
        if c['pattern'] in ('classics','glider'):
            y,x=(h//2,w//2) if c['pattern']=='classics' else (1,1)
            for dy,dx in ((0,1),(1,2),(2,0),(2,1),(2,2)): a[y+dy,x+dx]=1
        arrays={'field':a}; extra={'births':0,'deaths':0,'edit_log':[]}
    elif model=='lenia':
        y,x=np.ogrid[:h,:w]; r=c['radius']; a=np.zeros((h,w))
        for yy,xx in [(h//3,w//3),(2*h//3,2*w//3)]:
            d=np.hypot(y-yy,x-xx)/r; a+=.8*np.exp(-((d-.55)/.2)**2)
        arrays={'field':np.clip(a,0,1)}
    elif model not in ECOLOGY_MODELS:
        arrays=adv.advanced_initialize(model,c,g)
    else:
        n=c['population']; role=np.zeros(n,np.int8); role[n-c['predators']:]=1
        field=g.uniform(0,c['rmax'],(h,w)); draws=g.random((n,7))
        arrays=dict(field=field,id=np.arange(n,dtype=np.int64),
          pos=(draws[:,:2]*[h,w]).astype(np.int64),role=role,
          energy=np.full(n,2.),age=np.zeros(n,np.int64),parent=np.full(n,-1,np.int64),
          depth=np.zeros(n,np.int64),genes=draws[:,2:])
        extra={'next_id':n,'lineage':[[i,-1,0,0,int(role[i])] for i in range(n)],'mutations':0,'ledger':{}}
        if model=='evolution':
            extra['second_parents']=[-1]*n
            if c['encoding']=='fixed8':
                arrays['alleles']=adv.encode(arrays['genes']);arrays['genes']=adv.decode(arrays['alleles'])
    return State(model,c,seed,0,arrays,rng,extra)

def mutate(genes,g,p,s):
    mask=g.random(genes.shape)<p
    return np.clip(genes+mask*g.normal(0,s,genes.shape),0,1),int(mask.sum())

def ecology_step(s):
    a=s.arrays; c=s.cfg; h,w=a['field'].shape; n=len(a['id']); R=a['field']; E=a['energy']; role=a['role']; genes=a['genes'];
    before=float(R.sum()+E.sum()); old=R.sum(); growth=c['regrowth']
    if s.model=='evolution':growth=growth*adv.fertility(h,w,c['resource_contrast'])
    np.minimum(R+growth,c['rmax'],out=R); reg=float(R.sum()-old)
    pos=a['pos']; cells=pos[:,0]*w+pos[:,1]; prey=role==0; pred=~prey
    fp=np.bincount(cells[prey],minlength=h*w); pp=np.bincount(cells[pred],minlength=h*w)
    options=pos[:,None,:]+MOVES; shape=np.array([h,w]); options=options%shape if c['boundary']=='torus' else np.clip(options,0,shape-1)
    ix=options[:,:,0]*w+options[:,:,1]; g=s.rng['move']; noise=g.random((n,5))
    attraction=np.where(prey[:,None],R.ravel()[ix]/c['rmax'],np.log1p(fp[ix])); avoidance=np.log1p(pp[ix])
    scores=genes[:,0,None]*attraction-genes[:,1,None]*avoidance+genes[:,2,None]*noise
    choose=np.argmax(scores,axis=1); choose[g.random(n)>=genes[:,4]]=0
    dest=options[np.arange(n),choose]; moved=np.any(dest!=pos,axis=1); a['pos']=dest; cells=dest[:,0]*w+dest[:,1]
    # Symmetric per-cell resource allocation, independent of stable ID ordering.
    count=np.bincount(cells[prey],minlength=h*w); shares=np.minimum(c['intake'],R.ravel()/np.maximum(count,1)); E[prey]+=shares[cells[prey]]; R.ravel()[:]-=shares*count; np.maximum(R,0,out=R)
    # Seeded permutations; each prey appears in exactly one cell bucket and is popped once.
    buckets={}; p_rng=s.rng['predation']
    prey_order=p_rng.permutation(np.flatnonzero(prey))
    if np.any(pred):
        for i in prey_order: buckets.setdefault(int(cells[i]),[]).append(int(i))
    eaten=np.zeros(n,bool); predloss=0.
    for i in p_rng.permutation(np.flatnonzero(pred)):
        b=buckets.get(int(cells[i]));
        if b:
            j=b.pop(); amount=E[j]; E[i]+=amount*c['efficiency']; predloss+=amount*(1-c['efficiency']); E[j]=0.; eaten[j]=True
    cost=np.minimum(E,c['metabolism']+moved*c['move_cost']); cost[eaten]=0; E-=cost; a['age']+=1
    dead=(E<=0)|(a['age']>=c['lifespan']); deathloss=float(E[dead & ~eaten].sum()); keep=~(dead|eaten)
    for k in a:
        if k!='field': a[k]=a[k][keep]
    E=a['energy']; genes=a['genes']; eligible=np.flatnonzero(E>=np.maximum(2+4*genes[:,3],c['offspring_energy']+c['overhead']))
    if s.model=='evolution':
        b=evolution_birth(s,eligible)
    else:
        parents=s.rng['birth'].permutation(eligible)[:max(0,c['cap']-len(E))]; b=len(parents); start=s.extra['next_id']
        if start+b>c['lineage_limit']: raise ValueError('lineage capacity reached; tick rolled back by step')
        E[parents]-=c['offspring_energy']+c['overhead']; offspring,m=mutate(genes[parents],s.rng['mutation'],c['mutation_p'],c['mutation_sigma']); ids=np.arange(start,start+b,dtype=np.int64)
        children=dict(id=ids,pos=a['pos'][parents],role=a['role'][parents],energy=np.full(b,c['offspring_energy']),age=np.zeros(b,np.int64),parent=a['id'][parents],depth=a['depth'][parents]+1,genes=offspring)
        for i,pa,de in zip(ids,children['parent'],children['depth']): s.extra['lineage'].append([int(i),int(pa),s.tick+1,int(de),int(a['role'][np.searchsorted(a['id'],pa)])])
        for k,v in children.items(): a[k]=np.concatenate((a[k],v))
        s.extra['next_id']+=b; s.extra['mutations']+=m
    losses=float(cost.sum())+predloss+deathloss+b*c['overhead']; after=float(R.sum()+a['energy'].sum()); residual=after-before-reg+losses
    if abs(residual)>1e-8*max(1.,before,after): raise ArithmeticError('energy accounting violated')
    s.extra['ledger']=dict(regrowth=reg,metabolic_movement=float(cost.sum()),predation_loss=float(predloss),death_loss=deathloss,overhead=b*c['overhead'],residual=residual,births=b,predation_deaths=int(eaten.sum()),other_deaths=int((dead & ~eaten).sum()))

def evolution_birth(s,eligible):
    a=s.arrays;c=s.cfg;E=a['energy'];genes=a['genes'];cap=c['cap']-len(E);g=s.rng['birth']
    if c['mating']=='sexual':
        cells=a['pos'][:,0]*c['width']+a['pos'][:,1]
        pairs=adv.mating_pairs(eligible,a['role'],cells,cap,g)
        parents,partners=pairs[:,0].copy(),pairs[:,1].copy()
        # Primary is the deeper parent (stable pair order breaks ties), so v1
        # primary-lineage depth remains valid. Secondary ancestry is also stored.
        swap=a['depth'][partners]>a['depth'][parents]
        parents[swap],partners[swap]=partners[swap].copy(),parents[swap].copy()
        child_genes=np.where(g.random((len(parents),5))<.5,genes[parents],genes[partners])
    else:
        parents=g.permutation(eligible)[:max(0,cap)];partners=np.full(len(parents),-1,dtype=np.int64);child_genes=genes[parents]
    b=len(parents);start=s.extra['next_id'];total=c['offspring_energy']+c['overhead']
    if start+b>c['lineage_limit']:raise ValueError('lineage capacity reached; tick rolled back by step')
    if c['mating']=='sexual':
        E[parents]-=total/2;E[partners]-=total/2;second=a['id'][partners]
    else:
        E[parents]-=total;second=np.full(b,-1,dtype=np.int64)
    offspring,m=mutate(child_genes,s.rng['mutation'],c['mutation_p'],c['mutation_sigma']);ids=np.arange(start,start+b,dtype=np.int64)
    children=dict(id=ids,pos=a['pos'][parents],role=a['role'][parents],energy=np.full(b,c['offspring_energy']),age=np.zeros(b,np.int64),parent=a['id'][parents],depth=a['depth'][parents]+1,genes=offspring)
    if c['encoding']=='fixed8':
        children['alleles']=adv.encode(offspring);children['genes']=adv.decode(children['alleles'])
    for i,pa,de,r in zip(ids,children['parent'],children['depth'],children['role']):s.extra['lineage'].append([int(i),int(pa),s.tick+1,int(de),int(r)])
    s.extra['second_parents'].extend(second.tolist())
    for k,v in children.items():a[k]=np.concatenate((a[k],v))
    s.extra['next_id']+=b;s.extra['mutations']+=m
    return b

def step(s):
    if s.tick>=10000: raise ValueError('tick limit reached')
    a=s.arrays; c=s.cfg
    if s.model=='life':
        from .acceleration import life
        old=a['field']; new=life(old,c['birth'],c['survival'],c['boundary']); s.extra.update(births=int(((old==0)&(new==1)).sum()),deaths=int(((old==1)&(new==0)).sum())); a['field']=new
    elif s.model=='lenia':
        old=a['field']; _,f=kernel(*old.shape,c['radius'],c['ring_center'],c['ring_width']); u=np.fft.irfft2(np.fft.rfft2(old)*f,s=old.shape,axes=(0,1)); G=2*np.exp(-((u-c['mu'])/c['sigma'])**2/2)-1; a['field']=np.clip(old+c['dt']*G,0,1)
    elif s.model not in ECOLOGY_MODELS:
        adv.advanced_step(s,kernel)
    else:
        # Bounded transaction for a tick that may exhaust lineage capacity.
        import copy
        backup={k:v.copy() for k,v in a.items()}; extra={**s.extra,'lineage':s.extra['lineage']}; length=len(extra['lineage']); states={k:copy.deepcopy(g.bit_generator.state) for k,g in s.rng.items()}
        try: ecology_step(s)
        except Exception:
            s.arrays=backup; del extra['lineage'][length:];
            if 'second_parents' in extra:del extra['second_parents'][length:]
            s.extra=extra
            for k,g in s.rng.items(): g.bit_generator.state=states[k]
            raise
    s.tick+=1
    return s

def metrics(s):
    a=s.arrays; R=a['field']; d={'tick':s.tick,'mass':float(R.sum()),'occupancy':float(R.mean())}
    if s.model=='life':
        p=d['occupancy']; d.update(alive=int(R.sum()),entropy=-p*math.log2(p)-(1-p)*math.log2(1-p) if 0<p<1 else 0.,births=s.extra['births'],deaths=s.extra['deaths'],edits=len(s.extra['edit_log'])); d['changed_fraction']=(d.get('births',0)+d.get('deaths',0))/R.size
    elif s.model in ECOLOGY_MODELS:
        n=len(a['id']); d.update(alive=n,foragers=int((a['role']==0).sum()),predators=int((a['role']==1).sum()),mean_energy=float(a['energy'].mean()) if n else 0.,mean_age=float(a['age'].mean()) if n else 0.,generation=int(a['depth'].max()) if n else 0,mutations=s.extra['mutations'],**s.extra['ledger']);
        occupied=np.unique(a['pos'][:,0]*s.cfg['width']+a['pos'][:,1]).size; d.update(occupied_cells=int(occupied),mean_occupied_density=n/occupied if occupied else 0.)
        for i in range(5): d[f'gene_{i}_mean']=float(a['genes'][:,i].mean()) if n else 0.; d[f'gene_{i}_variance']=float(a['genes'][:,i].var()) if n else 0.; d[f'gene_{i}_std']=math.sqrt(d[f'gene_{i}_variance'])
    if s.model=='evolution':
        d['sexual_births_total']=s.extra['next_id']-s.cfg['population'] if s.cfg['mating']=='sexual' else 0
        d['mean_fertility']=float(adv.fertility(*R.shape,s.cfg['resource_contrast']).mean())
    elif s.model=='multi-lenia':d['channel_b_mass']=float(a['channel_b'].sum())
    elif s.model=='reaction-diffusion':d['channel_u_mass']=float(a['channel_u'].sum())
    elif s.model=='boids':
        n=len(a['flock_pos']);vel=a['flock_vel'];speed=np.linalg.norm(vel,axis=1);d.update(boids=n,mean_speed=float(speed.mean()) if n else 0.,polarization=float(np.linalg.norm(np.sum(vel/np.maximum(speed[:,None],1e-15),axis=0))/n) if n else 0.)
    return d

def snapshot(s):
    a=s.arrays; result={'model':s.model,'config':s.cfg,'seed':s.seed,'tick':s.tick,'field':a['field'].tolist(),'agents':[], 'metrics':metrics(s)}
    if 'id' in a:
        result['agents']=[{'id':int(i),'y':int(p[0]),'x':int(p[1]),'role':int(r),'energy':float(e),'age':int(age),'genes':g.tolist()} for i,p,r,e,age,g in zip(a['id'],a['pos'],a['role'],a['energy'],a['age'],a['genes'])]
        if s.model=='evolution':
            for i,agent in enumerate(result['agents']):
                agent['parent']=int(a['parent'][i]);agent['second_parent']=s.extra['second_parents'][agent['id']]
                if 'alleles' in a:agent['alleles']=a['alleles'][i].tolist()
    if s.model=='boids':result['agents']=[{'id':i,'y':float(p[0]),'x':float(p[1]),'vy':float(v[0]),'vx':float(v[1])} for i,(p,v) in enumerate(zip(a['flock_pos'],a['flock_vel']))]
    if 'channel_b' in a:result['channel_b']=a['channel_b'].tolist()
    if 'channel_u' in a:result['channel_u']=a['channel_u'].tolist()
    return result
