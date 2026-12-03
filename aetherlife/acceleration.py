"""Optional exact integer backends. Reference NumPy remains always available."""
import os
import importlib
import platform
from functools import lru_cache
import numpy as np

BACKENDS = ('auto', 'numpy', 'vectorized', 'native', 'scalar', 'numba', 'cuda')


def _native():
    try:
        return importlib.import_module('aetherlife._native')
    except ImportError:
        return None


@lru_cache(maxsize=1)
def _jit():
    from numba import njit

    @njit(cache=False, fastmath=False)
    def stencil(p, b, s):
        h,w=p.shape[0]-2,p.shape[1]-2
        result=np.empty((h,w),np.uint8)
        for y in range(h):
            for x in range(w):
                n=(int(p[y,x])+int(p[y,x+1])+int(p[y,x+2])+int(p[y+1,x])+int(p[y+1,x+2])+int(p[y+2,x])+int(p[y+2,x+1])+int(p[y+2,x+2]))
                result[y,x]=((s if p[y+1,x+1] else b)>>n)&1
        return result
    return stencil


@lru_cache(maxsize=1)
def _cuda():
    import cupy as cp
    if cp.cuda.runtime.getDeviceCount() < 1:
        raise RuntimeError('no CUDA device')
    kernel=cp.RawKernel(r'''extern "C" __global__ void life(const unsigned char* a,unsigned char* out,int h,int w,int b,int s){
        int i=blockDim.x*blockIdx.x+threadIdx.x;
        if(i>=h*w)return;
        int y=i/w,x=i%w,k=y*(w+2)+x,p=w+2;
        int n=a[k]+a[k+1]+a[k+2]+a[k+p]+a[k+p+2]+a[k+2*p]+a[k+2*p+1]+a[k+2*p+2];
        out[i]=((a[k+p+1]?s:b)>>n)&1;
    }''','life')
    return cp,kernel


def resolve(request=None):
    request=os.environ.get('AETHERLIFE_BACKEND','auto') if request is None else request
    if request not in BACKENDS: raise ValueError('unknown Life backend')
    if request=='auto': return 'native' if _native() is not None else 'vectorized'
    if request in ('native','scalar') and _native() is None: raise ValueError('native extension unavailable; install opt-in native build or select numpy')
    if request=='numba':
        try: _jit()
        except Exception as e: raise ValueError(f'Numba unavailable: {e}') from e
    if request=='cuda':
        try: _cuda()
        except Exception as e: raise ValueError(f'CUDA unavailable: {e}') from e
    return request


def hardware():
    import importlib.util
    native=_native()
    from .parallel import worker_count
    result=dict(cpu=platform.processor() or platform.machine(),logical_cpus=os.cpu_count(),auto_workers=worker_count(0),native=native is not None,
                sse2=bool(native is not None and native.simd_available()),auto_backend=resolve('auto'),numba_installed=importlib.util.find_spec('numba') is not None,cuda_devices=0,cuda_status='CuPy not installed')
    if importlib.util.find_spec('cupy') is not None:
        try:
            import cupy as cp
            result['cuda_devices']=int(cp.cuda.runtime.getDeviceCount());result['cuda_status']='detected' if result['cuda_devices'] else 'no CUDA device'
        except Exception as e: result['cuda_status']=f'unavailable: {type(e).__name__}'
    return result


def life(a,birth,survival,boundary,backend=None):
    from .models import life_step
    selected=resolve(backend)
    if selected=='numpy':return life_step(a,birth,survival,boundary)
    if not isinstance(a,np.ndarray) or a.dtype!=np.uint8 or a.ndim!=2 or any(not 3<=v<=1024 for v in a.shape) or np.any(a>1):raise ValueError('invalid binary field')
    if boundary not in ('torus','dead') or any(type(v) is not int or not 0<=v<=8 for v in (*birth,*survival)):raise ValueError('invalid Life rules')
    p=np.ascontiguousarray(np.pad(a,1,mode='wrap' if boundary=='torus' else 'constant'))
    b=sum(1<<v for v in set(birth));s=sum(1<<v for v in set(survival))
    if selected=='vectorized':
        h,w=a.shape
        n=p[:h,:w]+p[:h,1:w+1]+p[:h,2:w+2]+p[1:h+1,:w]+p[1:h+1,2:w+2]+p[2:h+2,:w]+p[2:h+2,1:w+1]+p[2:h+2,2:w+2]
        table=np.array([(mask>>i)&1 for mask in (b,s) for i in range(9)],dtype=np.uint8)
        return table[n+9*a]
    if selected=='numba':return _jit()(p,b,s)
    out=np.empty_like(a,order='C')
    if selected in ('native','scalar'):
        _native().stencil(p,out,*a.shape,b,s,int(selected=='native'));return out
    try:
        cp,kernel=_cuda();src=cp.asarray(p);dst=cp.empty(a.shape,dtype=cp.uint8);h,w=a.shape
        kernel(((h*w+255)//256,),(256,),(src,dst,np.int32(h),np.int32(w),np.int32(b),np.int32(s)))
        return cp.asnumpy(dst)
    except Exception as e:raise ValueError(f'CUDA execution failed: {e}') from e


@lru_cache(maxsize=1)
def _boids_jit():
    from numba import njit

    @njit(cache=False, fastmath=False)
    def move(pos,vel,h,w,perception2,separation2,speed_limit,cohesion,alignment,separation):
        n=len(pos); result=np.empty_like(vel); nxt=np.empty_like(pos)
        for i in range(n):
            cy=cx=ay=ax=ry=rx=0.; count=close_count=0
            for j in range(n):
                dy=(pos[j,0]-pos[i,0]+h/2)%h-h/2
                dx=(pos[j,1]-pos[i,1]+w/2)%w-w/2
                d2=dy*dy+dx*dx
                if i!=j and d2<=perception2:
                    count+=1;cy+=dy;cx+=dx;ay+=vel[j,0]-vel[i,0];ax+=vel[j,1]-vel[i,1]
                    if d2<separation2 and d2>0:
                        close_count+=1;weight=1./max(d2,1e-12);ry+=dy*weight;rx+=dx*weight
            count=max(1,count);close_count=max(1,close_count)
            vy=vel[i,0]+cohesion*(cy/count)+alignment*(ay/count)+separation*(-ry/close_count)
            vx=vel[i,1]+cohesion*(cx/count)+alignment*(ax/count)+separation*(-rx/close_count)
            scale=min(1.,speed_limit/max(np.sqrt(vy*vy+vx*vx),1e-15))
            vy*=scale;vx*=scale;result[i,0]=vy;result[i,1]=vx
            yy=(pos[i,0]+vy)%h;xx=(pos[i,1]+vx)%w
            nxt[i,0]=0. if yy>=h else yy;nxt[i,1]=0. if xx>=w else xx
        return nxt,result
    return move


def resolve_boids():
    request=os.environ.get('AETHERLIFE_BOIDS_BACKEND','numpy')
    if request not in ('numpy','numba'):raise ValueError('unknown boids backend')
    if request=='numba':
        try:_boids_jit()
        except Exception as e:raise ValueError(f'Numba unavailable: {e}') from e
    return request

def boids(pos,vel,c):
    from .advanced import boid_step
    if resolve_boids()=='numpy':return boid_step(pos,vel,c)
    try:
        return _boids_jit()(pos,vel,c['height'],c['width'],c['perception']**2,c['separation_radius']**2,c['speed_limit'],c['cohesion'],c['alignment'],c['separation'])
    except Exception as e:raise ValueError(f'Numba boids execution failed: {e}') from e


def backend_details(selected):
    """Manifest metadata, not a claim that the selected backend ran successfully."""
    from importlib.metadata import version
    if selected in ('native','scalar'):
        import hashlib
        from pathlib import Path
        n=_native()
        return {'extension_sha256':hashlib.sha256(Path(n.__file__).read_bytes()).hexdigest(),
                'compiled_sse2':bool(n.simd_available()),'machine':platform.machine()}
    if selected=='numba':return {'numba':version('numba'),'llvmlite':version('llvmlite')}
    if selected=='cuda':
        cp,_=_cuda()
        return {'cupy':cp.__version__,'cuda_runtime':int(cp.cuda.runtime.runtimeGetVersion()),
                'cuda_driver':int(cp.cuda.runtime.driverGetVersion()),'device':int(cp.cuda.runtime.getDevice())}
    return {'numpy':np.__version__}
