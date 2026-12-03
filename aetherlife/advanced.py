"""Campaign G models. Pure deterministic numerical kernels; no I/O.

Each public step consumes completed state only. The original v1 models do not
use these kernels. All spatial continuous models use periodic boundaries.
"""
from functools import lru_cache
import numpy as np


def circular(a, transform):
    return np.fft.irfft2(np.fft.rfft2(a)*transform,s=a.shape,axes=(0,1))


def ring_seed(h,w,r,centers):
    y,x=np.ogrid[:h,:w]; a=np.zeros((h,w))
    for yy,xx in centers:
        dy=np.abs(y-yy); dx=np.abs(x-xx)
        d=np.hypot(np.minimum(dy,h-dy),np.minimum(dx,w-dx))/r
        a+=.8*np.exp(-((d-.55)/.2)**2)
    return np.clip(a,0,1)


def multi_step(a,b,c,transform):
    u,v=circular(a,transform),circular(b,transform); t=c['coupling']
    g=lambda x,mu,sigma:2*np.exp(-.5*((x-mu)/sigma)**2)-1
    return (np.clip(a+c['dt']*g((1-t)*u+t*v,c['mu'],c['sigma']),0,1),
            np.clip(b+c['dt']*g((1-t)*v+t*u,c['mu2'],c['sigma2']),0,1))


@lru_cache(maxsize=8)
def smooth_kernels(h,w,inner,outer):
    y=np.minimum(np.arange(h),h-np.arange(h))[:,None]; x=np.minimum(np.arange(w),w-np.arange(w))[None,:]
    r=np.hypot(y,x)
    # Half-cell anti-aliased disk and disjoint soft annulus.
    i=np.clip(inner+.5-r,0,1); o=np.clip(outer+.5-r,0,1)-i
    i/=i.sum();o/=o.sum()
    result=tuple(np.fft.rfft2(k) for k in (i,o))
    for k in (i,o,*result): k.flags.writeable=False
    return i,o,*result


def smooth_transition(m,n,c):
    def sig(x,center,width): return 1/(1+np.exp(np.clip(-4*(x-center)/width,-700,700)))
    mix=sig(m,.5,c['alpha_m'])
    lo=(1-mix)*c['birth_low']+mix*c['survive_low'];hi=(1-mix)*c['birth_high']+mix*c['survive_high']
    return sig(n,lo,c['alpha_n'])*(1-sig(n,hi,c['alpha_n']))


def smooth_step(a,c):
    _,_,i,o=smooth_kernels(*a.shape,c['inner_radius'],c['outer_radius'])
    target=smooth_transition(circular(a,i),circular(a,o),c)
    return np.clip((1-c['dt'])*a+c['dt']*target,0,1)


def laplace(a):
    return sum(np.roll(a,d,axis) for axis in (0,1) for d in (-1,1))-4*a


def gray_scott(u,v,c):
    reaction=u*v*v;f=c['feed'];k=c['kill'];dt=c['dt']
    return (np.clip(u+dt*(c['diffusion_u']*laplace(u)-reaction+f*(1-u)),0,1),
            np.clip(v+dt*(c['diffusion_v']*laplace(v)+reaction-(f+k)*v),0,1))


def boid_field(pos,h,w):
    cells=pos.astype(np.int64); counts=np.bincount(cells[:,0]*w+cells[:,1],minlength=h*w).reshape(h,w)
    return counts.astype(float)/max(1,len(pos))


def boid_step(pos,vel,c):
    """Exact local neighborhoods, periodic minimal image; O(N²) work, O(64N) scratch.

    N<=1024, synchronous updates. Coincident agents have zero separation
    displacement. At half-box ties the negative image is chosen deterministically.
    """
    box=np.array([c['height'],c['width']]); n=len(pos); result=np.empty_like(vel)
    for start in range(0,n,64):
        end=min(start+64,n); delta=(pos[None,:,:]-pos[start:end,None,:]+box/2)%box-box/2
        d2=np.sum(delta*delta,axis=2);near=d2<=c['perception']**2
        near[np.arange(end-start),np.arange(start,end)]=False
        count=np.maximum(near.sum(axis=1),1)[:,None]
        center=np.sum(delta*near[:,:,None],axis=1)/count
        align=np.sum((vel[None,:,:]-vel[start:end,None,:])*near[:,:,None],axis=1)/count
        close=near&(d2<c['separation_radius']**2)&(d2>0)
        repulse=-np.sum(delta*(close/np.maximum(d2,1e-12))[:,:,None],axis=1)/np.maximum(close.sum(axis=1),1)[:,None]
        new=vel[start:end]+c['cohesion']*center+c['alignment']*align+c['separation']*repulse
        norm=np.linalg.norm(new,axis=1);result[start:end]=new*np.minimum(1,c['speed_limit']/np.maximum(norm,1e-15))[:,None]
    next_pos=(pos+result)%box
    # Floating remainder of a tiny negative input can round to the upper edge.
    return np.where(next_pos>=box,0.,next_pos),result


def advanced_initialize(model,c,g):
    h,w=c['height'],c['width']
    if model=='multi-lenia':
        return {'field':ring_seed(h,w,c['radius'],[(h//3,w//3)]),'channel_b':ring_seed(h,w,c['radius'],[(2*h//3,2*w//3)])}
    if model=='smoothlife':
        if c['smooth_seed']=='rings':a=ring_seed(h,w,c['outer_radius'],[(h//3,w//3),(2*h//3,2*w//3)])
        else:
            r=c['outer_radius'];a=np.zeros((h,w));y,x=np.ogrid[:h,:w]
            count=max(1,min(256,round(h*w/(6*r*r))))
            for yy,xx in g.integers([0,0],[h,w],size=(count,2)):
                dy=np.abs(y-yy);dx=np.abs(x-xx);dist=np.hypot(np.minimum(dy,h-dy),np.minimum(dx,w-dx))
                a=np.maximum(a,np.clip(g.uniform(.45,.9)*r+.5-dist,0,1))
        return {'field':a}
    if model=='reaction-diffusion':
        u=np.ones((h,w));v=np.zeros((h,w));r=max(1,min(h,w)//10)
        if c['spot_count']==1:
            sl=(slice(h//2-r,h//2+r+1),slice(w//2-r,w//2+r+1));u[sl]=.45+.1*g.random(u[sl].shape);v[sl]=.2+.1*g.random(v[sl].shape)
        else:
            y,x=np.ogrid[:h,:w];r=max(1,min(h,w)//20);mask=np.zeros((h,w),bool)
            for yy,xx in g.integers([0,0],[h,w],size=(c['spot_count'],2)):
                dy=np.abs(y-yy);dx=np.abs(x-xx);mask|=(np.minimum(dy,h-dy)**2+np.minimum(dx,w-dx)**2<=r*r)
            u[mask]=.45+.1*g.random(int(mask.sum()));v[mask]=.2+.1*g.random(int(mask.sum()))
        return {'field':v,'channel_u':u}
    if model=='boids':
        n=c['boid_count'];pos=g.random((n,2))*[h,w];angle=g.uniform(0,2*np.pi,n);vel=np.column_stack((np.sin(angle),np.cos(angle)))*c['speed_limit']*.7
        return {'field':boid_field(pos,h,w),'flock_pos':pos,'flock_vel':vel}
    raise ValueError('unknown advanced model')


def advanced_step(s,kernel):
    a=s.arrays;c=s.cfg
    if s.model=='multi-lenia':
        _,f=kernel(*a['field'].shape,c['radius'],c['ring_center'],c['ring_width'])
        a['field'],a['channel_b']=multi_step(a['field'],a['channel_b'],c,f)
    elif s.model=='smoothlife':a['field']=smooth_step(a['field'],c)
    elif s.model=='reaction-diffusion':a['channel_u'],a['field']=gray_scott(a['channel_u'],a['field'],c)
    elif s.model=='boids':
        from .acceleration import boids
        a['flock_pos'],a['flock_vel']=boids(a['flock_pos'],a['flock_vel'],c)
        a['field']=boid_field(a['flock_pos'],c['height'],c['width'])
    else:raise ValueError('unknown advanced model')


@lru_cache(maxsize=8)
def fertility(h,w,contrast):
    """Stationary spatial regrowth multiplier, between 1-c and 1+c."""
    y,x=np.ogrid[:h,:w];a=1+contrast*np.cos(2*np.pi*y/h)*np.cos(2*np.pi*x/w);a.flags.writeable=False
    return a


def encode(genes):
    return np.rint(np.clip(genes,0,1)*255).astype(np.uint8)


def decode(alleles):
    return alleles.astype(np.float64)/255


def mating_pairs(eligible,roles,cells,cap,rng):
    """Disjoint pairs of eligible, same-role co-located adults in seeded order."""
    if cap<=0:return np.empty((0,2),dtype=np.int64)
    waiting={};pairs=[]
    for i in rng.permutation(eligible):
        key=(int(roles[i]),int(cells[i]));j=waiting.pop(key,None)
        if j is None:waiting[key]=int(i)
        else:
            pairs.append((j,int(i)))
            if len(pairs)==cap:break
    return np.array(pairs,dtype=np.int64).reshape(-1,2)
