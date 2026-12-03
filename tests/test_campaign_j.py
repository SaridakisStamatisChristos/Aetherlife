import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import io
from PIL import Image
import pytest
from aetherlife.cinema import Source,default_plan,validate_plan,frame_at,produce,stamp,write_narration_inputs,render_frame
from aetherlife.brief import brief
from aetherlife.models import initialize
from aetherlife.storage import run,json_write
from aetherlife.core import preset
from aetherlife.experiments import sweep
from aetherlife.research import discover,hypotheses


def digest_file(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def hashes(p):return {x.relative_to(p).as_posix():digest_file(x) for x in p.rglob('*') if x.is_file()}

@pytest.fixture
def recorded(tmp_path):
    p=tmp_path/'source';run(initialize('life',dict(width=16,height=20,pattern='glider'),42),7,p,2);return p


def plan(source):
    return dict(schema=1,format='preview',fps=24,shots=[dict(first_tick=0,last_tick=6,frames=7,camera_start=[.5,.5,1.],camera_end=[.8,.2,2.]),dict(first_tick=2,last_tick=4,frames=3,camera_start=[.1,.9,4.],camera_end=[.5,.5,1.])])


def test_exact_mapping(recorded,tmp_path):
    before=hashes(recorded);src=Source(recorded);p=plan(src);timeline=validate_plan(p,src)
    expected=[0,2,2,4,4,6,6,2,4,4]
    result=produce(recorded,tmp_path/'a',p);repeat=produce(recorded,tmp_path/'b',p)
    assert result==repeat and hashes(tmp_path/'a')==hashes(tmp_path/'b') and hashes(recorded)==before
    out=tmp_path/'a'; rows=list(csv.DictReader((out/'frame-map.csv').open()))
    assert [int(r['source_tick']) for r in rows]==expected
    assert [int(r['frame']) for r in rows]==list(range(10))
    assert all(r['source_sha256']==digest_file(recorded/'frames'/f'{int(r["source_tick"]):06d}.png') for r in rows)
    assert result['status']=='complete' and result['total_frames']==10
    assert all(digest_file(out/k)==v for k,v in result['checksums'].items())
    assert timeline['shots'][1]['start_frame']==7 and timeline['shots'][1]['end_frame']==10
    assert json.loads((out/'scene-interchange.json').read_text())['audio'] is None
    assert '00:00:00,291 --> 00:00:00,416' in (out/'captions.srt').read_text()
    assert (out/'remotion-entry.mjs').is_file() and not (out/'hyperframes-entry.html').exists()
    assert 'ticks 2 to 4' in (out/'aethermotion-script.txt').read_text()
    with Image.open(out/'frames/000000.png') as im:assert im.size==(640,360) and im.mode=='RGB'
    with pytest.raises(FileExistsError):produce(recorded,out,p)
    with pytest.raises(ValueError):produce(recorded,recorded/'inside',p)


@pytest.mark.parametrize('bad',[{'schema':True},{'fps':0},{'fps':61},{'fps':False},{'format':[]},{'format':'other'},{'shots':[]},{'extra':0}])
def test_invalid_plan(recorded,bad):
    s=Source(recorded);p=plan(s);p.update(bad)
    with pytest.raises(ValueError):validate_plan(p,s)


@pytest.mark.parametrize('bad',[{'first_tick':1},{'last_tick':7},{'frames':True},{'frames':1},{'frames':901},{'camera_start':[0,0,float('nan')]},{'camera_end':[1,1,4.1]},{'camera_start':[0,0]},{'url':'remote'}])
def test_invalid_shot(recorded,bad):
    s=Source(recorded);p=plan(s);p['shots'][0].update(bad)
    with pytest.raises(ValueError):validate_plan(p,s)


def test_budget(recorded):
    s=Source(recorded);p=plan(s);p['format']='landscape';p['shots'][0]['frames']=900
    with pytest.raises(ValueError):validate_plan(p,s)


@pytest.mark.parametrize('kind',['missing','changed','extra','bad-size','incomplete','unrecorded','bad-metric','bad-config','wrong-mode'])
def test_corrupt_source(recorded,kind,tmp_path):
    p=recorded/'frames/000002.png';m=json.loads((recorded/'manifest.json').read_text())
    if kind=='missing':p.unlink()
    elif kind=='changed':p.write_bytes(b'wrong')
    elif kind=='extra':(p.parent/'extra.png').write_bytes(b'extra')
    elif kind in ('bad-size','wrong-mode'):
        Image.new('RGB' if kind=='bad-size' else 'L',(1,1) if kind=='bad-size' else (80,100)).save(p);m['checksums']['frames/000002.png']=digest_file(p)
    elif kind=='incomplete':m['status']='cancelled'
    elif kind=='unrecorded':m['record_stride']=0
    elif kind=='bad-config':m['config_hash']='bad'
    else:
        metric=recorded/'metrics.csv';rows=list(csv.DictReader(metric.open()));rows[2]['alive']='nan'
        with metric.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
        m['checksums']['metrics.csv']=digest_file(metric)
    json_write(recorded/'manifest.json',m)
    with pytest.raises((ValueError,OSError)):produce(recorded,tmp_path/'out')
    assert not (tmp_path/'out').exists()


def test_documentary_rejected(tmp_path):
    p=tmp_path/'source';run(initialize('life',dict(width=16,height=16),1),2,p,1,style='documentary')
    with pytest.raises(ValueError,match='clean frames'):Source(p)


def test_resume_tick_start(tmp_path):
    from aetherlife.models import step
    s=initialize('life',dict(width=16,height=16),1);step(s);step(s);p=tmp_path/'run';run(s,4,p,2)
    src=Source(p);assert src.ticks==[2,4,6]
    t=validate_plan(default_plan(src,'preview'),src);assert frame_at(t['shots'][0],0,src.ticks)[0]==2


def test_crop_pixel_oracle():
    im=Image.new('RGB',(4,4),'red');im.putpixel((3,3),(0,255,0));b=io.BytesIO();im.save(b,format='PNG')
    data=render_frame(b.getvalue(),(4,4),[1,1,4]);out=Image.open(io.BytesIO(data));assert set(out.get_flattened_data())=={(0,255,0)}
    data=render_frame(b.getvalue(),(8,4),[.5,.5,1]);out=Image.open(io.BytesIO(data));assert out.getpixel((0,0))==(9,17,30) and out.getpixel((5,3))==(0,255,0)


@pytest.mark.parametrize('name',['life-classics','lenia-rings','lenia-duet','smoothlife-bloom','gray-scott','boid-flock','evolution-islands','predator-prey','scarcity-evolution'])
def test_all_model_families(tmp_path,name):
    model,c=preset(name);p=tmp_path/'source';run(initialize(model,c,42),2,p,1)
    s=Source(p);assert s.ticks==[0,1,2] and s.observation(0,2)


def test_narration_chunking(tmp_path):
    lines=['word '*70+'end' for _ in range(100)];files=write_narration_inputs(tmp_path,'AetherLife: test',lines)
    flat=[]
    for f in files:
        p=json.loads((tmp_path/f).read_text());sc=p['scenes'];assert 2<=len(sc)<=30 and sum(s['duration'] for s in sc)<=180
        assert all(2<=s['duration']<=15 and len(s['narration'])<=380 and len(s['subtitle'])<=160 for s in sc);flat.extend(s['narration'] for s in sc)
    assert flat==lines


def test_video(recorded,tmp_path):
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):pytest.skip('optional ffmpeg/ffprobe unavailable; mandatory CI scientific job exercises video')
    p=plan(Source(recorded));out=tmp_path/'film';m=produce(recorded,out,p,True)
    assert m['video']==dict(codec='h264',pixel_format='yuv420p',frames=10,width=640,height=360,fps=24,full_decode=True,audio=False)
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_streams','-of','json',str(out/'film.mp4')]))
    assert len(probe['streams'])==1 and int(probe['streams'][0]['nb_read_frames'])==10
    assert 'src="film.mp4"' in (out/'hyperframes-entry.html').read_text()


def test_cli(recorded,tmp_path):
    out=tmp_path/'film';p=subprocess.run([sys.executable,'-m','aetherlife.cli','cinema','--run',str(recorded),'--out',str(out),'--format','preview'],capture_output=True,text=True,check=True);assert json.loads(p.stdout)['status']=='complete'


def test_sweep_brief(tmp_path):
    src=tmp_path/'sweep';sweep('life-classics','density',[.1,.2],[1,2],4,src,overrides=dict(width=16,height=16,pattern='random'))
    result=brief(src,tmp_path/'brief');assert result['kind']=='sweep' and len(result['observations'])==2
    assert all(r['n']==2 for r in result['observations']);assert 'Descriptive comparisons only' in result['narration'][-1]
    with pytest.raises(ValueError):brief(src,src/'inside')
    with pytest.raises(ValueError):brief(src,tmp_path/'bad','not-a-metric')
    (src/'aggregate.csv').write_text('tampered')
    with pytest.raises(ValueError,match='integrity'):brief(src,tmp_path/'tampered')


def test_research_briefs(tmp_path):
    root=Path(__file__).parents[1]/'examples/plans';p=json.loads((root/'hypotheses.json').read_text());p['steps']=3;p['seeds']=[1,2];p['bootstrap_draws']=100
    src=tmp_path/'hypotheses';expected=hypotheses(p,src);result=brief(src,tmp_path/'hyp-brief');assert len(result['observations'])==len(expected)
    for a,b in zip(result['observations'],expected):assert a['status']==b['status'] and (a.get('p_holm')==b['p_holm'])
    p=json.loads((root/'discovery.json').read_text());p.update(steps=3,evaluations=3,holdout_elites=2,training_seeds=[1,2],holdout_seeds=[3,4]);src=tmp_path/'discovery';expected=discover(p,src);result=brief(src,tmp_path/'disc-brief')
    for r in result['observations']:assert r['holdout_mean_quality']==expected[r['method']]['holdout_mean_quality']
    with pytest.raises(ValueError):brief(src,tmp_path/'bad',metric='quality')


def test_missing_ffmpeg(recorded,tmp_path,monkeypatch):
    monkeypatch.setattr(shutil,'which',lambda _:None)
    with pytest.raises(ValueError,match='FFmpeg'):produce(recorded,tmp_path/'bad',video=True)
    assert not (tmp_path/'bad').exists()


def test_failed_render_manifest(recorded,tmp_path,monkeypatch):
    import aetherlife.cinema as c
    def fail(*args):raise OSError('injected error')
    monkeypatch.setattr(c,'render_frame',fail)
    with pytest.raises(OSError):produce(recorded,tmp_path/'bad',format='preview')
    m=json.loads((tmp_path/'bad/manifest.json').read_text());assert m['status']=='failed' and 'checksums' not in m


def test_duplicate_plan_and_conflicting_flags(recorded,tmp_path):
    from aetherlife.cinema import read_json
    p=tmp_path/'plan.json';p.write_text('{"schema":1,"schema":1}')
    with pytest.raises(ValueError,match='duplicate'):read_json(p)
    p.write_text(json.dumps(plan(Source(recorded))))
    r=subprocess.run([sys.executable,'-m','aetherlife.cli','cinema','--run',str(recorded),'--out',str(tmp_path/'bad'),'--plan',str(p),'--fps','20'],capture_output=True,text=True)
    assert r.returncode==2 and 'belong inside' in r.stderr


def test_rehashed_wrong_statistics(tmp_path):
    root=Path(__file__).parents[1]/'examples/plans';p=json.loads((root/'hypotheses.json').read_text());p['steps']=3;p['seeds']=[1,2];p['bootstrap_draws']=100
    src=tmp_path/'hypotheses';hypotheses(p,src);m=json.loads((src/'manifest.json').read_text());r=json.loads((src/'results.json').read_text());r[0]['mean_difference']+=.1
    json_write(src/'results.json',r);m['checksums']['results.json']=digest_file(src/'results.json');json_write(src/'manifest.json',m)
    with pytest.raises(ValueError,match='paired effect mismatch'):brief(src,tmp_path/'bad')


def test_zero_population_and_undefined_overlap(tmp_path):
    p=tmp_path/'empty';run(initialize('ecology',dict(width=16,height=16,population=0,predators=0),1),3,p,1)
    s=Source(p);assert 'Living agents: 0 to 0' in s.observation(0,3)
    root=Path(__file__).parents[1]/'examples/plans';q=json.loads((root/'hypotheses.json').read_text());q['steps']=2;q['seeds']=[1,2];q['bootstrap_draws']=100;q['config']['predators']=0;q['hypotheses']=[q['hypotheses'][1]];q['ablations']=[]
    src=tmp_path/'hyp';hypotheses(q,src);r=brief(src,tmp_path/'brief');assert r['observations'][0]['status']=='undefined' and 'no significance' in r['narration'][1]
