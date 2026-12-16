"""People protection test: faces must never be cut off or covered by captions / title / watermark.

Makes test photos with simple "people" (skin-coloured head, hair, shirt). Every face carries 4 cyan dots
at its corners. The video is really rendered and decoded; at 5 moments in every scene the number of
visible cyan dots is counted. A face that is cropped, pushed out of frame by zoom / pan, or covered by
text loses dots, so the test fails.

Cases cover: person at the edge of a landscape photo in a 9:16 project (smart and crop modes),
a wide group that cannot fit a 9:16 crop (must switch to the whole picture), a face at the top of a
portrait photo in a 16:9 project, captions where a face is, the title over a face, the watermark
corner, and the AI path (simulated Gemini reply with face boxes, no skin detector help).

Usage:  python people_protect.py [name filter]      Exit code 1 if any case fails.
        PHJ_ROOT=/other/copy python people_protect.py   (run against another copy of the app)
"""
import asyncio, base64, functools, http.server, json, os, pathlib, sys, threading
from playwright.async_api import async_playwright

ROOT = pathlib.Path(os.environ.get('PHJ_ROOT') or pathlib.Path(__file__).resolve().parents[2])
OUT = pathlib.Path(__file__).resolve().parent / 'output'; OUT.mkdir(exist_ok=True)
LIMIT = 150

# photo: w, h, people [(cx, cy) of the face as fractions], background kind
PH = {
    'edge':   (1600, 900, [(.1, .38)], 'outdoor'),
    'group':  (1600, 900, [(.1, .4), (.9, .4)], 'outdoor'),
    'pair':   (1600, 900, [(.38, .4), (.62, .4)], 'outdoor'),
    'topface':(900, 1200, [(.5, .1)], 'outdoor'),
    'lowface':(1080, 1920, [(.5, .8)], 'outdoor'),
    'midface':(1080, 1920, [(.5, .3)], 'outdoor'),
    'corner': (1920, 1080, [(.9, .13)], 'outdoor'),
    'scenery':(1600, 900, [], 'outdoor'),
}
# name, photos, ratio, frame, extra settings JS, subtitles?, title?, ai boxes?
CASES = [
    ('edge_916_smart', ['edge', 'scenery'], '916', 'fill', '', False, False, False),
    ('edge_916_crop', ['edge'], '916', 'crop', '', False, False, False),
    ('group_916_smart', ['group'], '916', 'fill', '', False, False, False),
    ('group_916_crop', ['group'], '916', 'crop', '', False, False, False),
    ('pair_11_crop', ['pair'], '11', 'crop', '', False, False, False),
    ('top_169_smart', ['topface'], '169', 'fill', '', False, False, False),
    ('caption_916', ['lowface'], '916', 'fill', '', True, False, False),
    ('title_916', ['midface', 'scenery'], '916', 'fill', '', False, True, False),
    ('watermark_169', ['corner'], '169', 'fill', "s.wm='name';", False, False, False),
    ('card_916_caption', ['lowface', 'edge'], '916', 'card', '', True, False, False),
    ('ai_boxes_916', ['edge', 'group'], '916', 'crop', '', False, False, True),
]

MAKE = r"""async(spec)=>{const out={};for(const [k,[w,h,ppl]] of Object.entries(spec)){const c=document.createElement('canvas');c.width=w;c.height=h;const x=c.getContext('2d');
const sky=x.createLinearGradient(0,0,0,h*.6);sky.addColorStop(0,'#5d8fd6');sky.addColorStop(1,'#a9c8ee');x.fillStyle=sky;x.fillRect(0,0,w,h);x.fillStyle='#3f7d3a';x.fillRect(0,h*.6,w,h*.4);
x.fillStyle='#6b6b6b';for(let i=0;i<5;i++)x.fillRect(w*(.05+i*.2),h*.45,w*.08,h*.15);
const fw=Math.min(w,h)*.13,fh=fw*1.28,boxes=[];
for(const [cx,cy] of ppl){const X=cx*w,Y=cy*h;x.fillStyle='#2b3a8c';x.beginPath();x.roundRect(X-fw*1.1,Y+fh*.55,fw*2.2,fh*2.4,fw*.4);x.fill();
x.fillStyle='#e0aa88';x.fillRect(X-fw*.18,Y+fh*.4,fw*.36,fh*.25);x.beginPath();x.ellipse(X,Y,fw/2,fh/2,0,0,7);x.fill();x.fillStyle='#2a1a10';x.beginPath();x.ellipse(X,Y-fh*.36,fw*.52,fh*.2,0,Math.PI,0);x.fill();
x.fillStyle='#00e6e6';for(const [dx,dy] of [[-.24,-.12],[.24,-.12],[-.22,.3],[.22,.3]]){x.beginPath();x.arc(X+dx*fw,Y+dy*fh,fw*.07,0,7);x.fill()}
boxes.push({x:(X-fw/2)/w,y:(Y-fh/2)/h,w:fw/w,h:fh/h,t:'face'},{x:(X-fw*1.1)/w,y:(Y-fh/2)/h,w:fw*2.2/w,h:fh*3.4/h,t:'person'})}
const b=await new Promise(r=>c.toBlob(r,'image/jpeg',.93));out[k]={b64:await new Promise(r=>{const f=new FileReader();f.onload=()=>r(f.result.split(',')[1]);f.readAsDataURL(b)}),boxes}}return out}"""

ANALYZE = r"""async()=>{
const p=__S().proj;const {tl,main}=timeline(p);const u=URL.createObjectURL(p.video);const v=document.createElement('video');v.muted=true;v.src=u;
await new Promise(r=>{v.onloadeddata=r;setTimeout(r,8000)});const W=v.videoWidth,H=v.videoHeight;const c=document.createElement('canvas');c.width=W;c.height=H;const x=c.getContext('2d',{willReadFrequently:true});
const sheet=document.createElement('canvas');const sw=Math.round(W/6),sh=Math.round(H/6),cols=5;sheet.width=cols*(sw+4);sheet.height=tl.length*(sh+4);const sx=sheet.getContext('2d');
const res=[];let row=0;
for(const [i,sg] of tl.entries()){for(const [j,f] of [.06,.3,.55,.8,.97].entries()){const t=Math.min(main-.02,sg.t0+sg.dur*f);v.currentTime=t;await new Promise(r=>{v.onseeked=r;setTimeout(r,3000)});x.drawImage(v,0,0);
 const d=x.getImageData(0,0,W,H).data,mk=new Uint8Array(W*H);for(let q=0;q<W*H;q++){const r=d[q*4],g=d[q*4+1],b=d[q*4+2];if(r<110&&g>150&&b>150&&Math.abs(g-b)<70)mk[q]=1}
 let n=0;const st=[];for(let q=0;q<W*H;q++){if(mk[q]!==1)continue;let a=0;st.push(q);mk[q]=2;while(st.length){const z=st.pop(),X=z%W,Y=(z/W)|0;a++;for(const y of [X>0?z-1:-1,X<W-1?z+1:-1,Y>0?z-W:-1,Y<H-1?z+W:-1])if(y>=0&&mk[y]===1){mk[y]=2;st.push(y)}}if(a>=6)n++}
 res.push({scene:i,name:p.media[sg.m].name,t:+t.toFixed(2),dots:n});sx.drawImage(c,j*(sw+4),row*(sh+4),sw,sh)}row++}
URL.revokeObjectURL(u);return {W,H,res,sheet:sheet.toDataURL('image/png').split(',')[1]}}"""

def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    h.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://127.0.0.1:{srv.server_port}/index.html'

async def run_case(pg, url, photos, name, files, ar, frame, extra, subs, title, ai):
    await pg.unroute('**/*')
    if ai:
        # simulated Gemini: knows where the faces are; the on-device skin finder is switched off for this case
        boxes = {f: photos[f]['boxes'] for f in files}
        async def gh(route):
            body = route.request.post_data or ''
            if '找出每张图里所有看得到的人' in body:
                rep = {'items': [{'i': i, 'boxes': boxes[f]} for i, f in enumerate(files)]}
            else:
                rep = {'segs': [{'m': i, 'sec': 2.4, 'role': 'dev', 'subtitle': '', 'narration': ''} for i in range(len(files))], 'title': '', 'endLine': ''}
            await route.fulfill(status=200, body=json.dumps({'candidates': [{'content': {'parts': [{'text': json.dumps(rep, ensure_ascii=False)}]}}]}))
        await pg.route('https://generativelanguage.googleapis.com/**', gh)
    await pg.goto(url); await pg.evaluate("localStorage.setItem('phj-ui','zh')")
    if ai: await pg.evaluate("""localStorage.setItem('phj-ai',JSON.stringify({prov:'gemini',keys:{gemini:'test-key'},model:{gemini:'gemini-test'},base:{}}))""")
    else: await pg.evaluate("localStorage.removeItem('phj-ai')")
    if 'wm' in extra: await pg.evaluate("localStorage.setItem('phj-brand',JSON.stringify({name:'拍好就剪测试',handle:'@test_handle_long',color:'#e8461e',phone:'',addr:''}))")
    else: await pg.evaluate("localStorage.removeItem('phj-brand')")
    await pg.reload(); await pg.wait_for_timeout(500)
    if ai: await pg.evaluate("window.skinBoxes=()=>[]")
    await pg.evaluate('newDraft()')
    await pg.set_input_files('#fAll', [{'name': f'{f}.jpg', 'mimeType': 'image/jpeg', 'buffer': base64.b64decode(photos[f]['b64'])} for f in files])
    for _ in range(60):
        await pg.wait_for_timeout(400)
        if await pg.evaluate(f"__S().draft.media.length>={len(files)}&&__S().draft.media.every(m=>m._t||m.err)"): break
    setup = f"""(()=>{{const d=__S().draft;d.mode='life';d.ind=d.ind||'scenery';const s=d.set;s.sty='';s.look='natural';s.ar='{ar}';s.frame='{frame}';s.sub={'true' if subs else 'false'};s.spos='low';s.sanim='fade';
      s.title={'true' if title else 'false'};s.end=false;s.music=false;s.wm='none';s.blur=false;s.board=true;s.q='1080';s.dur='auto';s.lang2='';{extra}}})()"""
    await pg.evaluate(setup); await pg.evaluate("wzGo('fin')"); await pg.wait_for_timeout(200); await pg.evaluate(setup)
    await pg.click('#wzNext')
    for _ in range(80):
        await pg.wait_for_timeout(500)
        if await pg.evaluate("__S().view==='res'"): break
    else:
        return None, ['never reached the storyboard']
    await pg.evaluate("""(sub)=>{const p=__S().proj;p.plan.segs=p.media.map((m,i)=>({m:i,sec:3,role:i?'dev':'open',ss:0,narration:'',subtitle:sub?'这一天真的很开心，我们终于到了！':'',subtitle2:'',keywords:[]}));
      p.plan.title=%s;p.plan.endLine='';delete p.video;openRes(p)}""" % ("'我们的旅行日记 2026'" if title else "''"), subs)
    await pg.wait_for_timeout(300); await pg.click('#applyB')
    for _ in range(LIMIT * 2):
        await pg.wait_for_timeout(500)
        st = await pg.evaluate("({v:!!(__S().proj&&__S().proj.video),busy:!document.querySelector('#busy').classList.contains('hide')})")
        if st['v'] and not st['busy']: break
        if not st['busy']: return None, ['generation stopped without a video']
    else:
        return None, ['generation hang']
    an = await pg.evaluate(ANALYZE)
    (OUT / f'people_{name}.png').write_bytes(base64.b64decode(an.pop('sheet')))
    ppl_src = await pg.evaluate("__S().proj.media.map(m=>m.ppl&&m.ppl.s)")
    fails = []
    for r in an['res']:
        want = 4 * len(PH[r['name'][:-4]][2])
        if r['dots'] < want: fails.append(f"{r['name']} @{r['t']}s: only {r['dots']}/{want} face marks visible (face cut off or covered)")
    return {**an, 'src': ppl_src}, fails

async def main():
    flt = sys.argv[1] if len(sys.argv) > 1 else ''
    srv, url = serve(); bad = 0
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
        pg = await b.new_page(viewport={'width': 412, 'height': 915})
        await pg.goto(url); photos = await pg.evaluate(MAKE, {k: v[:3] for k, v in PH.items()})
        for case in CASES:
            if flt not in case[0]: continue
            try: an, fails = await run_case(pg, url, photos, *case)
            except Exception as e: an, fails = None, [f'error: {e}']
            bad += bool(fails)
            print(('PASS' if not fails else 'FAIL'), case[0], (f"{an['W']}x{an['H']} found-by {an['src']}" if an else ''))
            for f in fails[:6]: print('   -', f)
            if len(fails) > 6: print(f'   - ... {len(fails) - 6} more')
        await b.close()
    srv.shutdown(); print('FAILED CASES:', bad); sys.exit(1 if bad else 0)

asyncio.run(main())
