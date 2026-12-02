"""Offline CLI and optional FFmpeg export."""
import argparse,json,shutil,subprocess,sys,hashlib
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
    sub.add_parser('list-presets');a=sub.add_parser('serve');a.add_argument('--host',choices=['127.0.0.1'],default='127.0.0.1');a.add_argument('--port',type=int,default=8765)
    for cmd in ('run','resume','sweep'):
        a=sub.add_parser(cmd);a.add_argument('--out',required=True);a.add_argument('--steps',type=int,default=1000)
        if cmd!='resume':a.add_argument('--preset',choices=PRESETS,required=True)
        if cmd=='run':a.add_argument('--seed',type=int,default=42);a.add_argument('--config',type=json.loads,default={})
        if cmd=='resume':a.add_argument('--checkpoint',required=True)
        if cmd!='sweep':
            a.add_argument('--stride',type=int,default=0);a.add_argument('--style',choices=['clean','documentary'],default='clean')
        else:a.add_argument('--vary',required=True);a.add_argument('--seeds',default='1,2,3,4,5')
    a=sub.add_parser('export');a.add_argument('--run',required=True);a.add_argument('--format',choices=['png','mp4'],default='png');a.add_argument('--fps',type=int,default=30)
    for cmd in ('discover','hypotheses'):
        a=sub.add_parser(cmd);a.add_argument('--plan',required=True);a.add_argument('--out',required=True)
    a=sub.add_parser('niches');a.add_argument('--checkpoint',required=True)
    args=p.parse_args(argv)
    try:
        if args.command=='serve':
            import uvicorn
            uvicorn.run('aetherlife.server:app',host=args.host,port=args.port);return
        if args.command=='list-presets':print('\n'.join(PRESETS));return
        if args.command=='run':model,c=preset(args.preset,args.config);result=run(initialize(model,c,args.seed),args.steps,args.out,args.stride,style=args.style)
        elif args.command=='resume':result=run(load(args.checkpoint),args.steps,args.out,args.stride,style=args.style)
        elif args.command=='sweep':
            key,val=args.vary.split('=',1);result=sweep(args.preset,key,[json.loads(v) for v in val.split(',')],[int(s) for s in args.seeds.split(',')],args.steps,args.out)
        elif args.command in ('discover','hypotheses'):
            from .research import discover,hypotheses,read_plan
            result=(discover if args.command=='discover' else hypotheses)(read_plan(args.plan),args.out)
        elif args.command=='niches':
            from .research import niches
            result=niches(load(args.checkpoint))
        else:result=str(export(args.run,args.format,args.fps))
        print(json.dumps(result,allow_nan=False))
    except (ValueError,OSError,ArithmeticError,subprocess.SubprocessError) as e:p.exit(2,f'Error: {e}\n')

if __name__=='__main__':main()
