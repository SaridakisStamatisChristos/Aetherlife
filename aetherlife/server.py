"""Loopback single-session laboratory; serialize commands and completed ticks."""
import asyncio,threading,uuid,os,json
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI,Request,HTTPException,WebSocket,WebSocketDisconnect
from fastapi.responses import HTMLResponse,Response
from .core import PRESETS,preset,integer
from .models import initialize,step,snapshot,metrics
from .storage import checkpoint,restore,png,MAX_ARCHIVE
from .experiments import sweep

class Lab:
    def __init__(self):self.lock=threading.RLock();self.reset('life-classics',42,{})
    def reset(self,name,seed,overrides):
        model,c=preset(name,overrides);self.state=initialize(model,c,seed);self.running=False;self.speed=15;self.revision=getattr(self,'revision',-1)+1;self.id=uuid.uuid4().hex;self.history=[metrics(self.state)];self.error=''
    def tick(self):
        step(self.state);self.history.append(metrics(self.state));self.history=self.history[-600:];self.revision+=1
    def view(self):return {**snapshot(self.state),'revision':self.revision,'session':self.id,'running':self.running,'speed':self.speed,'error':self.error,'history':self.history}
lab=Lab(); exp_lock=threading.Lock(); job={}; stop=threading.Event()

@asynccontextmanager
async def lifespan(app):
    async def clock():
        while True:
            with lab.lock:
                if lab.running:
                    try:lab.tick()
                    except Exception as e:lab.running=False;lab.error=str(e)
                delay=1/lab.speed if lab.running else .05
            await asyncio.sleep(delay)
    task=asyncio.create_task(clock())
    try:yield
    finally:task.cancel();stop.set()
app=FastAPI(lifespan=lifespan); ws_slots=asyncio.Semaphore(4)

def local(headers):
    host=headers.get('host','');origin=headers.get('origin')
    return host.split(':')[0] in ('127.0.0.1','localhost','testserver') and (origin is None or origin in ('http://'+host,'https://'+host))

@app.middleware('http')
async def guard(req:Request,call_next):
    if not local(req.headers):return Response('Loopback origin required',403)
    if req.method=='POST' and req.url.path!='/api/checkpoint':
        length=req.headers.get('content-length')
        if length is None or not length.isdecimal() or int(length)>65536: return Response('Request requires bounded Content-Length',413)
    return await call_next(req)

@app.get('/')
def home():return HTMLResponse(Path(__file__).with_name('lab.html').read_text(encoding='utf8'))
@app.get('/api/presets')
def presets():return {k:{'model':preset(k)[0],'config':preset(k)[1]} for k in PRESETS}
@app.get('/api/snapshot')
def view():
    with lab.lock:return lab.view()
@app.post('/api/command')
def command(data:dict):
    try:
        with lab.lock:
            cmd=data['command']
            if cmd=='reset':lab.reset(data['preset'],data['seed'],data.get('config',{}))
            else:
                if data.get('session')!=lab.id:raise ValueError('stale session')
                if cmd=='play':lab.running=True
                elif cmd=='pause':lab.running=False
                elif cmd=='speed':lab.speed=integer(data['speed'],1,60)
                elif cmd=='step':
                    if lab.running:raise ValueError('pause before step')
                    lab.tick()
                elif cmd=='brush':
                    if lab.running or lab.state.model!='life':raise ValueError('brush requires paused Life')
                    a=lab.state.arrays['field'];y=integer(data['y'],0,a.shape[0]-1);x=integer(data['x'],0,a.shape[1]-1)
                    if len(lab.state.extra['edit_log'])>=10000:raise ValueError('edit log capacity')
                    a[y,x]=1-a[y,x];lab.state.extra['edit_log'].append([lab.state.tick,y,x,int(a[y,x])]);lab.history[-1]=metrics(lab.state)
                else:raise ValueError('unknown command')
                lab.revision+=1
            return lab.view()
    except (ValueError,TypeError,KeyError,ArithmeticError) as e:raise HTTPException(400,str(e)) from e
@app.get('/api/checkpoint')
def save():
    with lab.lock:return Response(checkpoint(lab.state),media_type='application/octet-stream',headers={'Content-Disposition':'attachment; filename=checkpoint.npz'})
@app.post('/api/checkpoint')
async def upload(req:Request):
    b=bytearray()
    async for chunk in req.stream():
        if len(b)+len(chunk)>MAX_ARCHIVE:raise HTTPException(413,'checkpoint too large')
        b.extend(chunk)
    try:s=restore(bytes(b))
    except ValueError as e:raise HTTPException(400,str(e)) from e
    with lab.lock:
        lab.state=s;lab.running=False;lab.id=uuid.uuid4().hex;lab.revision+=1;lab.history=[metrics(s)];lab.error='';return lab.view()
@app.get('/api/png')
def image():
    with lab.lock:return Response(png(lab.state),media_type='image/png',headers={'Content-Disposition':'attachment; filename=world.png'})
@app.websocket('/ws')
async def ws(socket:WebSocket):
    if not local(socket.headers) or ws_slots.locked():await socket.close(code=1008);return
    await ws_slots.acquire()
    try:
        await socket.accept()
        while True:
            with lab.lock:data=lab.view()
            await asyncio.wait_for(socket.send_json(data),timeout=5);await asyncio.sleep(.2)
    except (WebSocketDisconnect,TimeoutError,RuntimeError):return
    finally:ws_slots.release()
@app.post('/api/experiment')
def experiment(data:dict):
    with exp_lock:
        if job.get('status')=='running':raise HTTPException(409,'experiment already running')
        # Validate cheaply before starting. Worker owns separate states.
        try:
            name=data['preset'];key=data['key'];values=data['values'];seeds=data['seeds'];steps=data['steps'];overrides=data.get('config',{});preset(name,overrides);integer(steps,1,10000)
        except (KeyError,ValueError,TypeError) as e:raise HTTPException(400,str(e)) from e
        ident=uuid.uuid4().hex;stop.clear();job.clear();job.update(id=ident,status='running',completed=0)
        def progress(n,total):
            with exp_lock:job.update(completed=n,total=total)
        def worker():
            try:
                out=Path('runs')/ident;result=sweep(name,key,values,seeds,steps,out,cancel=stop.is_set,progress=progress,overrides=overrides)
                with exp_lock:job.update(status=json.loads((out/'manifest.json').read_text(encoding='utf8'))['status'],results=result,path=str(out))
            except Exception as e:
                with exp_lock:job.update(status='failed',error=str(e))
        threading.Thread(target=worker,daemon=True).start();return dict(job)
@app.get('/api/experiment')
def status():
    with exp_lock:return dict(job)
@app.post('/api/cancel')
def cancel():stop.set();return {'cancel_requested':True}
