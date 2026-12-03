"""Offline CLI and optional FFmpeg export."""
import argparse,json,shutil,subprocess,sys,hashlib,os
from pathlib import Path
from .core import PRESETS,preset,integer
from .models import initialize
from .storage import run,load,png,atomic,json_write
from .experiments import sweep

def export(path,kind,fps):
    path=Path(path);integer(fps,1,120);manifest=json.loads((path/'manifest.json').read_text(encoding='utf8'))
    def checked(p):
        expected=manifest.get('checksums',{}).get(p.relative_to(path).as_posix())
        if not expected or hashlib.sha256(p.read_bytes()).hexdigest()!=expected:raise ValueError('artifact missing or modified: '+p.name)
    def finish(p):
        manifest['checksums'][p.name]=hashlib.sha256(p.read_bytes()).hexdigest();manifest.setdefault('exports',{})[p.name]={'format':kind,**({'fps':fps,'source_stride':manifest['record_stride']} if kind=='mp4' else {})};json_write(path/'manifest.json',manifest);return p
    if kind=='png':
        target=path/'export.png'
        if target.exists():raise FileExistsError(target)
        checked(path/'checkpoint.npz');atomic(target,png(load(path/'checkpoint.npz')));return finish(target)
    ff=shutil.which('ffmpeg');frames=sorted((path/'frames').glob('*.png'))
    if not ff:raise ValueError('FFmpeg not installed; use PNG export')
    if not frames:raise ValueError('no recorded frames; rerun with --stride')
    expected_frames=sorted(k for k in manifest.get('checksums',{}) if k.startswith('frames/') and k.endswith('.png'))
    if [p.relative_to(path).as_posix() for p in frames]!=expected_frames:raise ValueError('recorded frame set mismatch')
    for p in frames:checked(p)
    # Sequential temporary numbered links/copies avoid platform-specific glob support.
    import tempfile
    target=path/'film.mp4'
    if target.exists():raise FileExistsError(target)
    with tempfile.TemporaryDirectory() as d:
        for i,p in enumerate(frames):shutil.copyfile(p,Path(d)/f'{i:06d}.png')
        tmp=Path(d)/'film.mp4';subprocess.run([ff,'-v','error','-nostdin','-framerate',str(fps),'-i',str(Path(d)/'%06d.png'),'-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-c:v','libx264','-pix_fmt','yuv420p',str(tmp)],check=True,timeout=300);atomic(target,tmp.read_bytes())
    return finish(target)

def main(argv=None):
    p=argparse.ArgumentParser(prog='aetherlife');sub=p.add_subparsers(dest='command',required=True)
    sub.add_parser('list-presets');sub.add_parser('hardware');a=sub.add_parser('serve');a.add_argument('--host',choices=['127.0.0.1'],default='127.0.0.1');a.add_argument('--port',type=int,default=8765)
    for cmd in ('run','resume','sweep'):
        a=sub.add_parser(cmd);a.add_argument('--out',required=True);a.add_argument('--steps',type=int,default=1000)
        a.add_argument('--backend',choices=['auto','numpy','vectorized','native','scalar','numba','cuda'])
        a.add_argument('--boids-backend',choices=['numpy','numba'])
        if cmd!='resume':a.add_argument('--preset',choices=PRESETS,required=True)
        if cmd=='run':a.add_argument('--seed',type=int,default=42);a.add_argument('--config',type=json.loads,default={})
        if cmd=='resume':a.add_argument('--checkpoint',required=True)
        if cmd!='sweep':
            a.add_argument('--stride',type=int,default=0);a.add_argument('--style',choices=['clean','documentary'],default='clean')
        else:a.add_argument('--vary',required=True);a.add_argument('--seeds',default='1,2,3,4,5');a.add_argument('--workers',type=int,default=1)
    a=sub.add_parser('export');a.add_argument('--run',required=True);a.add_argument('--format',choices=['png','mp4'],default='png');a.add_argument('--fps',type=int,default=30)
    for cmd in ('discover','hypotheses','longitudinal'):
        a=sub.add_parser(cmd);a.add_argument('--plan',required=True);a.add_argument('--out',required=True);a.add_argument('--workers',type=int,default=1)
    a=sub.add_parser('cinema');a.add_argument('--run',required=True);a.add_argument('--out',required=True);a.add_argument('--plan');a.add_argument('--format',choices=['landscape','portrait','preview']);a.add_argument('--fps',type=int);a.add_argument('--video',action='store_true')
    a=sub.add_parser('brief');a.add_argument('--experiment',required=True);a.add_argument('--out',required=True);a.add_argument('--metric')
    a=sub.add_parser('niches');a.add_argument('--checkpoint',required=True)
    args=p.parse_args(argv)
    old_backend=os.environ.get('AETHERLIFE_BACKEND');old_boids=os.environ.get('AETHERLIFE_BOIDS_BACKEND')
    if getattr(args,'backend',None):os.environ['AETHERLIFE_BACKEND']=args.backend
    if getattr(args,'boids_backend',None):os.environ['AETHERLIFE_BOIDS_BACKEND']=args.boids_backend
    try:
        if args.command=='hardware':
            from .acceleration import hardware
            print(json.dumps(hardware(),allow_nan=False));return
        if args.command=='serve':
            import uvicorn
            uvicorn.run('aetherlife.server:app',host=args.host,port=args.port);return
        if args.command=='list-presets':print('\n'.join(PRESETS));return
        def check_backend(model):
            if getattr(args,'backend',None) and model!='life':raise ValueError('--backend applies only to Life')
            if getattr(args,'boids_backend',None) and model!='boids':raise ValueError('--boids-backend applies only to boids')
        if args.command=='run':
            model,c=preset(args.preset,args.config);check_backend(model);result=run(initialize(model,c,args.seed),args.steps,args.out,args.stride,style=args.style)
        elif args.command=='resume':
            state=load(args.checkpoint);check_backend(state.model);result=run(state,args.steps,args.out,args.stride,style=args.style)
        elif args.command=='sweep':
            check_backend(preset(args.preset)[0]);key,val=args.vary.split('=',1);result=sweep(args.preset,key,[json.loads(v) for v in val.split(',')],[int(s) for s in args.seeds.split(',')],args.steps,args.out,workers=args.workers)
        elif args.command in ('discover','hypotheses'):
            from .research import discover,hypotheses,read_plan
            result=(discover if args.command=='discover' else hypotheses)(read_plan(args.plan),args.out,workers=args.workers)
        elif args.command=='longitudinal':
            from .longitudinal import longitudinal
            from .research import read_plan
            result=longitudinal(read_plan(args.plan),args.out,workers=args.workers)
        elif args.command=='cinema':
            from .cinema import produce,read_json
            if args.plan and (args.format is not None or args.fps is not None):raise ValueError('--format and --fps belong inside --plan when one is provided')
            result=produce(args.run,args.out,read_json(args.plan) if args.plan else None,args.video,args.format or 'landscape',24 if args.fps is None else args.fps)
        elif args.command=='brief':
            from .brief import brief
            result=brief(args.experiment,args.out,args.metric)
        elif args.command=='niches':
            from .research import niches
            result=niches(load(args.checkpoint))
        else:result=str(export(args.run,args.format,args.fps))
        print(json.dumps(result,allow_nan=False))
    except (ValueError,OSError,ArithmeticError,subprocess.SubprocessError) as e:p.exit(2,f'Error: {e}\n')
    finally:
        if old_backend is None:os.environ.pop('AETHERLIFE_BACKEND',None)
        else:os.environ['AETHERLIFE_BACKEND']=old_backend
        if old_boids is None:os.environ.pop('AETHERLIFE_BOIDS_BACKEND',None)
        else:os.environ['AETHERLIFE_BOIDS_BACKEND']=old_boids

if __name__=='__main__':main()
