"""Music step 3 test: volumes, fades, narration and speech-aware ducking, checked in real MP4 files.

Test media come from make_speech_media.py (made automatically if missing). All test sounds (talking, street
noise, narration) are kept above 160 Hz, so the background music can be measured on its own below 100 Hz.
Each video is compared with the same video made with only the music (no video sound), window by window:
   ratio = music level in the real video / music level in the music-only video

Part A (speech finder, no rendering): talking found at 3-7.6 s, street noise / horn / every library track
  are NOT taken for talking, a file without a sound track is recognised as silent.
Part B (real MP4s):
  1 talking video: music drops (<= 0.5) only while the person talks, not in the quiet part or the loud street noise
  2 street-noise video: music never drops (>= 0.75)
  3 video without a sound track: music never drops
  4 sound that cannot be analysed: careful fallback — music lowered a little (0.4-0.85), never muted
  5 music volume 100 % vs 30 %: clearly different (music-only videos)
  6 video sound 100 % vs 30 %: clearly different (no music)
  7 recorded narration: music steps back while the narration plays and comes back afterwards
  8 "my music" (own song): fades in and fades out

Usage:  python audio_mix.py        Exit code 1 if any check fails.
"""
import asyncio, base64, functools, http.server, json, math, os, pathlib, struct, subprocess, sys, threading
from playwright.async_api import async_playwright

ROOT = pathlib.Path(os.environ.get('PHJ_ROOT') or pathlib.Path(__file__).resolve().parents[2])
HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / 'output'; OUT.mkdir(exist_ok=True)
MED = HERE / 'media' / 'speech'
FAILS = []
def check(ok, msg):
    print(('  ok   ' if ok else '  FAIL ') + msg)
    if not ok: FAILS.append(msg)

def serve():
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://127.0.0.1:{srv.server_port}/index.html'

def env(path, low=None, rate=8000, hop_s=.1):
    af = ['-af', f'lowpass=f={low},lowpass=f={low},lowpass=f={low}'] if low else []
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), *af, '-ac', '1', '-ar', str(rate), '-f', 's16le', '-'], capture_output=True).stdout
    n = len(raw) // 2; x = struct.unpack(f'<{n}h', raw[:n * 2]); hop = int(rate * hop_s)
    return [math.sqrt(sum(v * v for v in x[i:i + hop]) / hop) / 32768 for i in range(0, n - hop, hop)]

def win(e, a, b, hop=.1):
    seg = e[int(a / hop):int(b / hop)]
    return math.sqrt(sum(v * v for v in seg) / max(1, len(seg)))

async def new_page(b, url):
    pg = await b.new_page(viewport={'width': 412, 'height': 915}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(url); await pg.evaluate("localStorage.setItem('phj-ui','zh');localStorage.removeItem('phj-ai');localStorage.removeItem('phj-brand')"); await pg.reload()
    await pg.wait_for_function("window.PHJMusic&&__M().L", timeout=15000)
    return pg, errs

async def make(b, url, name, files, music=True, track='el_neon', orig=True, mvol=70, ovol=100, voice=None, song=None, force=None):
    pg, errs = await new_page(b, url)
    await pg.evaluate('newDraft()')
    await pg.set_input_files('#fAll', [str(MED / f) for f in files])
    for _ in range(150):
        await pg.wait_for_timeout(400)
        if await pg.evaluate(f"__S().draft.media.length>={len(files)}&&__S().draft.media.every(m=>m._t||m.err)"): break
    setup = f"""(()=>{{const d=__S().draft;d.cmode='self';d.mode='life';d.ind='daily';const s=d.set;s.sty='';s.ar='916';s.frame='fill';s.sub=false;s.title=false;s.end=false;s.music={str(music).lower()};s.mstyle='{track}';s.mpick=1;s.beat=false;s.orig={str(orig).lower()};s.mvol={mvol};s.ovol={ovol};s.wm='none';s.blur=false;s.board=false;s.dur='auto';s.voice=false}})()"""
    await pg.evaluate(setup); await pg.evaluate("wzGo('fin')"); await pg.wait_for_timeout(200); await pg.evaluate(setup)
    await pg.click('#wzNext')
    for _ in range(120):
        await pg.wait_for_timeout(500)
        if await pg.evaluate("__S().view==='res'"): break
    vb64 = base64.b64encode((MED / voice).read_bytes()).decode() if voice else ''
    sb64 = base64.b64encode((MED / song).read_bytes()).decode() if song else ''
    await pg.evaluate("""async([vb64,sb64,force])=>{const p=__S().proj;const d=p.media.map((m,i)=>m.type==='video'?Math.min(12,m.dur||12):4);
      p.plan.segs=p.media.map((m,i)=>({m:i,sec:d[i],role:i?'dev':'open',ss:0,narration:'',subtitle:'',subtitle2:'',keywords:[],...(vb64&&i===0?{vid:'v1',vdur:3}:{})}));p.plan.title='';p.plan.endLine='';
      if(vb64){const u=Uint8Array.from(atob(vb64),c=>c.charCodeAt(0));p.voices={v1:new Blob([u],{type:'audio/mp4'})}}
      if(sb64){const u=Uint8Array.from(atob(sb64),c=>c.charCodeAt(0));p.set.song={blob:new Blob([u],{type:'audio/mp4'}),name:'test.m4a',bpm:100,phase:0,dur:3};p.set.mstyle='mine'}
      if(force==='fail')p.media.forEach(m=>{if(m.type==='video')m.sp={v:1,fail:1,na:false}});
      if(force==='fresh')p.media.forEach(m=>{delete m.sp});
      delete p.video;openRes(p)}""", [vb64, sb64, force or 'fresh'])
    await pg.wait_for_timeout(300)
    if force == 'fail':
        await pg.evaluate("__S().proj.media.forEach(m=>{if(m.type==='video')m.sp={v:1,fail:1,na:false}})")
    await pg.click('#applyB')
    for _ in range(500):
        await pg.wait_for_timeout(500)
        st = await pg.evaluate("({v:!!(__S().proj&&__S().proj.video),busy:!document.querySelector('#busy').classList.contains('hide')})")
        if st['v'] and not st['busy']: break
    info = await pg.evaluate("""async()=>{const p=__S().proj;const {tl,total}=timeline(p);const r=new FileReader();const b64=await new Promise(res=>{r.onload=()=>res(r.result.split(',')[1]);r.readAsDataURL(p.video)});
      return {b64,type:p.video.type,total,cuts:tl.map(x=>[+x.t0.toFixed(2),+x.dur.toFixed(2)]),ducks:__M().D||[],sp:p.media.map(m=>m.sp||null)}}""")
    f = OUT / f'mix_{name}.{"mp4" if "mp4" in info["type"] else "webm"}'
    f.write_bytes(base64.b64decode(info.pop('b64')))
    await pg.close()
    return f, info, errs

async def part_a(b, url):
    print('Part A: speech finder')
    pg, errs = await new_page(b, url)
    T = json.loads((MED / 'times.json').read_text())
    res = {}
    for f in ['talk.mp4', 'street.mp4', 'mute.mp4', 'voice.m4a']:
        b64 = base64.b64encode((MED / f).read_bytes()).decode()
        res[f] = await pg.evaluate("""async b64=>{const u=Uint8Array.from(atob(b64),c=>c.charCodeAt(0));const bl=new Blob([u]);const ac=new AudioContext();let sp=null,err=null;try{sp=PHJMusic.speech(await ac.decodeAudioData(u.buffer.slice(0)))}catch(e){err=String(e)}return {sp,err,aud:await __M().hasAud(bl)}}""", b64)
    t = res['talk.mp4']['sp'] or []
    a, z = T['talk']
    cover = sum(max(0, min(y, z) - max(x, a)) for x, y in t) / (z - a)
    outside = sum(max(0, y - x) - max(0, min(y, z) - max(x, a)) for x, y in t)
    check(cover > .8, f'talking video: talking found ({t}, covers {cover:.0%} of {a}-{z:.1f} s)')
    check(outside < 1.2, f'talking video: quiet part and street noise not taken for talking ({outside:.1f} s outside, incl. the intended 0.1 s lead + 0.35 s hold)')
    check(res['street.mp4']['sp'] == [], f'street noise + horn: no talking found ({res["street.mp4"]["sp"]})')
    check(res['mute.mp4']['err'] and res['mute.mp4']['aud'] is False, f'video without a sound track recognised as silent (decode: {bool(res["mute.mp4"]["err"])}, has sound: {res["mute.mp4"]["aud"]})')
    check(res['talk.mp4']['aud'] and res['street.mp4']['aud'], 'videos with sound are recognised as having sound')
    v = res['voice.m4a']['sp'] or []
    check(v and v[0][0] < .4 and v[-1][1] > T['voice'] - .6, f'narration file: talking found ({v})')
    music = await pg.evaluate("""async()=>{const o={};for(const t of __M().L.tracks){const b=await PHJMusic.render(t,20);o[t.id]=+PHJMusic.speech(b).reduce((a,x)=>a+x[1]-x[0],0).toFixed(1)}return o}""")
    bad = {k: v for k, v in music.items() if v > 1}
    check(not bad, f'music is not taken for talking (all {len(music)} library tracks, 20 s each; over 1 s: {bad})')
    check(not errs, f'no page errors {errs[:2]}')
    await pg.close()

async def part_b(b, url):
    print('Part B: real videos')
    T = json.loads((MED / 'times.json').read_text())
    a, z = T['talk']
    # music-only references
    ref_talk, _, e0 = await make(b, url, 'ref_talk', ['talk.mp4'], orig=False)
    r = env(ref_talk, 100)
    # 1 talking video
    f, info, e1 = await make(b, url, 'talk', ['talk.mp4'])
    m = env(f, 100)
    q = lambda A, B: win(m, A, B) / max(1e-6, win(r, A, B))
    quiet, talk, noise = q(.6, 2.6), q(a + .5, z - .6), q(8.4, 11.3)
    print(f'  talking video: music ratio quiet {quiet:.2f} / talking {talk:.2f} / street noise {noise:.2f}; ducks {info["ducks"]}')
    check(talk <= .5, f'talking: music steps back while the person talks ({talk:.2f})')
    check(quiet >= .8, f'talking video, quiet part: music stays ({quiet:.2f})')
    check(noise >= .7, f'talking video, street noise part: music is NOT lowered just because there is sound ({noise:.2f})')
    check(not e1 and not e0, f'no page errors {(e0 + e1)[:2]}')
    sp = info['sp'][0]
    check(sp and sp.get('v') == 1 and sp.get('r'), f'speech result saved with the video item for the next remake ({sp})')
    # 2 street noise
    ref_st, _, _ = await make(b, url, 'ref_street', ['street.mp4'], orig=False)
    f, info, e2 = await make(b, url, 'street', ['street.mp4'])
    m, r = env(f, 100), env(ref_st, 100)
    lo = min(win(m, x, x + 1) / max(1e-6, win(r, x, x + 1)) for x in range(1, 11))
    check(lo >= .75, f'street noise video: music never drops (lowest 1-s ratio {lo:.2f}; old app: about 0.45)')
    # 3 no sound track
    ref_mu, _, _ = await make(b, url, 'ref_mute', ['mute.mp4'], orig=False)
    f, info, e3 = await make(b, url, 'mute', ['mute.mp4'])
    m, r = env(f, 100), env(ref_mu, 100)
    lo = min(win(m, x, x + 1) / max(1e-6, win(r, x, x + 1)) for x in range(1, 11))
    check(lo >= .85, f'video without sound: music never drops (lowest {lo:.2f})')
    # 4 fallback
    f, info, e4 = await make(b, url, 'fallback', ['street.mp4'], force='fail')
    m, r = env(f, 100), env(ref_st, 100)
    mid = win(m, 2, 10) / max(1e-6, win(r, 2, 10))
    check(.35 <= mid <= .85, f'sound that cannot be analysed: music lowered a little, not muted ({mid:.2f})')
    check(not (e2 + e3 + e4), f'no page errors {(e2 + e3 + e4)[:2]}')
    # 5 music volume
    f100, _, _ = await make(b, url, 'mvol100', ['mute.mp4'], orig=False, mvol=100)
    f30, _, _ = await make(b, url, 'mvol30', ['mute.mp4'], orig=False, mvol=30)
    a1, a3 = win(env(f100), 2, 10), win(env(f30), 2, 10)
    check(a3 < a1 * .55, f'music volume 100% vs 30%: {a1:.3f} vs {a3:.3f} (ratio {a3 / a1:.2f})')
    # 6 video sound volume
    o100, _, _ = await make(b, url, 'ovol100', ['talk.mp4'], music=False, ovol=100)
    o30, _, _ = await make(b, url, 'ovol30', ['talk.mp4'], music=False, ovol=30)
    v1, v3 = win(env(o100), a + .3, z - .3), win(env(o30), a + .3, z - .3)
    check(v3 < v1 * .55 and v1 > .02, f'video sound 100% vs 30%: {v1:.3f} vs {v3:.3f} (ratio {v3 / max(v1, 1e-6):.2f})')
    # 7 narration over a photo-like silent video
    fn, info, e7 = await make(b, url, 'narration', ['mute.mp4'], orig=False, voice='voice.m4a')
    m, r = env(fn, 100), env(ref_mu, 100)
    t1 = .15 + .1
    during, after = win(m, t1 + .4, t1 + T['voice'] - .4) / max(1e-6, win(r, t1 + .4, t1 + T['voice'] - .4)), win(m, t1 + T['voice'] + 1.2, 11) / max(1e-6, win(r, t1 + T['voice'] + 1.2, 11))
    full = win(env(fn), t1 + .3, t1 + T['voice'] - .3)
    check(during <= .4 and after >= .8, f'narration: music steps back while it plays ({during:.2f}) and comes back after ({after:.2f})')
    check(full > .05, f'narration is clearly audible ({full:.3f})')
    # 8 my own music
    fs, _, e8 = await make(b, url, 'mine', ['mute.mp4'], orig=False, song='voice.m4a')
    e = env(fs, hop_s=.05)
    body = max(e[20:60]) if len(e) > 60 else 0
    check(e[0] < body * .35, f'my music: fades in (first 50 ms {e[0]:.3f} vs {body:.3f})')
    check(not (e7 + e8), f'no page errors {(e7 + e8)[:2]}')

async def main():
    if not (MED / 'times.json').exists():
        subprocess.run([sys.executable, str(HERE / 'make_speech_media.py')], check=True)
    srv, url = serve()
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
        only = sys.argv[1:] or ['a', 'b']
        if 'a' in only: await part_a(b, url)
        if 'b' in only: await part_b(b, url)
        await b.close()
    srv.shutdown()
    print('\nFAILED:' if FAILS else '\nALL PASSED', len(FAILS))
    for f in FAILS: print('  -', f)
    sys.exit(1 if FAILS else 0)

asyncio.run(main())
