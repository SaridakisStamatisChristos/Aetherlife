import os,subprocess,sys,time,socket,urllib.request,json,platform,statistics
from pathlib import Path
from playwright.sync_api import sync_playwright

def test_lab_browser(tmp_path):
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    url=f'http://127.0.0.1:{port}';p=subprocess.Popen([sys.executable,'-m','aetherlife.cli','serve','--port',str(port)],cwd=Path(__file__).resolve().parents[1],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                with urllib.request.urlopen(url,timeout=.5) as r:assert r.status==200
                break
            except OSError:time.sleep(.1)
        else:raise AssertionError('server did not start')
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.getenv('AETHERLIFE_CHROMIUM') or None,args=['--no-sandbox']);page=browser.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(url);page.locator('#connection').filter(has_text='connected').wait_for();page.locator('#step').click();page.wait_for_function("document.querySelector('#tick').textContent==='1'")
            page.locator('#brush').click();page.locator('#world').click(position={'x':300,'y':300});page.wait_for_function("document.querySelector('#inspect').textContent.includes('value')");page.locator('#brush').click()
            for preset in ['lenia-rings','predator-prey','scarcity-evolution']:
                page.select_option('#preset',preset);page.locator('#reset').click();page.wait_for_function("document.querySelector('#tick').textContent==='0'");page.locator('#step').click();page.wait_for_function("document.querySelector('#tick').textContent==='1'")
            for preset,model,metric in [('lenia-duet','multi-lenia','channel_b_mass'),('smoothlife-bloom','smoothlife','mass'),('smoothlife-rings','smoothlife','mass'),('gray-scott','reaction-diffusion','channel_u_mass'),('gray-scott-garden','reaction-diffusion','channel_u_mass'),('boid-flock','boids','polarization'),('evolution-clonal','evolution','sexual_births_total'),('evolution-islands','evolution','sexual_births_total')]:
                page.select_option('#preset',preset);page.locator('#reset').click();page.wait_for_function("model=>state.model===model&&state.tick===0",arg=model);page.locator('#step').click();page.wait_for_function("state.tick===1");assert page.locator('#metric option[value='+metric+']').count()==1
                page.locator('#world').click(position={'x':300,'y':300});assert 'value' in page.locator('#inspect').inner_text()
                if model=='multi-lenia':assert 'channel_b' in page.locator('#inspect').inner_text()
                if model=='reaction-diffusion':assert 'channel_u' in page.locator('#inspect').inner_text()
                if model=='boids':assert 'headings' in page.locator('#legend').inner_text()
                if os.getenv('AETHERLIFE_SCREENSHOT'):page.screenshot(path=str(Path(os.environ['AETHERLIFE_SCREENSHOT']).with_name('lab-g-'+preset+'.png')),full_page=True)
            page.select_option('#key','mating');assert page.locator('#values').input_value()=='sexual,asexual';page.locator('#seeds').fill('1,2');page.locator('#steps').fill('4');page.locator('#compare').click();page.locator('#progress').filter(has_text='complete').wait_for(timeout=30000);assert 'asexual' in page.locator('#results').inner_text()
            page.select_option('#preset','scarcity-evolution');page.locator('#reset').click();page.wait_for_function("state.model==='genetics'&&state.tick===0")
            page.locator('#play').click();page.wait_for_function("Number(document.querySelector('#tick').textContent)>2");page.locator('#pause').click();page.wait_for_function("document.querySelector('#mode').textContent==='Paused'")
            with page.expect_download() as download:page.get_by_text('Save checkpoint',exact=True).click()
            cp=tmp_path/'checkpoint.npz';download.value.save_as(cp);old_session=page.locator('body').get_attribute('data-session');page.locator('#load').set_input_files(cp);page.wait_for_function("old=>document.body.dataset.session!==old",arg=old_session);assert page.locator('#mode').inner_text()=='Paused'
            with page.expect_download() as download:page.get_by_text('PNG export',exact=True).click()
            assert download.value.suggested_filename=='world.png'
            page.locator('#values').fill('0.01,0.03');page.locator('#seeds').fill('1,2');page.locator('#steps').fill('4');page.locator('#compare').click();page.locator('#progress').filter(has_text='complete').wait_for(timeout=30000);page.wait_for_function("!document.querySelector('#results').textContent.includes('asexual')&&document.querySelector('#results').textContent.includes('0.030')");assert page.locator('#results tr').count()>2
            assert not errors,errors
            # Actual canvas redraw cadence; this measures renderer capacity, not snapshot arrival.
            samples=page.evaluate('''async()=>{let intervals=[],draws=[],previous=null;for(let i=0;i<60;i++){let stamp=await new Promise(requestAnimationFrame);if(previous!==null)intervals.push(stamp-previous);previous=stamp;let start=performance.now();draw();draws.push(performance.now()-start)}return {intervals,draws}}''')
            evidence=dict(browser=browser.version,platform=platform.platform(),viewport=page.viewport_size,model='genetics',draw_ms=samples['draws'],frame_intervals_ms=samples['intervals'],median_redraw_fps=1000/statistics.median(samples['intervals']))
            if os.getenv('AETHERLIFE_BROWSER_METRICS'):Path(os.environ['AETHERLIFE_BROWSER_METRICS']).write_text(json.dumps(evidence,indent=2))
            screenshot=os.getenv('AETHERLIFE_SCREENSHOT')
            if screenshot:page.screenshot(path=screenshot,full_page=True)
            browser.close()
    finally:p.terminate();p.wait(timeout=10)
