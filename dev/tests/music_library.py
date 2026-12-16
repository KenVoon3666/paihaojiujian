"""Music library test (steps 1-2 of the music expansion).

Part A — library + composer (every track, in the browser's own audio engine):
  - 12 categories, 40-60 tracks, every track has name / category / mood / tempo / bpm / licence in 3 languages
  - every track renders at 30 s: no silence at the start, no clipping, no broken samples, similar loudness
  - every track has intro, main melody, development, variation and an ending (song form check)
  - long playback (180 s): repeated sections are varied, never an exact copy of an earlier section
  - tracks in the same category are clearly different (tempo / key / scale / instruments / melody / rhythm)
Part B — picker on a phone screen (taps only): music row card, 「换一首」 opens the library, 2-3 recommendations
  with a reason, 12 category cards, mood / tempo filters, ▶ turns into ⏸ while playing and back, picking a track
  shows ✓ and is saved; English screen has no left-over Chinese.
Part C — real MP4 sound: makes real videos with two different tracks and checks the MP4 audio (via ffmpeg):
  music is there, it starts with a fade-in and ends with a fade-out, it is in sync with the composed track
  (envelope cross-correlation), and the two categories really sound different (spectral centroid).

Usage:  python music_library.py        Exit code 1 if any check fails.
"""
import asyncio, base64, functools, http.server, json, math, os, pathlib, struct, subprocess, sys, threading
from playwright.async_api import async_playwright

ROOT = pathlib.Path(os.environ.get('PHJ_ROOT') or pathlib.Path(__file__).resolve().parents[2])
OUT = pathlib.Path(__file__).resolve().parent / 'output'; OUT.mkdir(exist_ok=True)
FAILS = []
def check(ok, msg):
    print(('  ok   ' if ok else '  FAIL ') + msg)
    if not ok: FAILS.append(msg)

def serve():
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    h = functools.partial(Q, directory=str(ROOT))
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://127.0.0.1:{srv.server_port}/index.html'

STATS = r"""async([id,L])=>{const t=__M().L.byId[id];const b=await PHJMusic.render(t,L);const sr=b.sampleRate,d0=b.getChannelData(0),d1=b.getChannelData(1);
let pk=0,bad=0;for(let i=0;i<d0.length;i++){const a=Math.abs(d0[i]),c=Math.abs(d1[i]);if(!(a<2)||!(c<2))bad++;pk=Math.max(pk,a,c)}
const seg=[];for(let k=0;k+1<=L;k+=1){let q=0;for(let i=k*sr;i<(k+1)*sr;i+=2)q+=d0[i]*d0[i];seg.push(Math.sqrt(q/(sr/2)))}
// spectral centroid (rough, zero-crossing based) and onset rate
let zc=0;for(let i=1;i<d0.length;i++)if((d0[i-1]<0)!==(d0[i]<0))zc++;
const C=b.compose;const lead=C.ev.filter(e=>e.role==='lead');
return {pk,bad,seg,zcr:zc/L,secs:C.secs.map(x=>x.s),bpm:t.bpm,key:t.key,sc:t.sc,ts:t.ts||4,inst:[t.lead,t.comp,t.bass,t.drum||'',t.pad||''].join('|'),
 mel:lead.slice(0,16).map(e=>e.m),rh:lead.slice(0,16).map(e=>Math.round(e.d/C.spb*4)),nEv:C.ev.length}}"""

def lev(a, b):
    n, m = len(a), len(b); d = list(range(m + 1))
    for i in range(1, n + 1):
        p, d[0] = d[0], i
        for j in range(1, m + 1):
            p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (a[i - 1] != b[j - 1]))
    return d[m] / max(n, m, 1)

async def part_a(b, url):
    print('Part A: library and composer')
    pg = await b.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(url); await pg.evaluate("localStorage.setItem('phj-ui','zh')"); await pg.reload()
    await pg.wait_for_function("window.PHJMusic&&__M().L", timeout=15000)
    lib = await pg.evaluate("__M().L")
    cats = {c['id'] for c in lib['cats']}; tr = lib['tracks']
    check(len(cats) == 12, f'12 categories ({len(cats)})')
    check(40 <= len(tr) <= 60, f'40-60 tracks ({len(tr)})')
    per = {c: sum(t['cat'] == c for t in tr) for c in cats}
    check(min(per.values()) >= 3, f'every category has at least 3 tracks {per}')
    meta_ok = all(len(t['n']) == 3 and all(t['n']) and t['mood'] and t['tempo'] in lib['tempi'] and t['bpm'] > 0 and t['lic'] in lib['licences'] and t['src'] == 'gen' for t in tr)
    check(meta_ok, 'every track has 3-language name, mood, tempo, bpm, source and licence record')
    lic = lib['licences']['gen-own']
    check(lic['type'] == 'original-generated' and all(lic[k] for k in ['sync', 'export', 'social', 'commercial']) and lic['verified'], f'licence record complete: {lic["type"]}')
    check(len({tuple(t['n']) for t in tr}) == len(tr), 'all track names are different')
    S = {}
    for t in tr:
        S[t['id']] = st = await pg.evaluate(STATS, [t['id'], 30])
        first = sum(st['seg'][1:4]) / 3; mid = sum(st['seg'][8:20]) / 12
        ok = st['bad'] == 0 and st['pk'] <= 1.0 and first > .04 and .08 < mid < .2
        form = st['secs']
        fok = form[0] == 'I' and 'A' in form and 'B' in form and form[-1] == 'O'
        if not (ok and fok): check(False, f"{t['id']}: pk {st['pk']:.2f} bad {st['bad']} start {first:.3f} body {mid:.3f} form {form}")
    loud = [sum(S[t['id']]['seg'][8:20]) / 12 for t in tr]
    check(all(S[t['id']]['bad'] == 0 and S[t['id']]['pk'] <= 1 for t in tr), 'no broken samples or clipping in any track')
    check(max(loud) / min(loud) < 1.6, f'similar loudness across tracks (body RMS {min(loud):.3f}-{max(loud):.3f})')
    check(all(sum(S[t['id']]['seg'][1:4]) / 3 > .04 for t in tr), 'no track starts with a long silence')
    # song form at different lengths
    forms = await pg.evaluate("""()=>{const o={};for(const t of __M().L.tracks){o[t.id]=[15,30,60,120].map(L=>PHJMusic.compose(t,L).secs.map(x=>x.s).join(''))}return o}""")
    f60 = [v[2] for v in forms.values()]
    check(all('A' in f and 'B' in f and f.startswith('I') and f.endswith('O') for f in f60), 'at 60 s every track has intro, main melody, development and ending')
    check(sum('C' in f for f in f60) >= len(f60) * .6, f"at 60 s most tracks also reach the variation / bridge section ({sum('C' in f for f in f60)}/{len(f60)})")
    check(all('A' in v[1] and 'B' in v[1] for v in forms.values()), 'even at 30 s: main melody and development are both heard')
    # long playback: repeated sections vary
    var = await pg.evaluate("""()=>{const bad=[];for(const t of __M().L.tracks){const C=PHJMusic.compose(t,180);const sec=[];let b=0;for(const s of C.secs){const t0=b*C.bar,t1=(b+s.bars)*C.bar;const n=C.ev.filter(e=>e.t>=t0-.02&&e.t<t1-.02&&(e.role==='lead'||e.role==='comp'||e.role==='drum'));
      sec.push({s:s.s,sig:n.map(e=>[e.i,(e.s||e.m),Math.round((e.t-t0)*20)].join(',')).join(';')});b+=s.bars}
      for(let i=0;i<sec.length;i++)for(let j=0;j<i;j++)if(sec[i].s===sec[j].s&&'ABC'.includes(sec[i].s)&&sec[i].sig===sec[j].sig)bad.push(t.id+':'+i+'='+j)}return bad}""")
    check(not var, f'180 s playback: no section is an exact repeat of an earlier one ({len(var)}: {var[:5]})')
    # same category, clearly different
    same = []
    for c in cats:
        ids = [t['id'] for t in tr if t['cat'] == c]
        for i in range(len(ids)):
            for j in range(i):
                a, bb = S[ids[i]], S[ids[j]]
                diffs = sum([abs(a['bpm'] - bb['bpm']) >= 8, a['key'] != bb['key'], a['sc'] != bb['sc'], a['ts'] != bb['ts'], a['inst'] != bb['inst'],
                             lev(a['mel'], bb['mel']) > .6, lev(a['rh'], bb['rh']) > .4])
                if diffs < 4: same.append(f'{ids[i]}~{ids[j]}({diffs})')
    check(not same, f'tracks in the same category differ in at least 4 of: tempo, key, scale, metre, instruments, melody, rhythm {same[:6]}')
    check(not errs, f'no page errors {errs[:2]}')
    await pg.close()

async def part_b(b, url):
    print('Part B: picker on a phone screen')
    pg = await b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(url); await pg.evaluate("localStorage.setItem('phj-ui','zh');localStorage.removeItem('phj-ai')"); await pg.reload()
    await pg.wait_for_function("window.PHJMusic&&__M().L", timeout=15000)
    await pg.evaluate("newDraft()")
    await pg.evaluate("(()=>{const d=__S().draft;d.mode='life';d.ind='scenery';d.desc='这次去日本看樱花';applySty(d.set,'travel');wzGo('fin');renderSets()})()"); await pg.wait_for_timeout(400)
    row = await pg.evaluate("(()=>{const m=document.querySelector('#muA .msel');return m?{t:m.innerText,play:!!m.querySelector('.mplay'),r:m.querySelector('.mplay').getBoundingClientRect().width}:null})()")
    check(row and row['play'] and row['r'] >= 44 and '·' in row['t'], f'music row shows the chosen track with a big ▶ button: {row and row["t"][:80]!r}')
    check(row and '樱花' in row['t'] or (row and '日本' in row['t']), f'auto choice explains why (mentions 日本 / 樱花): {row and row["t"]!r}')
    await pg.click('#muA [data-a="musOpen"]'); await pg.wait_for_timeout(300)
    st = await pg.evaluate("""(()=>{const b=document.querySelector('#musBox');const r=[...b.querySelectorAll('.mcard')];return {open:!document.querySelector('#musOv').classList.contains('hide'),cats:b.querySelectorAll('.mcat').length,rec:r.filter(x=>x.querySelector('.mwhy')).length,
      whys:r.map(x=>(x.querySelector('.mwhy')||{}).textContent).filter(Boolean),wide:document.documentElement.scrollWidth<=390,box:b.getBoundingClientRect().width}})()""")
    check(st['open'] and st['cats'] == 12, f'library opens with 12 categories ({st["cats"]})')
    check(2 <= st['rec'] <= 3, f'2-3 recommendations with a reason: {st["whys"]}')
    check(st['wide'], 'no sideways scrolling on a 390 px phone')
    await pg.click('[data-mcat="piano"]'); await pg.wait_for_timeout(200)
    lst = await pg.evaluate("[...document.querySelectorAll('#musBox .mcard[data-mpick^=\"pn_\"]')].map(c=>c.innerText.replace(/\\n/g,' | '))")
    check(len(lst) >= 3 and all('·' in x and ':' in x and 'BPM' in x for x in lst), f'piano list shows name, category, mood, tempo and length: {lst[:2]}')
    moods = await pg.evaluate("document.querySelectorAll('#musBox [data-mmood]').length")
    await pg.click('#musBox [data-mtempo="slow"]'); await pg.wait_for_timeout(150)
    slow = await pg.evaluate("[...document.querySelectorAll('#musBox .mcard[data-mpick^=\"pn_\"]')].map(c=>c.dataset.mpick)")
    check(moods >= 3 and slow and all(t['tempo'] == 'slow' for t in await pg.evaluate("__M().L.tracks.filter(t=>t.cat==='piano'&&t.tempo==='slow')")) and len(slow) < len(lst), f'mood and tempo filters work (slow: {slow})')
    await pg.click('#musBox [data-mtempo=""]'); await pg.wait_for_timeout(150)
    await pg.click('#musBox .mplay[data-mp="pn_letter"]')
    ld = await pg.evaluate("document.querySelector('#musBox .mplay[data-mp=\"pn_letter\"]').classList.contains('ld')")
    await pg.wait_for_function("document.querySelector('#musBox .mplay[data-mp=\"pn_letter\"]').textContent==='⏸'", timeout=60000)
    playing = await pg.evaluate("!!__M().P.src&&__M().P.id==='pn_letter'")
    check(ld and playing, 'tap ▶: shows loading, then ⏸ while the music plays')
    await pg.click('#musBox .mplay[data-mp="pn_bloom"]'); await pg.wait_for_function("__M().P.id==='pn_bloom'&&!__M().P.ld", timeout=60000)
    one = await pg.evaluate("[...document.querySelectorAll('#musBox .mplay')].filter(b=>b.textContent==='⏸').map(b=>b.dataset.mp)")
    check(one == ['pn_bloom'], f'only one track plays at a time ({one})')
    await pg.click('#musBox .mplay[data-mp="pn_bloom"]'); await pg.wait_for_timeout(100)
    check(await pg.evaluate("!__M().P.src&&document.querySelector('#musBox .mplay[data-mp=\"pn_bloom\"]').textContent==='▶'"), 'tap ⏸: stops and shows ▶ again')
    await pg.click('#musBox .mcard[data-mpick="pn_rain"] .mt'); await pg.wait_for_timeout(200)
    sel = await pg.evaluate("({ms:__S().draft.set.mstyle,ck:document.querySelector('#musBox .mcard[data-mpick=\"pn_rain\"]').classList.contains('on'),mark:document.querySelector('#musBox .mcard[data-mpick=\"pn_rain\"] .mck').textContent,others:new Set([...document.querySelectorAll('#musBox .mcard.on')].map(c=>c.dataset.mpick)).size})")
    check(sel['ms'] == 'pn_rain' and sel['ck'] and sel['mark'] == '✓' and sel['others'] == 1, f'tap a track: ✓ shown and it is selected ({sel})')
    await pg.click('#musBox [data-a="musX"]'); await pg.wait_for_timeout(200)
    row2 = await pg.evaluate("document.querySelector('#muA .msel').innerText")
    check('窗边的雨' in row2 and '你选的' in row2, f'music row now shows the chosen track: {row2[:60]!r}')
    await pg.evaluate("applySty(__S().draft.set,'event')")
    check(await pg.evaluate("__S().draft.set.mstyle") == 'pn_rain', 'changing the video style does not replace a track the user picked')
    await pg.screenshot(path=str(OUT / 'music_row.png'))
    await pg.click('#muA [data-a="musOpen"]'); await pg.wait_for_timeout(200); await pg.click('[data-mcat="cine"]'); await pg.wait_for_timeout(200)
    await pg.screenshot(path=str(OUT / 'music_picker.png'), full_page=False)
    # English
    await pg.evaluate("localStorage.setItem('phj-ui','en')"); await pg.reload(); await pg.wait_for_function("window.PHJMusic&&__M().L", timeout=15000)
    await pg.evaluate("newDraft()"); await pg.evaluate("(()=>{const d=__S().draft;d.mode='life';d.ind='foodie';applySty(d.set,'happy');wzGo('fin');renderSets()})()"); await pg.wait_for_timeout(300)
    await pg.click('#muA [data-a="musOpen"]'); await pg.wait_for_timeout(300); await pg.click('[data-mcat="trad"]'); await pg.wait_for_timeout(400)
    zh = await pg.evaluate("(()=>{const t=document.querySelector('#musBox').innerText+'\\n'+document.querySelector('#muA').innerText;return t.split('\\n').filter(l=>/[\\u4e00-\\u9fff]/.test(l))})()")
    check(not zh, f'English screen: no Chinese left in the music picker {zh[:5]}')
    await pg.screenshot(path=str(OUT / 'music_picker_en.png'))
    check(not errs, f'no page errors {errs[:2]}')
    await pg.close()

PH = r"""async()=>{const out=[];for(let i=0;i<3;i++){const c=document.createElement('canvas');c.width=1080;c.height=1920;const x=c.getContext('2d');x.fillStyle=['#d96','#69c','#7b5'][i];x.fillRect(0,0,1080,1920);x.fillStyle='#fff';x.font='200px sans-serif';x.fillText(String(i+1),450,1000);
const b=await new Promise(r=>c.toBlob(r,'image/jpeg',.9));out.push(await new Promise(r=>{const f=new FileReader();f.onload=()=>r(f.result.split(',')[1]);f.readAsDataURL(b)}))}return out}"""

def wav_env(path, rate=8000):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-ac', '1', '-ar', str(rate), '-f', 's16le', '-'], capture_output=True).stdout
    n = len(raw) // 2; x = struct.unpack(f'<{n}h', raw[:n * 2])
    hop = rate // 50; env = [math.sqrt(sum(v * v for v in x[i:i + hop]) / hop) / 32768 for i in range(0, n - hop, hop)]
    zc = sum(1 for i in range(1, n) if (x[i - 1] < 0) != (x[i] < 0)) / (n / rate) if n else 0
    return env, zc, n / rate

async def make_video(b, url, photos, track, sec=4):
    pg = await b.new_page(viewport={'width': 412, 'height': 915}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(url); await pg.evaluate("localStorage.setItem('phj-ui','zh');localStorage.removeItem('phj-ai');localStorage.removeItem('phj-brand')"); await pg.reload()
    await pg.wait_for_function("window.PHJMusic&&__M().L", timeout=15000)
    await pg.evaluate('newDraft()')
    await pg.set_input_files('#fAll', [{'name': f'p{i}.jpg', 'mimeType': 'image/jpeg', 'buffer': base64.b64decode(p)} for i, p in enumerate(photos)])
    for _ in range(60):
        await pg.wait_for_timeout(400)
        if await pg.evaluate("__S().draft.media.length>=3&&__S().draft.media.every(m=>m._t||m.err)"): break
    setup = f"""(()=>{{const d=__S().draft;d.cmode='self';d.mode='life';d.ind='scenery';const s=d.set;s.sty='';s.look='natural';s.ar='916';s.frame='fill';s.sub=false;s.title=false;s.end=false;s.music=true;s.mstyle='{track}';s.mpick=1;s.beat=true;s.orig=false;s.wm='none';s.blur=false;s.board=false;s.q='1080';s.dur='auto';s.lang2=''}})()"""
    await pg.evaluate(setup); await pg.evaluate("wzGo('fin')"); await pg.wait_for_timeout(200); await pg.evaluate(setup)
    await pg.click('#wzNext')
    for _ in range(80):
        await pg.wait_for_timeout(500)
        if await pg.evaluate("__S().view==='res'"): break
    await pg.evaluate("""()=>{const p=__S().proj;p.plan.segs=p.media.map((m,i)=>({m:i,sec:SEC,role:i?'dev':'open',ss:0,narration:'',subtitle:'',subtitle2:'',keywords:[]}));p.plan.title='';p.plan.endLine='';delete p.video;openRes(p)}""".replace('SEC', str(sec)))
    await pg.wait_for_timeout(300); await pg.click('#applyB')
    for _ in range(800):
        await pg.wait_for_timeout(500)
        st = await pg.evaluate("({v:!!(__S().proj&&__S().proj.video),busy:!document.querySelector('#busy').classList.contains('hide')})")
        if st['v'] and not st['busy']: break
    info = await pg.evaluate("""async()=>{const p=__S().proj;const {tl,total}=timeline(p);const t=trackOf(p);const beat=60/mBpm(p);
      const b=await mRender(t,total);const d=b.getChannelData(0),sr=b.sampleRate,hop=sr/50,env=[];for(let i=0;i+hop<d.length;i+=hop){let q=0;for(let k=0;k<hop;k+=2)q+=d[i+k]*d[i+k];env.push(Math.sqrt(q/(hop/2)))}
      const r=new FileReader();const b64=await new Promise(res=>{r.onload=()=>res(r.result.split(',')[1]);r.readAsDataURL(p.video)});
      return {id:t.id,bpm:t.bpm,total,beat,cuts:tl.map(x=>+x.t0.toFixed(3)),env,b64,type:p.video.type}}""")
    ext = 'mp4' if 'mp4' in info['type'] else 'webm'
    f = OUT / f'music_{track}.{ext}'; f.write_bytes(base64.b64decode(info.pop('b64')))
    await pg.close()
    return info, f, errs

async def part_c(b, url):
    print('Part C: real video files')
    pg = await b.new_page(); await pg.goto(url); photos = await pg.evaluate(PH); await pg.close()
    res = {}
    for track in ['pn_letter', 'el_neon']:
        info, f, errs = await make_video(b, url, photos, track)
        env, zc, dur = wav_env(f)
        ref = info['env']
        print(f'  {track}: {f.name} {dur:.1f}s audio, video {info["total"]:.1f}s, bpm {info["bpm"]}, cuts {info["cuts"]}')
        check(not errs, f'{track}: no page errors {errs[:2]}')
        check(abs(dur - info['total']) < 1.0, f'{track}: audio length matches the video ({dur:.1f} vs {info["total"]:.1f} s)')
        body = env[100:len(env) - 150]; mean = sum(body) / max(1, len(body))
        check(mean > .03, f'{track}: music is clearly audible in the MP4 (RMS {mean:.3f})')
        st, en = sum(env[1:6]) / 5, sum(env[-6:-1]) / 5
        check(st < mean * .6, f'{track}: starts with a fade-in (first 0.1 s {st:.3f} vs body {mean:.3f})')
        check(en < mean * .4, f'{track}: ends with a fade-out (last 0.1 s {en:.3f} vs body {mean:.3f})')
        # sync: cross-correlate the MP4 envelope with the composed track
        best = (-2, 0)
        n = min(len(env), len(ref))
        for lag in range(-15, 16):
            xs = [(env[i + lag], ref[i]) for i in range(30, n - 30) if 0 <= i + lag < len(env)]
            ma = sum(a for a, _ in xs) / len(xs); mb = sum(c for _, c in xs) / len(xs)
            cov = sum((a - ma) * (c - mb) for a, c in xs); va = math.sqrt(sum((a - ma) ** 2 for a, _ in xs)); vb = math.sqrt(sum((c - mb) ** 2 for _, c in xs))
            r = cov / (va * vb + 1e-9)
            if r > best[0]: best = (r, lag)
        # Sync limit: ITU-R BT.1359 — sound up to 125 ms late / 45 ms early is not noticed. The phone's own
        # recording pipeline adds some delay (about 100 ms in desktop Chromium, the same as with the old music).
        lag_ms = best[1] * 20
        check(best[0] > .6 and -45 <= lag_ms <= 125, f'{track}: MP4 music matches the composed track and is in sync (corr {best[0]:.2f}, sound {lag_ms} ms after picture, limit -45..+125 ms)')
        offs = [abs(c / info['beat'] - round(c / info['beat'])) for c in info['cuts']]
        check(max(offs) < .02, f'{track}: scene cuts land on the beat of this track (worst {max(offs):.3f} beat)')
        res[track] = zc

    # longer video (3 photos x 10 s = 30 s; one scene is at most 10 s), music keeps going (no gaps, no sudden stop), ends with a fade
    info, f, errs = await make_video(b, url, photos, 'cine_horizon', sec=10)
    env, zc, dur = wav_env(f)
    sec = [sum(env[i:i + 50]) / 50 for i in range(0, len(env) - 50, 50)]
    body = sum(sec[2:-3]) / max(1, len(sec[2:-3]))
    print(f'  long video: {dur:.1f} s audio, 1-s levels {[round(x, 2) for x in sec]}')
    check(info['total'] >= 28 and abs(dur - info['total']) < 1.2, f'long video: audio covers the whole video ({dur:.1f} vs {info["total"]:.1f} s)')
    check(min(sec[2:-3]) > body * .3, f'long video: no gaps or drop-outs in the music (quietest second {min(sec[2:-3]):.3f}, average {body:.3f})')
    check(sum(env[-6:-1]) / 5 < body * .4, 'long video: ends with a fade-out')
    check(not errs, f'long video: no page errors {errs[:2]}')
    check(abs(res['pn_letter'] - res['el_neon']) / max(res.values()) > .15, f'piano and electronic videos sound different (brightness {res["pn_letter"]:.0f} vs {res["el_neon"]:.0f} zero-crossings/s)')

async def part_d(b, url):
    print('Part D: AI picks the music (faked AI replies)')
    pg0 = await b.new_page(); await pg0.goto(url); photos = await pg0.evaluate(PH); await pg0.close()
    for picked in [None, 'pn_rain']:
        pg = await b.new_page(viewport={'width': 412, 'height': 915}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        prompts = []
        plan = {"title": "", "segs": [{"m": i, "role": "dev", "sec": 3, "narration": "", "subtitle": "", "keywords": []} for i in range(3)],
                "music": ["tr_sakura", "no_such_track", "am_mist"], "musicWhy": "樱花和安静的画面配柔和的东方旋律"}
        async def gh(route):
            if ':generateContent' in route.request.url: prompts.append(route.request.post_data or '')
            await route.fulfill(status=200, body=json.dumps({"candidates": [{"content": {"parts": [{"text": json.dumps(plan, ensure_ascii=False)}]}}]}))
        await pg.route('https://generativelanguage.googleapis.com/**', gh)
        await pg.goto(url)
        await pg.evaluate("localStorage.setItem('phj-ai',JSON.stringify({prov:'gemini',keys:{gemini:'AQ.testkey_abcdefghijklmnopqrstuvwxyz'},model:{},base:{}}));localStorage.setItem('phj-gmodel','gemini-3.5-flash');localStorage.setItem('phj-ui','zh')")
        await pg.reload(); await pg.wait_for_function("window.PHJMusic&&__M().L", timeout=15000)
        await pg.evaluate('newDraft()')
        await pg.set_input_files('#fAll', [{'name': f'p{i}.jpg', 'mimeType': 'image/jpeg', 'buffer': base64.b64decode(x)} for i, x in enumerate(photos)])
        for _ in range(60):
            await pg.wait_for_timeout(400)
            if await pg.evaluate("__S().draft.media.length>=3&&__S().draft.media.every(m=>m._t||m.err)"): break
        pk = f"s.mstyle='{picked}';s.mpick=1;" if picked else "s.mstyle='auto';s.mpick=0;"
        setup = f"(()=>{{const d=__S().draft;d.cmode='ai';d.mode='life';d.ind='scenery';d.desc='日本赏樱';const s=d.set;applySty(s,'travel');s.music=true;{pk}}})()"
        await pg.evaluate(setup); await pg.evaluate("wzGo('fin')"); await pg.wait_for_timeout(200); await pg.evaluate(setup)
        await pg.click('#wzNext')
        for _ in range(80):
            await pg.wait_for_timeout(500)
            if await pg.evaluate("__S().view==='res'"): break
        t = ' '.join(x.get('text', '') for c in json.loads(prompts[0]).get('contents', []) for x in c.get('parts', []) if 'text' in x) if prompts else ''
        st = await pg.evaluate("(()=>{const p=__S().proj;const t=trackOf({...p,set:__S().work.set});return {music:p.plan.music,why:p.plan.musicWhy,track:t&&t.id,row:(document.querySelector('#setB .msel')||{}).innerText||''}})()")
        if not picked:
            check('背景音乐' in t and 'tr_sakura' in t and 'el_neon' in t, 'auto music: the AI gets the list of library tracks with the request')
            check(st['music'] == ['tr_sakura', 'am_mist'], f'AI picks kept, unknown ids dropped ({st["music"]})')
            check(st['track'] == 'tr_sakura', f'the video uses the AI\'s first pick ({st["track"]})')
            check('AI' in st['row'] and '樱花' in st['row'], f'the music row shows the AI\'s reason: {st["row"][:90]!r}')
        else:
            check(prompts and 'tr_sakura' not in t, 'a track the user picked: the AI is not asked to choose music')
            check(st['track'] == 'pn_rain', f'the user\'s own pick is kept ({st["track"]})')
        check(not errs, f'no page errors {errs[:2]}')
        await pg.close()

async def main():
    srv, url = serve()
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
        only = sys.argv[1:] or ['a', 'b', 'c', 'd']
        if 'a' in only: await part_a(b, url)
        if 'b' in only: await part_b(b, url)
        if 'c' in only: await part_c(b, url)
        if 'd' in only: await part_d(b, url)
        await b.close()
    srv.shutdown()
    print('\nFAILED:' if FAILS else '\nALL PASSED', len(FAILS))
    for f in FAILS: print('  -', f)
    sys.exit(1 if FAILS else 0)

asyncio.run(main())
