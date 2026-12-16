"""Regression tests: mixed portrait / landscape / square media, rotation, broken files, storage full.

Every case really renders a video, then decodes the output and checks, for each scene:
  - the output size matches the project ratio
  - the scene is not black
  - the media is the right way up (red marker above, blue marker on the left)
  - video scenes are moving (not a frozen frame)
and that generation never hangs (each case has a hard time limit).

Needs the files from make_mixed_media.py (dev/tests/media/mixed/).
Usage:  python mixed_ratio.py            (all cases)
        python mixed_ratio.py 916_169    (cases whose name contains the text)
Exit code 1 if any case fails.
"""
import asyncio, base64, functools, http.server, json, pathlib, sys, threading
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
MIX = ROOT / 'dev/tests/media/mixed'
OUT = ROOT / 'dev/tests/output'; OUT.mkdir(exist_ok=True)
SIZES = {'916': (1080, 1920), '169': (1920, 1080), '11': (1080, 1080)}
LIMIT = 120  # seconds a single generation may take before we call it a hang

# name, files, project ratio, fit mode
CASES = [
    ('916_916', ['v_916.mp4', 'v_916b.mp4'], '916', 'blur'),
    ('169_169', ['v_169.mp4', 'v_169b.mp4'], '169', 'blur'),
    ('916_169', ['v_916.mp4', 'v_169.mp4'], '916', 'blur'),
    ('169_916', ['v_169.mp4', 'v_916.mp4'], '169', 'blur'),
    ('sq_land', ['v_11.mp4', 'v_169.mp4'], '11', 'blur'),
    ('pphoto_lvideo', ['p_portrait.jpg', 'v_169.mp4', 'p_exif6.jpg', 'v_169b.mp4'], '916', 'blur'),
    ('rotation', ['v_rot90.mp4', 'p_exif6.jpg', 'v_169.mp4'], '916', 'fit'),
    ('mixed_res', ['v_hi_916.mp4', 'v_lo_169.webm', 'v_11.mp4', 'p_land.jpg'], '169', 'fit'),
    ('all_9x16_crop', ['v_916.mp4', 'v_169.mp4', 'v_11.mp4', 'p_land.jpg', 'v_rot90.mp4'], '916', 'crop'),
    ('all_16x9_fit', ['v_916.mp4', 'v_169.mp4', 'v_11.mp4', 'p_portrait.jpg', 'v_rot90.mp4'], '169', 'fit'),
    ('all_1x1_blur', ['v_916.mp4', 'v_169.mp4', 'p_portrait.jpg', 'p_land.jpg'], '11', 'blur'),
    ('all_9x16_fill', ['v_169.mp4', 'v_916.mp4', 'p_land.jpg', 'v_lo_169.webm'], '916', 'fill'),
    ('many_videos', ['v_916.mp4', 'v_169.mp4', 'v_11.mp4', 'v_hi_916.mp4', 'v_lo_169.webm', 'v_rot90.mp4', 'v_916b.mp4', 'v_169b.mp4'], '916', 'fit'),
]

def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    h.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://127.0.0.1:{srv.server_port}/index.html'

ANALYZE = r"""async()=>{
const p=__S().proj;const {tl,main}=timeline(p);const u=URL.createObjectURL(p.video);const v=document.createElement('video');v.muted=true;v.src=u;
await new Promise(r=>{v.onloadeddata=r;setTimeout(r,8000)});const W=v.videoWidth,H=v.videoHeight;const c=document.createElement('canvas');c.width=Math.round(W/6);c.height=Math.round(H/6);const x=c.getContext('2d',{willReadFrequently:true});
const grab=async t=>{v.currentTime=t;await new Promise(r=>{v.onseeked=r;setTimeout(r,3000)});x.drawImage(v,0,0,c.width,c.height);return x.getImageData(0,0,c.width,c.height).data};
const stats=d=>{let rs=0,rx=0,ry=0,bs=0,bx=0,by=0,lum=0;for(let i=0,n=0;i<d.length;i+=4,n++){const r=d[i],g=d[i+1],b=d[i+2];lum+=r+g+b;const X=n%c.width,Y=Math.floor(n/c.width);
 if(r>190&&g<70&&b<70){rs++;rx+=X;ry+=Y}if(b>190&&r<70&&g<70){bs++;bx+=X;by+=Y}}return {red:rs,blue:bs,rc:rs?[rx/rs,ry/rs]:null,bc:bs?[bx/bs,by/bs]:null,lum:lum/(d.length/4)/765}};
const out=[];for(const sg of tl){const mid=sg.t0+sg.dur*.55;const a=await grab(mid);const b=await grab(Math.min(sg.t0+sg.dur*.9,mid+.5));let diff=0;for(let i=0;i<a.length;i+=4)diff+=Math.abs(a[i]-b[i])+Math.abs(a[i+1]-b[i+1])+Math.abs(a[i+2]-b[i+2]);
 out.push({name:p.media[sg.m].name,type:p.media[sg.m].type,t:+mid.toFixed(2),...stats(a),motion:diff/(a.length/4)})}
URL.revokeObjectURL(u);return {W,H,dur:v.duration,scenes:out}}"""

async def run_case(pg, url, name, files, ar, fit, before=None):
    await pg.goto(url); await pg.evaluate("localStorage.setItem('phj-ui','zh')"); await pg.reload(); await pg.wait_for_timeout(500)
    await pg.evaluate('newDraft()')
    await pg.set_input_files('#fAll', [str(MIX / f) for f in files])
    for _ in range(60):
        await pg.wait_for_timeout(500)
        if await pg.evaluate(f"__S().draft.media.length>={len(files)}&&__S().draft.media.every(m=>m._t||m.bad)") : break
    media = await pg.evaluate("__S().draft.media.map(m=>({name:m.name,w:m.w,h:m.h,dur:m.dur,bad:m.bad||0,err:m.err||''}))")
    await pg.evaluate(f"""(()=>{{const d=__S().draft;d.mode='life';d.ind=d.ind||'scenery';const s=d.set;s.ar='{ar}';s.frame='{fit}';s.look='natural';s.sty='';s.sub=false;s.title=false;s.end=false;s.music=false;s.wm='none';s.blur=false;s.board=true;s.q='1080';s.dur='auto'}})()""")
    await pg.evaluate("wzGo('fin')"); await pg.wait_for_timeout(200)
    # keep the settings the test wants (step 4 may apply style defaults)
    await pg.evaluate(f"""(()=>{{const s=__S().draft.set;s.ar='{ar}';s.frame='{fit}';s.look='natural';s.sty='';s.sub=false;s.title=false;s.end=false;s.music=false;s.wm='none';s.board=true}})()""")
    if before: await pg.evaluate(before)
    await pg.click('#wzNext')
    for _ in range(60):
        await pg.wait_for_timeout(500)
        if await pg.evaluate("__S().view==='res'||!!document.querySelector('#mediaErrOv:not(.hide)')"): break
    if await pg.evaluate("!!document.querySelector('#mediaErrOv:not(.hide)')"):
        res_err = await pg.evaluate("document.querySelector('#meList').innerText")
        if before and 'expect_error' in before:
            await pg.click('[data-a="meFix"]')
            for _ in range(60):
                await pg.wait_for_timeout(500)
                if await pg.evaluate("__S().view==='res'"): break
        else:
            return {'case': name, 'state': 'error-dialog', 'secs': 0, 'media': media, 'busy_text': res_err}, [f'unexpected media error dialog: {res_err}']
    if not await pg.evaluate("__S().view==='res'"):
        st = await pg.evaluate("({busy:!document.querySelector('#busy').classList.contains('hide'),t:document.querySelector('#bT').textContent})")
        state = 'hang' if st['busy'] else 'stopped'
        return {'case': name, 'state': state, 'secs': 30, 'media': media, 'busy_text': st['t']}, [f'never reached the storyboard: {state} (busy text: {st["t"]})']
    # one 2-second scene per usable file, in the given order
    await pg.evaluate("""(()=>{const p=__S().proj;if(!p)return;p.plan.segs=p.media.map((m,i)=>({m:i,sec:2,role:i?'dev':'open',ss:0,narration:'',subtitle:'',subtitle2:'',keywords:[]}));p.plan.title='';p.plan.endLine='';delete p.video;openRes(p)})()""")
    await pg.wait_for_timeout(300)
    started = asyncio.get_event_loop().time()
    await pg.click('#applyB')
    state = 'hang'
    for _ in range(LIMIT * 2):
        await pg.wait_for_timeout(500)
        st = await pg.evaluate("({v:!!(__S().proj&&__S().proj.video),busy:!document.querySelector('#busy').classList.contains('hide'),t:document.querySelector('#bT').textContent,err:document.querySelector('#mediaErrOv')?!document.querySelector('#mediaErrOv').classList.contains('hide'):false})")
        if st['v'] and not st['busy']: state = 'done'; break
        if not st['busy']: state = 'stopped'; break
    secs = round(asyncio.get_event_loop().time() - started, 1)
    res = {'case': name, 'state': state, 'secs': secs, 'media': media, 'busy_text': st['t']}
    if state != 'done':
        return res, [f'generation {state} after {secs}s (busy text: {st["t"]})']
    an = await pg.evaluate(ANALYZE)
    res['out'] = an
    data = await pg.evaluate("new Promise(r=>{const fr=new FileReader();fr.onload=()=>r(fr.result.split(',')[1]);fr.readAsDataURL(__S().proj.video)})")
    (OUT / f'mix_{name}.mp4').write_bytes(base64.b64decode(data))
    fails = []
    if (an['W'], an['H']) not in [SIZES[ar], tuple(round(x * 2 / 3) for x in SIZES[ar])]:
        fails.append(f"output {an['W']}x{an['H']} is not the {ar} project size {SIZES[ar]}")
    for sc in an['scenes']:
        tag = f"{sc['name']} @{sc['t']}s"
        if sc['lum'] < 0.04: fails.append(f'{tag}: black frame')
        m = next((x for x in res['media'] if x['name'] == sc['name']), None)
        same = m and m['w'] and abs(__import__('math').log((m['w'] / m['h']) / (SIZES[ar][0] / SIZES[ar][1]))) < 0.04
        if same and sc['type'] == 'image' and fit in ('fit', 'blur'):
            # same shape as the project: fills the frame and the slow zoom trims the thin side marker
            if not (sc['red'] and sc['rc'][1] < an['H'] / 6 / 2): fails.append(f'{tag}: picture is not upright (red {sc["rc"]})')
        elif fit in ('fit', 'blur') and sc['red'] and sc['blue']:
            (rx, ry), (bx, by) = sc['rc'], sc['bc']
            if not (ry < by and bx < rx): fails.append(f'{tag}: picture is not upright (red {sc["rc"]}, blue {sc["bc"]})')
        elif fit in ('fit', 'blur'):
            fails.append(f'{tag}: orientation markers not visible (red {sc["red"]}, blue {sc["blue"]})')
        if sc['type'] == 'video' and sc['motion'] < 0.5: fails.append(f'{tag}: video looks frozen (motion {sc["motion"]:.2f})')
    return res, fails

async def broken_file_case(pg, url):
    """A malformed file must be named and explained, never hang."""
    await pg.goto(url); await pg.wait_for_timeout(400); await pg.evaluate('newDraft()')
    await pg.set_input_files('#fAll', [str(MIX / 'v_916.mp4'), str(MIX / 'broken.mp4')])
    for _ in range(40):
        await pg.wait_for_timeout(500)
        if await pg.evaluate("__S().draft.media.every(m=>m._t||m.bad)&&document.querySelector('#toast')&&!document.querySelector('#toast').classList.contains('hide')"): break
    toast = await pg.evaluate("document.querySelector('#toast').textContent")
    tiles = await pg.evaluate("document.querySelector('#mediaA').innerText")
    fails = []
    if 'broken.mp4' not in toast + tiles: fails.append(f'broken file not named (toast: {toast!r})')
    return {'case': 'broken_file', 'toast': toast, 'tiles': tiles[:200]}, fails

async def storage_full_case(pg, url, cdp):
    """Phone storage full: saving the project must not spin forever."""
    await cdp.send('Storage.overrideQuotaForOrigin', {'origin': url.rsplit('/', 1)[0], 'quotaSize': 200_000})
    res, fails = await run_case(pg, url, 'storage_full', ['v_916.mp4', 'v_169.mp4'], '916', 'blur')
    await cdp.send('Storage.overrideQuotaForOrigin', {'origin': url.rsplit('/', 1)[0]})
    # either it renders (and warns it could not save) or it stops with a message; it must not hang
    fails = [f for f in fails if 'not saved' not in f]
    if res['state'] == 'hang': fails = [f'hangs when storage is full ({res["busy_text"]})']
    return res, fails


async def gone_case(pg, url):
    """A file that becomes unreadable after it was added: named in a dialog, 'remove and continue' still makes a video."""
    js = "(()=>{/*expect_error*/const d=__S().draft;const m=d.media.find(x=>x.name==='v_169.mp4');m.blob=new Blob([]);window.__goneName=m.name})()"
    res, fails = await run_case(pg, url, 'gone_at_generate', ['v_916.mp4', 'v_169.mp4', 'p_portrait.jpg'], '916', 'blur', before=js)
    names = [x['name'] for x in (await pg.evaluate("__S().proj?__S().proj.media.map(m=>({name:m.name})):[]"))]
    if 'v_169.mp4' in names: fails.append('broken file was not removed')
    return res, fails

async def rotfix_case(pg, url):
    """Browser that ignores rotation metadata: the app rotates the frames itself (forced on a landscape clip)."""
    js = "(()=>{const m=__S().draft.media.find(x=>x.name==='v_169.mp4');m.rotFix=90;[m.w,m.h]=[m.h,m.w]})()"
    res, fails = await run_case(pg, url, 'rotfix_path', ['v_169.mp4', 'v_916.mp4'], '916', 'fit', before=js)
    # turned 90 deg clockwise: the left (blue) marker is now along the top, the top (red) marker down the right side
    sc = next((x for x in res.get('out', {}).get('scenes', []) if x['name'] == 'v_169.mp4'), None)
    fails = [f for f in fails if 'v_169.mp4' not in f]
    if not sc or not sc['rc'] or not sc['bc'] or not (sc['bc'][1] < sc['rc'][1] and sc['rc'][0] > sc['bc'][0]): fails.append(f'rotation fallback not applied: {sc and (sc["rc"], sc["bc"])}')
    if sc and sc['lum'] < 0.04: fails.append('rotation fallback drew a black frame')
    return res, fails

async def ratio_ui_case(pg, url):
    """Project ratio is shown and changing it after adding media warns once."""
    await pg.goto(url); await pg.evaluate("localStorage.setItem('phj-ui','zh')"); await pg.reload(); await pg.wait_for_timeout(400); await pg.evaluate('newDraft()')
    await pg.set_input_files('#fAll', [str(MIX / 'v_916.mp4'), str(MIX / 'v_169.mp4')])
    for _ in range(40):
        await pg.wait_for_timeout(500)
        if await pg.evaluate("__S().draft.media.every(m=>m._t||m.bad)"): break
    tag1 = await pg.evaluate("document.querySelector('#arTag').textContent")
    await pg.evaluate("wzGo('fin')"); await pg.click('#arA [data-v="169"]'); await pg.wait_for_timeout(200)
    toast = await pg.evaluate("document.querySelector('#toast').textContent"); tag2 = await pg.evaluate("document.querySelector('#arTag').textContent")
    fails = []
    if '9:16' not in tag1: fails.append(f'badge before change: {tag1!r}')
    if '16:9' not in tag2: fails.append(f'badge after change: {tag2!r}')
    if '重新排' not in toast: fails.append(f'no warning when ratio changed: {toast!r}')
    return {'case': 'ratio_ui', 'toast': toast, 'state': f'{tag1} -> {tag2}'}, fails

async def main():
    sel = sys.argv[1] if len(sys.argv) > 1 else ''
    srv, url = serve()
    total_fail = 0
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
        for name, files, ar, fit in CASES:
            if sel and sel not in name: continue
            ctx = await b.new_context(viewport={'width': 400, 'height': 860}); pg = await ctx.new_page()
            errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
            res, fails = await run_case(pg, url, name, files, ar, fit)
            if errs: fails.append('page errors: ' + '; '.join(errs[:3]))
            total_fail += bool(fails)
            print(('PASS' if not fails else 'FAIL'), name, f"{res['state']} {res['secs']}s", ('' if not fails else '\n   - ' + '\n   - '.join(fails)))
            await ctx.close()
        for extra in ('broken_file', 'storage_full', 'gone_at_generate', 'rotfix_path', 'ratio_ui'):
            if sel and sel not in extra: continue
            ctx = await b.new_context(viewport={'width': 400, 'height': 860}); pg = await ctx.new_page()
            if extra == 'broken_file': res, fails = await broken_file_case(pg, url)
            elif extra == 'gone_at_generate': res, fails = await gone_case(pg, url)
            elif extra == 'rotfix_path': res, fails = await rotfix_case(pg, url)
            elif extra == 'ratio_ui': res, fails = await ratio_ui_case(pg, url)
            else: res, fails = await storage_full_case(pg, url, await ctx.new_cdp_session(pg))
            total_fail += bool(fails)
            print(('PASS' if not fails else 'FAIL'), extra, {k: v for k, v in res.items() if k in ('state', 'secs', 'toast', 'busy_text')}, ('' if not fails else '\n   - ' + '\n   - '.join(fails)))
            await ctx.close()
        await b.close()
    srv.shutdown()
    print('FAILED CASES:', total_fail)
    sys.exit(1 if total_fail else 0)

asyncio.run(main())
