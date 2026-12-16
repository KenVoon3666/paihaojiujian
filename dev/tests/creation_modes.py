"""Phase 1 test: the two creation modes and the guided steps, driven only by taps (like a user).

Checks
  - a new project starts with the mode question; both big cards are shown, AI is pre-selected
  - AI mode: 5 steps, no storyboard, Next works without typing anything, style picked by AI and changeable,
    a real MP4 is made, the mode is saved with the project
  - Self mode: 7 steps (adds style and the photo stickers/words step), "let AI choose" button, storyboard before the video, real MP4, mode saved
  - Back / Next keep what was typed and chosen
  - a saved draft reopens in its own mode at the photo step
  - no page errors; mode screen screenshots in zh / en / ms at phone size (output/mode_*.png)
Usage: python creation_modes.py        Exit code 1 if anything fails.
"""
import asyncio, base64, functools, http.server, pathlib, sys, threading
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / 'dev/tests/output'; OUT.mkdir(exist_ok=True)
MEDIA = ROOT / 'dev/tests/media'
FILES = [str(MEDIA / f) for f in ('a1.jpg', 'b1.jpg', 'd1.jpg')]
fails = []
def check(ok, msg):
    print(('  ok  ' if ok else '  FAIL') , msg)
    if not ok: fails.append(msg)

def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT)); h.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://127.0.0.1:{srv.server_port}/index.html'

DBALL = "new Promise(r=>{const q=indexedDB.open('phj');q.onsuccess=()=>{const t=q.result.transaction('w').objectStore('w').getAll();t.onsuccess=()=>r(t.result)}})"

async def fresh(pg, url, lang='zh'):
    await pg.goto(url); await pg.evaluate(f"localStorage.setItem('phj-ui','{lang}')"); await pg.reload(); await pg.wait_for_timeout(500)

async def state(pg):
    return await pg.evaluate("({k:wzKey(),n:flow().length,btn:document.querySelector('#wzNext').textContent,dis:document.querySelector('#wzNext').disabled,tag:document.querySelector('#cmTag').textContent,cm:__S().draft&&__S().draft.cmode})")

async def add_photos(pg):
    await pg.set_input_files('#fAll', FILES)
    for _ in range(40):
        await pg.wait_for_timeout(400)
        if await pg.evaluate("__S().draft.media.length===3&&__S().draft.media.every(m=>m._t||m.err)"): return

async def wait_video(pg, limit=150):
    for _ in range(limit * 2):
        await pg.wait_for_timeout(500)
        if await pg.evaluate("__S().view==='res'&&!!(__S().proj&&__S().proj.video)&&document.querySelector('#busy').classList.contains('hide')"): return True
    return False

async def ai_mode(pg, url):
    print('AI mode')
    await fresh(pg, url); await pg.click('[data-a="new"]'); await pg.wait_for_timeout(300)
    st = await state(pg)
    cards = await pg.evaluate("[...document.querySelectorAll('#cmSel .cm')].map(b=>({cm:b.dataset.cm,on:b.classList.contains('on'),h:b.getBoundingClientRect().height}))")
    check(st['k'] == 'mode', f"starts with the mode question (step {st['k']})")
    check([c['cm'] for c in cards] == ['ai', 'self'] and cards[0]['on'], f'two cards, AI pre-selected {cards}')
    check(all(c['h'] >= 140 for c in cards), 'cards are big (>= 140 px tall)')
    await pg.click('[data-cm="ai"]'); await pg.wait_for_timeout(300); st = await state(pg)
    check(st['k'] == 'media' and st['n'] == 5 and 'AI' in st['tag'], f"AI card -> photo step, 5 steps, header tag ({st})")
    check(st['dis'], 'Next is blocked until photos are added')
    await add_photos(pg); await pg.click('#wzNext'); await pg.wait_for_timeout(300)
    check((await state(pg))['k'] == 'kind', 'Next -> video kind')
    await pg.click('#modeSel [data-mode="life"]'); await pg.wait_for_timeout(200)
    await pg.click('#wzNext'); await pg.wait_for_timeout(300); st = await state(pg)
    check(st['k'] == 'words' and '跳过' in st['btn'], f"words step can be skipped ({st['btn']})")
    await pg.fill('#place', '槟城'); await pg.dispatch_event('#place', 'input')
    await pg.click('#wzPrev'); await pg.wait_for_timeout(200); await pg.click('#wzNext'); await pg.wait_for_timeout(200)
    check(await pg.input_value('#place') == '槟城', 'Back / Next keeps the typed place')
    await pg.click('#wzNext'); await pg.wait_for_timeout(300); st = await state(pg)
    fin = await pg.evaluate("document.querySelector('#finSty').innerText")
    check(st['k'] == 'fin' and st['btn'] == '生成视频' and 'AI' in fin, f"confirm page shows the AI-picked style ({fin!r})")
    await pg.click('[data-a="finSty"]'); await pg.wait_for_timeout(200)
    check(await pg.evaluate("!document.querySelector('#stySel2').classList.contains('hide')"), 'style can be changed on the confirm page')
    await pg.click('#stySel2 [data-sty="doc"]'); await pg.wait_for_timeout(200)
    check(await pg.evaluate("__S().draft.set.sty==='doc'&&document.querySelector('#finSty').innerText.includes('电影纪录')"), 'picked style is shown')
    await pg.click('#muA [data-k="music"]'); await pg.wait_for_timeout(150); await pg.click('#muA [data-k="music"]'); await pg.wait_for_timeout(150)
    check(await pg.evaluate("__S().draft.set.music===true"), 'music switch on the confirm page works')
    await pg.click('#arA [data-v="11"]'); await pg.wait_for_timeout(150)
    await pg.click('#wzNext')
    ok = await wait_video(pg)
    board_seen = await pg.evaluate("__S().proj&&__S().proj.set.board")
    check(ok, 'AI mode makes a real video without the storyboard step')
    check(board_seen is False, 'AI mode skips the storyboard')
    if ok:
        info = await pg.evaluate("(async()=>{const p=__S().proj;const u=URL.createObjectURL(p.video);const v=document.createElement('video');v.src=u;await new Promise(r=>{v.onloadeddata=r;setTimeout(r,8000)});return {w:v.videoWidth,h:v.videoHeight,d:v.duration,type:p.video.type,size:p.video.size}})()")
        check(info['w'] == info['h'] and info['w'] > 0 and info['size'] > 50000, f'video is 1:1 and not empty {info}')
    saved = await pg.evaluate("(async()=>{const w=(await "+DBALL+").find(x=>x.id===__S().proj.id);return w&&w.cmode})()")
    check(saved == 'ai', f'mode saved with the project ({saved})')

async def self_mode(pg, url):
    print('Self mode')
    await fresh(pg, url); await pg.click('[data-a="new"]'); await pg.wait_for_timeout(300)
    await pg.click('[data-cm="self"]'); await pg.wait_for_timeout(300); st = await state(pg)
    check(st['k'] == 'media' and st['n'] == 7 and '自己' in st['tag'], f'self card -> 7 steps ({st})')
    await add_photos(pg); await pg.click('#wzNext'); await pg.wait_for_timeout(200)
    await pg.click('#wzNext'); await pg.wait_for_timeout(300)
    check((await state(pg))['k'] == 'style', 'self mode asks for a style')
    await pg.click('[data-a="styAuto"]'); await pg.wait_for_timeout(200)
    check(await pg.evaluate("!!__S().draft.set.sty&&!!document.querySelector('#stySel .on')"), '"let AI choose" picks a style')
    await pg.click('[data-sty="happy"]'); await pg.click('#wzNext'); await pg.wait_for_timeout(200)
    await pg.fill('#desc', '第一次去看海'); await pg.dispatch_event('#desc', 'input')
    await pg.click('#wzPrev'); await pg.wait_for_timeout(200)
    check(await pg.evaluate("__S().draft.set.sty==='happy'&&document.querySelector('#stySel .on').dataset.sty==='happy'"), 'Back shows the chosen style')
    await pg.click('#wzNext'); await pg.wait_for_timeout(200)
    check(await pg.input_value('#desc') == '第一次去看海', 'text kept after Back / Next')
    await pg.click('#wzNext'); await pg.wait_for_timeout(300); st = await state(pg)
    check(st['k'] == 'deco' and '跳过' in st['btn'], f"sticker step can be skipped ({st['btn']})")
    await pg.click('#wzNext'); await pg.wait_for_timeout(300); st = await state(pg)
    check(st['k'] == 'fin', 'confirm page')
    await pg.click('#wzNext')
    for _ in range(80):
        await pg.wait_for_timeout(500)
        if await pg.evaluate("__S().view==='res'"): break
    board = await pg.evaluate("__S().view==='res'&&!__S().proj.video&&!document.querySelector('#boardInfo').classList.contains('hide')")
    check(board, 'self mode shows the storyboard before making the video')
    await pg.click('#applyB'); ok = await wait_video(pg)
    check(ok, 'self mode makes a real video after the storyboard')
    saved = await pg.evaluate("(async()=>{const w=(await "+DBALL+").find(x=>x.id===__S().proj.id);return w&&[w.cmode,w.set.sty]})()")
    check(saved == ['self', 'happy'], f'mode + style saved ({saved})')

async def draft_reopen(pg, url):
    print('Draft reopen')
    await fresh(pg, url); await pg.click('[data-a="new"]'); await pg.wait_for_timeout(300)
    await pg.click('[data-cm="self"]'); await pg.wait_for_timeout(300); await add_photos(pg)
    await pg.wait_for_timeout(1500)
    await pg.click('[data-a="home"]'); await pg.wait_for_timeout(600)
    did = await pg.evaluate("__S().draft.id")
    await pg.click(f'[data-open="{did}"]'); await pg.wait_for_timeout(600); st = await state(pg)
    check(st['k'] == 'media' and st['cm'] == 'self' and st['n'] == 7, f'draft reopens at the photo step in self mode ({st})')
    check(await pg.evaluate("__S().draft.media.length") == 3, 'draft keeps its photos')

async def shots(b, url):
    for lang in ['zh', 'en', 'ms']:
        pg = await b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        await fresh(pg, url, lang); await pg.click('[data-a="new"]'); await pg.wait_for_timeout(700)
        await pg.screenshot(path=str(OUT / f'mode_{lang}.png'))
        ov = await pg.evaluate("document.documentElement.scrollWidth>innerWidth")
        check(not ov, f'{lang}: no sideways scrolling on a 390 px phone screen')
        await pg.close()

async def main():
    srv, url = serve()
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
        pg = await b.new_page(viewport={'width': 390, 'height': 844})
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await ai_mode(pg, url); await self_mode(pg, url); await draft_reopen(pg, url)
        check(not errs, f'no page errors {errs[:3]}')
        await shots(b, url)
        await b.close()
    srv.shutdown(); print('FAILED CHECKS:', len(fails)); sys.exit(1 if fails else 0)

asyncio.run(main())
