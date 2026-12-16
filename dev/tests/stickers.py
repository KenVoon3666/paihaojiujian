"""Phase 2 test: per-photo stickers and personal captions, the "?" help, and how they look in the real video.

Part A (taps only, phone-size screen, "我想自己创作" mode):
  - the sticker step shows "第 1 张，共 3 张" and can be skipped
  - add a sticker, drag it onto a face (must be moved off), resize with the corner handle, turn, bigger,
    replace, delete, write a caption, go to the next photo, thumbnails show which photos are decorated
  - "?" help opens a picture example that uses the chosen sticker category, "知道了" closes it
  - everything is saved in the browser database and is still there after reopening the draft
  - English screen of the sticker step has no left-over Chinese
Part B (real MP4 in 9:16, 16:9 and 1:1 white-frame mode):
  scene 0 = face at the bottom + pink "哈哈!" sticker placed ON the face + a caption
  scene 1 = scenery + lime "LOL" sticker, normal subtitle
  scene 2 = a face, no decoration, normal subtitle
  Checks at 3 moments in every scene: each sticker only on its own photo, faces never covered (4 cyan
  marks per face stay visible), caption shown on its photo, the AI subtitle is not shown on top of it.
Part B also adds a sticker from the finished video's 修改 tab and remakes the video.
Part C (logic): a decorated photo is never dropped as a duplicate, and is added to the plan if the AI left it out.

Usage:  python stickers.py        Exit code 1 if any check fails.
"""
import asyncio, base64, functools, http.server, json, os, pathlib, sys, threading
from playwright.async_api import async_playwright

ROOT = pathlib.Path(os.environ.get('PHJ_ROOT') or pathlib.Path(__file__).resolve().parents[2])
OUT = pathlib.Path(__file__).resolve().parent / 'output'; OUT.mkdir(exist_ok=True)
FAILS = []
def check(ok, msg):
    print(('  ok   ' if ok else '  FAIL ') + msg)
    if not ok: FAILS.append(msg)

PH = {'lowface': (1080, 1920, [(.5, .8)]), 'scenery': (1600, 900, []), 'midface': (1080, 1920, [(.5, .3)])}
MAKE = r"""async(spec)=>{const out={};for(const [k,[w,h,ppl]] of Object.entries(spec)){const c=document.createElement('canvas');c.width=w;c.height=h;const x=c.getContext('2d');
const sky=x.createLinearGradient(0,0,0,h*.6);sky.addColorStop(0,'#5d8fd6');sky.addColorStop(1,'#a9c8ee');x.fillStyle=sky;x.fillRect(0,0,w,h);x.fillStyle='#3f7d3a';x.fillRect(0,h*.6,w,h*.4);
x.fillStyle='#6b6b6b';for(let i=0;i<5;i++)x.fillRect(w*(.05+i*.2),h*.45,w*.08,h*.15);
const fw=Math.min(w,h)*.13,fh=fw*1.28,boxes=[];
for(const [cx,cy] of ppl){const X=cx*w,Y=cy*h;x.fillStyle='#2b3a8c';x.beginPath();x.roundRect(X-fw*1.1,Y+fh*.55,fw*2.2,fh*2.4,fw*.4);x.fill();
x.fillStyle='#e0aa88';x.fillRect(X-fw*.18,Y+fh*.4,fw*.36,fh*.25);x.beginPath();x.ellipse(X,Y,fw/2,fh/2,0,0,7);x.fill();x.fillStyle='#2a1a10';x.beginPath();x.ellipse(X,Y-fh*.36,fw*.52,fh*.2,0,Math.PI,0);x.fill();
x.fillStyle='#00e6e6';for(const [dx,dy] of [[-.24,-.12],[.24,-.12],[-.22,.3],[.22,.3]]){x.beginPath();x.arc(X+dx*fw,Y+dy*fh,fw*.07,0,7);x.fill()}
boxes.push({x:(X-fw/2)/w,y:(Y-fh/2)/h,w:fw/w,h:fh/h,t:'face'})}
const b=await new Promise(r=>c.toBlob(r,'image/jpeg',.93));out[k]={b64:await new Promise(r=>{const f=new FileReader();f.onload=()=>r(f.result.split(',')[1]);f.readAsDataURL(b)}),boxes}}return out}"""

# per frame: pink sticker px, lime sticker px, yellow subtitle px, white px outside the pink sticker, face marks
ANALYZE = r"""async()=>{
const p=__S().proj;const {tl,main}=timeline(p);const u=URL.createObjectURL(p.video);const v=document.createElement('video');v.muted=true;v.src=u;
await new Promise(r=>{v.onloadeddata=r;setTimeout(r,8000)});const W=v.videoWidth,H=v.videoHeight;const c=document.createElement('canvas');c.width=W;c.height=H;const x=c.getContext('2d',{willReadFrequently:true});
const sheet=document.createElement('canvas');const sw=Math.round(W/6),sh=Math.round(H/6),cols=3;sheet.width=cols*(sw+4);sheet.height=tl.length*(sh+4);const sx=sheet.getContext('2d');
const res=[];
for(const [i,sg] of tl.entries()){for(const [j,f] of [.55,.8,.97].entries()){const t=Math.min(main-.02,sg.t0+sg.dur*f);v.currentTime=t;await new Promise(r=>{v.onseeked=r;setTimeout(r,3000)});x.drawImage(v,0,0);
 const d=x.getImageData(0,0,W,H).data;let pink=0,lime=0,yel=0,px0=W,py0=H,px1=0,py1=0;const mk=new Uint8Array(W*H);
 for(let q=0;q<W*H;q++){const r=d[q*4],g=d[q*4+1],b=d[q*4+2];
  if(r>225&&g>105&&g<175&&b>155&&b<230){pink++;const X=q%W,Y=(q/W)|0;if(X<px0)px0=X;if(X>px1)px1=X;if(Y<py0)py0=Y;if(Y>py1)py1=Y}
  else if(g>225&&r>120&&r<210&&b<140)lime++;
  else if(r>225&&g>170&&g<235&&b<90)yel++;
  if(r<110&&g>150&&b>150&&Math.abs(g-b)<70)mk[q]=1}
 let white=0;const ew=(px1-px0)*.35,eh=(py1-py0)*.35;for(let q=0;q<W*H;q++){const r=d[q*4],g=d[q*4+1],b=d[q*4+2];if(r>228&&g>228&&b>228){const X=q%W,Y=(q/W)|0;if(pink>200&&X>px0-ew&&X<px1+ew&&Y>py0-eh&&Y<py1+eh)continue;white++}}
 let n=0;const st=[];for(let q=0;q<W*H;q++){if(mk[q]!==1)continue;let a=0;st.push(q);mk[q]=2;while(st.length){const z=st.pop(),X=z%W,Y=(z/W)|0;a++;for(const y of [X>0?z-1:-1,X<W-1?z+1:-1,Y>0?z-W:-1,Y<H-1?z+W:-1])if(y>=0&&mk[y]===1){mk[y]=2;st.push(y)}}if(a>=6)n++}
 res.push({scene:i,name:p.media[sg.m].name,t:+t.toFixed(2),pink,lime,yel,white,dots:n});sx.drawImage(c,j*(sw+4),i*(sh+4),sw,sh)}}
URL.revokeObjectURL(u);return {W,H,res,sheet:sheet.toDataURL('image/png').split(',')[1]}}"""

DBALL = "(new Promise(r=>{const q=indexedDB.open('phj');q.onsuccess=()=>{const t=q.result.transaction('w').objectStore('w').getAll();t.onsuccess=()=>r(t.result)}}))"

def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    h.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://127.0.0.1:{srv.server_port}/index.html'

async def upload(pg, photos, files):
    await pg.set_input_files('#fAll', [{'name': f'{f}.jpg', 'mimeType': 'image/jpeg', 'buffer': base64.b64decode(photos[f]['b64'])} for f in files])
    for _ in range(60):
        await pg.wait_for_timeout(400)
        if await pg.evaluate(f"__S().draft.media.length>={len(files)}&&__S().draft.media.every(m=>m._t||m.err)"): break

async def part_a(b, url, photos):
    print('Part A: sticker editor (taps only)')
    pg = await b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(url); await pg.evaluate("localStorage.setItem('phj-ui','zh');localStorage.removeItem('phj-ai')"); await pg.reload(); await pg.wait_for_timeout(500)
    await pg.click('[data-a="new"]'); await pg.wait_for_timeout(400)
    await pg.click('[data-cm="self"]'); await pg.wait_for_timeout(300)
    await upload(pg, photos, ['lowface', 'scenery', 'midface'])
    await pg.click('#wzNext'); await pg.wait_for_timeout(200)
    await pg.click('#modeSel [data-mode="life"]'); await pg.click('#wzNext'); await pg.wait_for_timeout(200)
    await pg.click('[data-sty="happy"]'); await pg.click('#wzNext'); await pg.wait_for_timeout(200)
    await pg.click('#wzNext'); await pg.wait_for_timeout(300)
    st = await pg.evaluate("({k:wzKey(),btn:document.querySelector('#wzNext').textContent,hd:document.querySelector('.dnav b').textContent})")
    check(st['k'] == 'deco' and '跳过' in st['btn'] and st['hd'] == '第 1 张，共 3 张', f'sticker step: {st}')
    face = await pg.evaluate("__S().draft.media[0].ppl.b.filter(x=>x.t!=='person')")
    check(len(face) >= 1, f'face found in photo 1 ({len(face)})')

    async def dec(): return await pg.evaluate("__S().draft.media[0].dec")
    async def overlaps_face():
        return await pg.evaluate("(()=>{const rx=(a,b)=>a.x<b.x+b.w&&a.x+a.w>b.x&&a.y<b.y+b.h&&a.y+a.h>b.y;const m=__S().draft.media[0];return m.dec.st.some(t=>dFaces(m).some(f=>rx(dBox(m,t.x,t.y,t.s),f)))})()")

    await pg.click('[data-dcat="0"]'); await pg.click('[data-stk="0"]'); await pg.wait_for_timeout(900)
    vis = await pg.evaluate("(()=>{const r=document.querySelector('.dsk').getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight})()")
    check(vis, 'after tapping a sticker the photo scrolls into view, so the new sticker can be seen')
    d = await dec()
    check(len(d['st']) == 1 and d['st'][0]['e'] == '🐶' and await pg.locator('.dsk').count() == 1, 'tap a sticker -> it is on the photo')
    check(not await overlaps_face(), 'new sticker is placed away from the face')
    # drag it onto the face
    sb = await pg.locator('#dSt').bounding_box(); kb = await pg.locator('.dsk').bounding_box(); f0 = face[0]
    tx, ty = sb['x'] + (f0['x'] + f0['w'] / 2) * sb['width'], sb['y'] + (f0['y'] + f0['h'] / 2) * sb['height']
    await pg.mouse.move(kb['x'] + kb['width'] / 2, kb['y'] + kb['height'] / 2); await pg.mouse.down()
    for k in range(1, 11): await pg.mouse.move(kb['x'] + kb['width'] / 2 + (tx - kb['x'] - kb['width'] / 2) * k / 10, kb['y'] + kb['height'] / 2 + (ty - kb['y'] - kb['height'] / 2) * k / 10)
    await pg.mouse.up(); await pg.wait_for_timeout(200)
    toast = await pg.evaluate("document.querySelector('#toast').textContent")
    d = await dec()
    check(len(d['st']) == 1 and not await overlaps_face() and '移开' in toast, f'dropped on the face -> moved off it ("{toast}")')
    moved = abs(d['st'][0]['y'] - 0.16) > 0.05 or abs(d['st'][0]['x'] - 0.8) > 0.05
    check(moved, f"sticker really moved by dragging ({d['st'][0]['x']:.2f},{d['st'][0]['y']:.2f})")
    # resize + turn with the corner handle
    s0, r0 = d['st'][0]['s'], d['st'][0].get('r', 0)
    hb = await pg.locator('.dsk .hr').bounding_box()
    check(hb is not None, 'selected sticker shows the corner handle')
    if hb:
        await pg.mouse.move(hb['x'] + 20, hb['y'] + 20); await pg.mouse.down()
        for k in range(1, 8): await pg.mouse.move(hb['x'] + 20 + 5 * k, hb['y'] + 20 - 6 * k)
        await pg.mouse.up(); await pg.wait_for_timeout(200)
        d = await dec(); t = d['st'][0] if d['st'] else {}
        check(bool(t) and (abs(t['s'] - s0) > .005 or abs(t.get('r', 0) - r0) > .02), f"corner handle resizes / turns (s {s0:.3f}->{t.get('s',0):.3f}, r {r0:.2f}->{t.get('r',0):.2f})")
    if not (await dec())['st']:
        await pg.click('[data-stk="0"]'); await pg.wait_for_timeout(200)
    await pg.click('.dsk'); await pg.wait_for_timeout(100)
    if not await pg.locator('[data-a="dRot"]').count(): await pg.click('.dsk')
    t0 = (await dec())['st'][0]
    await pg.click('[data-a="dRot"]'); await pg.wait_for_timeout(100)
    t1 = (await dec())['st'][0]
    check(abs(t1['r'] - t0.get('r', 0) - 3.14159 / 12) < 1e-3, '↻ 转一下 turns it')
    await pg.click('[data-a="dSm"]'); await pg.wait_for_timeout(100)
    t2 = (await dec())['st'][0]
    check(t2['s'] < t1['s'], '➖ 小一点 makes it smaller')
    await pg.click('[data-a="dBg"]'); await pg.wait_for_timeout(100)
    t3 = (await dec())['st'][0]
    check(t3['s'] > t2['s'] and not await overlaps_face(), '➕ 大一点 makes it bigger and it still stays off the face')
    await pg.click('[data-a="dRep"]'); await pg.click('[data-dcat="1"]'); await pg.click('[data-stk="0"]'); await pg.wait_for_timeout(150)
    d = await dec()
    check(len(d['st']) == 1 and d['st'][0]['e'] == 'WOW!', f"🔁 换一个 replaces it ({[x['e'] for x in d['st']]})")
    await pg.click('[data-dcat="4"]'); await pg.click('[data-stk="0"]'); await pg.wait_for_timeout(150)
    check(len((await dec())['st']) == 2, 'second sticker added (Yummy!)')
    await pg.click('[data-a="dDel"]'); await pg.wait_for_timeout(150)
    check([x['e'] for x in (await dec())['st']] == ['WOW!'], '🗑 删除 removes the selected one')
    await pg.fill('#dCap', '第一次带妈妈来看海'); await pg.wait_for_timeout(150)
    capok = await pg.evaluate("""(()=>{const rx=(a,b)=>a.x<b.x+b.w&&a.x+a.w>b.x&&a.y<b.y+b.h&&a.y+a.h>b.y;const v=document.querySelector('#dCapV span'),st=document.querySelector('#dSt').getBoundingClientRect(),m=__S().draft.media[0];if(!v)return 'no preview';const r=v.getBoundingClientRect();
      const box={x:(r.left-st.left)/st.width,y:(r.top-st.top)/st.height,w:r.width/st.width,h:r.height/st.height};return dFaces(m).some(f=>rx(box,f))?'covers face':'ok'})()""")
    check(capok == 'ok', f'caption preview is shown and not on the face ({capok})')
    check(await pg.evaluate("document.querySelector('#wzNext').textContent") == '下一步', 'Next button no longer says skip')
    # help
    await pg.click('.dlbl [data-help="stk"]'); await pg.wait_for_timeout(150)
    hv = await pg.evaluate("({on:!document.querySelector('#helpOv').classList.contains('hide'),t:document.querySelector('#helpBox h2').textContent,img:document.querySelector('#helpBox .hs img').src===stkURL('Yummy!'),btn:document.querySelector('#helpBox .big').textContent})")
    check(hv['on'] and hv['img'] and hv['btn'] == '知道了', f'"?" opens a picture example with the current category sticker ({hv["t"]})')
    await pg.screenshot(path=str(OUT / 'stickers_help.png'))
    await pg.click('[data-a="helpX"]'); await pg.wait_for_timeout(100)
    check(await pg.evaluate("document.querySelector('#helpOv').classList.contains('hide')"), '"知道了" closes the help')
    await pg.click('[data-a="dNext"]'); await pg.wait_for_timeout(150)
    check(await pg.evaluate("document.querySelector('.dnav b').textContent") == '第 2 张，共 3 张', 'next photo')
    await pg.click('[data-dcat="1"]'); await pg.click('[data-stk="4"]'); await pg.wait_for_timeout(150)
    th = await pg.evaluate("[...document.querySelectorAll('.dthumbs button')].map(b=>!!b.querySelector('i'))")
    check(th == [True, True, False], f'thumbnails mark decorated photos {th}')
    check(await pg.evaluate("__S().draft.media[0].dec.st.length===1&&__S().draft.media[2].dec===undefined"), 'stickers stay on their own photo')
    await pg.screenshot(path=str(OUT / 'stickers_editor.png'))
    # saved + reopen
    await pg.wait_for_timeout(1500)
    did = await pg.evaluate('__S().draft.id')
    saved = await pg.evaluate("(async()=>{const w=(await " + DBALL + ").find(x=>x.id===%s);return w&&w.media.map(m=>m.dec?[m.dec.st.map(t=>t.e),m.dec.cap]:null)})()" % json.dumps(did))
    check(saved and saved[0] == [['WOW!'], '第一次带妈妈来看海'] and saved[1] == [['LOL'], ''] and saved[2] is None, f'saved in the browser database {saved}')
    await pg.reload(); await pg.wait_for_timeout(600)
    await pg.click(f'[data-open="{did}"]'); await pg.wait_for_timeout(600)
    await pg.evaluate("wzGo('deco')"); await pg.wait_for_timeout(200)
    check(await pg.locator('.dsk').count() == 1 and await pg.input_value('#dCap') == '第一次带妈妈来看海', 'after reopening the draft the sticker and caption are back')
    # AI mode: the same editor from the confirm page
    await pg.evaluate("setCmode('ai');wzGo('fin')"); await pg.wait_for_timeout(150)
    check(await pg.locator('#decoBtn').is_visible(), 'AI mode: confirm page offers "add stickers or words"')
    await pg.click('#decoBtn'); await pg.wait_for_timeout(200)
    check(await pg.evaluate("!document.querySelector('#decoOv').classList.contains('hide')&&!!document.querySelector('#decoOv .dsk')"), 'it opens the same editor with the stickers')
    await pg.click('[data-a="decoDone"]'); await pg.wait_for_timeout(150)
    check(await pg.evaluate("document.querySelector('#decoOv').classList.contains('hide')&&document.querySelector('#decoHome #decoEd')!==null"), '"好了" closes it')
    await pg.click('.dlbl [data-help="ar"]'); await pg.wait_for_timeout(150)
    check(await pg.evaluate("document.querySelectorAll('#helpBox .hars > div').length===3"), '"?" next to video size shows the 3 sizes')
    await pg.click('[data-a="helpX"]')
    # English screen
    await pg.evaluate("localStorage.setItem('phj-ui','en')"); await pg.reload(); await pg.wait_for_timeout(600)
    await pg.click(f'[data-open="{did}"]'); await pg.wait_for_timeout(600); await pg.evaluate("setCmode('self');wzGo('deco')"); await pg.wait_for_timeout(300)
    await pg.click('[data-a="dNext"]'); await pg.wait_for_timeout(100); await pg.click('.dsk'); await pg.wait_for_timeout(200)
    zh = await pg.evaluate(r"""(()=>{const out=[];const w=document.createTreeWalker(document.querySelector('#vNew'),NodeFilter.SHOW_TEXT);let n;while(n=w.nextNode()){const el=n.parentElement;if(!el||el.closest('.hide,[data-notr],#dCap')||!el.offsetParent)continue;if(/[一-鿿]/.test(n.textContent))out.push(n.textContent.trim())}
      for(const el of document.querySelectorAll('#vNew [placeholder]'))if(el.offsetParent&&/[一-鿿]/.test(el.placeholder))out.push(el.placeholder);return out})()""")
    zh = [z for z in zh if z not in ('拍好就剪',)]
    check(not zh, f'English sticker screen has no Chinese left {zh}')
    ov = await pg.evaluate("document.documentElement.scrollWidth>innerWidth")
    check(not ov, 'no sideways scrolling on a phone screen')
    await pg.screenshot(path=str(OUT / 'stickers_editor_en.png'))
    check(not errs, f'no page errors {errs[:3]}')
    await pg.close()

async def part_b(b, url, photos, name, ar, frame):
    pg = await b.new_page(viewport={'width': 412, 'height': 915})
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(url); await pg.evaluate("localStorage.setItem('phj-ui','zh');localStorage.removeItem('phj-ai');localStorage.removeItem('phj-brand')"); await pg.reload(); await pg.wait_for_timeout(500)
    await pg.evaluate('newDraft()'); await upload(pg, photos, ['lowface', 'scenery', 'midface'])
    setup = f"""(()=>{{const d=__S().draft;d.cmode='self';d.mode='life';d.ind=d.ind||'scenery';const s=d.set;s.sty='';s.look='natural';s.ar='{ar}';s.frame='{frame}';s.sub=true;s.scol='yellow';s.spos='low';s.sanim='fade';
      s.title=false;s.end=false;s.music=false;s.wm='none';s.blur=false;s.board=true;s.q='1080';s.dur='auto';s.lang2='';
      const m=d.media,f=m[0].ppl.b.find(x=>x.t!=='person');m[0].dec={{st:[{{e:'哈哈!',x:f.x+f.w/2,y:f.y+f.h/2,s:.3,r:-.12}}],cap:'第一次带妈妈来看海'}};m[1].dec={{st:[{{e:'LOL',x:.5,y:.3,s:.3,r:0}}],cap:''}}}})()"""
    await pg.evaluate(setup); await pg.evaluate("wzGo('fin')"); await pg.wait_for_timeout(200); await pg.evaluate(setup)
    await pg.click('#wzNext')
    for _ in range(80):
        await pg.wait_for_timeout(500)
        if await pg.evaluate("__S().view==='res'"): break
    await pg.evaluate("""()=>{const p=__S().proj;p.plan.segs=p.media.map((m,i)=>({m:i,sec:3,role:i?'dev':'open',ss:0,narration:'',subtitle:'这一天真的很开心',subtitle2:'',keywords:[]}));p.plan.title='';p.plan.endLine='';delete p.video;openRes(p)}""")
    await pg.wait_for_timeout(300); await pg.click('#applyB')
    for _ in range(300):
        await pg.wait_for_timeout(500)
        st = await pg.evaluate("({v:!!(__S().proj&&__S().proj.video),busy:!document.querySelector('#busy').classList.contains('hide')})")
        if st['v'] and not st['busy']: break
    an = await pg.evaluate(ANALYZE)
    (OUT / f'stickers_{name}.png').write_bytes(base64.b64decode(an.pop('sheet')))
    print(f'Part B: {name} video {an["W"]}x{an["H"]}')
    for r in an['res']:
        sc, tag = r['scene'], f"scene {r['scene']} @{r['t']}s"
        faces = len(PH[r['name'][:-4]][2])
        check(r['dots'] >= 4 * faces, f"{tag}: faces not covered ({r['dots']}/{4 * faces} marks)")
        if sc == 0:
            check(r['pink'] > 300 and r['lime'] < 30, f"{tag}: only its own sticker (pink {r['pink']}, lime {r['lime']})")
            if frame != 'card': check(r['white'] > 300, f"{tag}: caption shown ({r['white']} px)")
            check(r['yel'] < 100, f"{tag}: AI subtitle hidden where the user wrote a caption (yellow {r['yel']})")
        elif sc == 1:
            check(r['lime'] > 300 and r['pink'] < 30, f"{tag}: only its own sticker (lime {r['lime']}, pink {r['pink']})")
            check(r['yel'] > 300, f"{tag}: normal subtitle still shown (yellow {r['yel']})")
        else:
            # (white-frame mode: the photo frame itself is white, so only the sticker colours are checked)
            check(r['lime'] < 30 and r['pink'] < 30 and (frame == 'card' or r['white'] < 100), f"{tag}: no decoration from other photos (pink {r['pink']}, lime {r['lime']}, white {r['white']})")
    if name == '916_fill':
        # from the finished video: 修改 tab -> add a sticker to photo 3 -> remake
        await pg.evaluate("setTab('edit')"); await pg.wait_for_timeout(200)
        await pg.click('#decoCard [data-a="decoOpen"]'); await pg.wait_for_timeout(300)
        await pg.click('[data-dk="2"]'); await pg.click('[data-dcat="1"]'); await pg.click('[data-stk="4"]'); await pg.wait_for_timeout(300)
        await pg.click('[data-a="decoDone"]'); await pg.wait_for_timeout(200)
        btn = await pg.evaluate("document.querySelector('#applyB').textContent")
        check(btn == '套用改动，重新生成', f'result page: after adding a sticker the remake button is ready ({btn})')
        old = await pg.evaluate("__S().proj.video.size")
        await pg.click('#applyB')
        for _ in range(300):
            await pg.wait_for_timeout(500)
            st = await pg.evaluate("({v:__S().proj&&__S().proj.video&&__S().proj.video.size,busy:!document.querySelector('#busy').classList.contains('hide')})")
            if st['v'] and st['v'] != old and not st['busy']: break
        an = await pg.evaluate(ANALYZE)
        (OUT / 'stickers_remake.png').write_bytes(base64.b64decode(an.pop('sheet')))
        s2 = [r for r in an['res'] if r['scene'] == 2]
        check(all(r['lime'] > 300 and r['dots'] >= 4 for r in s2), f"remade video shows the new sticker on photo 3 and the face is clear {[(r['lime'], r['dots']) for r in s2]}")
        check(all(r['pink'] > 300 for r in an['res'] if r['scene'] == 0), 'earlier stickers are still there after the remake')
    check(not errs, f'no page errors {errs[:3]}')
    await pg.close()

async def part_c(b, url):
    print('Part C: decorated photos are always used')
    pg = await b.new_page(); await pg.goto(url); await pg.wait_for_timeout(300)
    r = await pg.evaluate("""(()=>{const mk=dec=>({type:'image',hs:'00ff00ff00ff00ff',cs:[10,10,10],shp:500,lu:.5,ct:.3,time:1000,dec});
      const p={media:[mk(undefined),mk({st:[{e:'🐶',x:.5,y:.5,s:.2,r:0}],cap:''})]};p.media[0].shp=900;analyzeSet(p);const skipped=p.media.map(m=>!!m.skip);
      const p2={media:[{type:'image'},{type:'image'},{type:'image',dec:{st:[],cap:'好开心'}}]};const plan=postPlan(p2,{segs:[{m:0,sec:2},{m:1,sec:2}]});
      return {skipped,segs:plan.segs.map(x=>x.m),sec:plan.segs.find(x=>x.m===2)?.sec}})()""")
    check(r['skipped'][1] is False, f"near-duplicate with stickers is kept ({r['skipped']})")
    check(2 in r['segs'] and r['segs'][-1] != 2 or r['segs'] == [0, 2, 1], f"photo with a caption is added to the plan ({r['segs']}, {r['sec']} s)")
    await pg.close()

async def main():
    srv, url = serve()
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
        pg = await b.new_page(); await pg.goto(url); photos = await pg.evaluate(MAKE, {k: list(v) for k, v in PH.items()}); await pg.close()
        await part_a(b, url, photos)
        for name, ar, fr in [('916_fill', '916', 'fill'), ('169_fill', '169', 'fill'), ('11_card', '11', 'card')]:
            await part_b(b, url, photos, name, ar, fr)
        await part_c(b, url)
        await b.close()
    srv.shutdown(); print('FAILED CHECKS:', len(FAILS)); sys.exit(1 if FAILS else 0)

asyncio.run(main())
