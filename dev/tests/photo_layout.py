"""Photo layout regression test: photos must never pile up / overlap where they should not.

Makes 6 solid-colour test photos (portrait, landscape, square; each a different colour and number),
really renders a video for every frame mode x project ratio x style, decodes the MP4 and checks,
in the middle and near the end of every scene:
  - the current photo is visible
  - no OTHER photo is visible (no stacked / overlapping photos left over from earlier scenes)
  - nothing is drawn at the same place as the previous photo by mistake
A contact sheet of all checked frames is saved to output/layout_<case>.png.

Usage:  python photo_layout.py            (all cases)
        python photo_layout.py travel     (cases whose name contains the text)
Exit code 1 if any case fails.
"""
import asyncio, base64, functools, http.server, pathlib, sys, threading
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / 'dev/tests/output'; OUT.mkdir(exist_ok=True)
LIMIT = 150

# photo size (w, h) and hue in degrees; colours are far apart so the analysis can tell them apart
PHOTOS = [(900, 1200, 0), (1600, 900, 120), (1200, 1200, 240), (900, 1600, 60), (1600, 1000, 300), (1000, 1300, 180)]

# name, ratio, frame mode, style ('' = none), photo count
CASES = [
    ('card_916_travel', '916', 'card', 'travel', 6),
    ('card_169_family', '169', 'card', 'family', 5),
    ('card_11_travel', '11', 'card', 'travel', 4),
    ('fill_916_doc', '916', 'fill', 'doc', 6),
    ('fill_169_happy', '169', 'fill', 'happy', 5),
    ('blur_11_comm', '11', 'blur', 'comm', 4),
    ('fit_916_product', '916', 'fit', 'product', 3),
    ('crop_169_event', '169', 'crop', 'event', 6),
    ('card_916_two', '916', 'card', 'travel', 2),
    ('fill_916_static', '916', 'fill', '', 3),
]

MAKE = r"""async(ps)=>{const out=[];for(const [w,h,hue] of ps){const c=document.createElement('canvas');c.width=w;c.height=h;const x=c.getContext('2d');
x.fillStyle=`hsl(${hue},85%,50%)`;x.fillRect(0,0,w,h);x.fillStyle='#fff';x.font=`900 ${Math.min(w,h)*.4}px sans-serif`;x.textAlign='center';x.textBaseline='middle';x.fillText(String(out.length+1),w/2,h/2);
const b=await new Promise(r=>c.toBlob(r,'image/jpeg',.92));out.push(await new Promise(r=>{const f=new FileReader();f.onload=()=>r(f.result.split(',')[1]);f.readAsDataURL(b)}))}return out}"""

ANALYZE = r"""async(hues)=>{
const p=__S().proj;const {tl,main}=timeline(p);const u=URL.createObjectURL(p.video);const v=document.createElement('video');v.muted=true;v.src=u;
await new Promise(r=>{v.onloadeddata=r;setTimeout(r,8000)});const W=v.videoWidth,H=v.videoHeight;const sw=Math.round(W/8),sh=Math.round(H/8);
const c=document.createElement('canvas');c.width=sw;c.height=sh;const x=c.getContext('2d',{willReadFrequently:true});
const times=[];tl.forEach((sg,i)=>{times.push([i,sg.t0+sg.dur*.55]);times.push([i,sg.t0+sg.dur*.92])});
const sheet=document.createElement('canvas');const cols=4;sheet.width=cols*(sw+6);sheet.height=Math.ceil(times.length/cols)*(sh+6);const sx=sheet.getContext('2d');sx.fillStyle='#444';sx.fillRect(0,0,sheet.width,sheet.height);
const res=[];let n=0;
for(const [i,t] of times){v.currentTime=t;await new Promise(r=>{v.onseeked=r;setTimeout(r,3000)});x.drawImage(v,0,0,sw,sh);const d=x.getImageData(0,0,sw,sh).data;
 const cnt=hues.map(()=>0),bx=hues.map(()=>[1e9,1e9,-1,-1]);
 for(let k=0,q=0;k<d.length;k+=4,q++){const r=d[k]/255,g=d[k+1]/255,b=d[k+2]/255,mx=Math.max(r,g,b),mn=Math.min(r,g,b),dl=mx-mn;if(mx<.3||dl/mx<.45)continue;
  let h=mx===r?((g-b)/dl)%6:mx===g?(b-r)/dl+2:(r-g)/dl+4;h=(h*60+360)%360;let best=-1,bd=24;hues.forEach((hh,j)=>{const dd=Math.min(Math.abs(h-hh),360-Math.abs(h-hh));if(dd<bd){bd=dd;best=j}});
  if(best>=0){cnt[best]++;const X=q%sw,Y=(q/sw)|0,B=bx[best];B[0]=Math.min(B[0],X);B[1]=Math.min(B[1],Y);B[2]=Math.max(B[2],X);B[3]=Math.max(B[3],Y)}}
 const tot=sw*sh;res.push({scene:i,t:+t.toFixed(2),expect:tl[i].m,frac:cnt.map(c=>+(c/tot).toFixed(4)),box:bx.map(B=>B[2]<0?null:[B[0]/sw,B[1]/sh,B[2]/sw,B[3]/sh].map(z=>+z.toFixed(3)))});
 sx.drawImage(c,(n%cols)*(sw+6)+3,((n/cols)|0)*(sh+6)+3);n++}
URL.revokeObjectURL(u);return {W,H,res,sheet:sheet.toDataURL('image/png').split(',')[1]}}"""

def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    h.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://127.0.0.1:{srv.server_port}/index.html'

async def run_case(pg, url, photos, name, ar, frame, sty, n):
    await pg.goto(url); await pg.evaluate("localStorage.setItem('phj-ui','zh')"); await pg.reload(); await pg.wait_for_timeout(500)
    await pg.evaluate('newDraft()')
    await pg.set_input_files('#fAll', [{'name': f'photo{i+1}.jpg', 'mimeType': 'image/jpeg', 'buffer': base64.b64decode(photos[i])} for i in range(n)])
    for _ in range(60):
        await pg.wait_for_timeout(400)
        if await pg.evaluate(f"__S().draft.media.length>={n}&&__S().draft.media.every(m=>m._t||m.err)"): break
    setup = f"""(()=>{{const d=__S().draft;d.mode='life';d.ind=d.ind||'scenery';const s=d.set;if('{sty}')applySty(s,'{sty}');else{{s.sty='';s.look='natural'}}
      s.ar='{ar}';s.frame='{frame}';s.sub=false;s.title=false;s.end=false;s.music=false;s.wm='none';s.blur=false;s.board=true;s.q='1080';s.dur='auto'}})()"""
    await pg.evaluate(setup); await pg.evaluate("wzGo('fin')"); await pg.wait_for_timeout(200); await pg.evaluate(setup)
    await pg.click('#wzNext')
    for _ in range(60):
        await pg.wait_for_timeout(500)
        if await pg.evaluate("__S().view==='res'"): break
    else:
        return None, ['never reached the storyboard']
    await pg.evaluate("""(()=>{const p=__S().proj;p.plan.segs=p.media.map((m,i)=>({m:i,sec:2.4,role:i?'dev':'open',ss:0,narration:'',subtitle:'',subtitle2:'',keywords:[]}));p.plan.title='';p.plan.endLine='';delete p.video;openRes(p)})()""")
    await pg.wait_for_timeout(300); await pg.click('#applyB')
    for _ in range(LIMIT * 2):
        await pg.wait_for_timeout(500)
        st = await pg.evaluate("({v:!!(__S().proj&&__S().proj.video),busy:!document.querySelector('#busy').classList.contains('hide')})")
        if st['v'] and not st['busy']: break
        if not st['busy']: return None, ['generation stopped without a video']
    else:
        return None, ['generation hang']
    an = await pg.evaluate(ANALYZE, [h for (_, _, h) in PHOTOS[:n]])
    (OUT / f'layout_{name}.png').write_bytes(base64.b64decode(an.pop('sheet')))
    fails = []
    for r in an['res']:
        cur = r['expect']; fr = r['frac']
        if fr[cur] < 0.03: fails.append(f"scene {r['scene']+1} @{r['t']}s: its own photo is not visible ({fr[cur]:.3f})")
        others = [(j + 1, f) for j, f in enumerate(fr) if j != cur and f > 0.004]
        if others: fails.append(f"scene {r['scene']+1} @{r['t']}s: photo {cur+1} overlaps other photo(s) {others}")
    return an, fails

async def main():
    flt = sys.argv[1] if len(sys.argv) > 1 else ''
    srv, url = serve(); bad = 0
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
        pg = await b.new_page(viewport={'width': 412, 'height': 915})
        await pg.goto(url); photos = await pg.evaluate(MAKE, PHOTOS)
        for name, ar, frame, sty, n in CASES:
            if flt not in name: continue
            try: an, fails = await run_case(pg, url, photos, name, ar, frame, sty, n)
            except Exception as e: an, fails = None, [f'error: {e}']
            bad += bool(fails)
            print(('PASS' if not fails else 'FAIL'), name, (f"{an['W']}x{an['H']}" if an else ''))
            for f in fails[:8]: print('   -', f)
            if len(fails) > 8: print(f'   - ... {len(fails) - 8} more')
        await b.close()
    srv.shutdown(); print('FAILED CASES:', bad); sys.exit(1 if bad else 0)

asyncio.run(main())
