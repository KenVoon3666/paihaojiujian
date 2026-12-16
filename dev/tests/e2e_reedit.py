import asyncio,glob
from playwright.async_api import async_playwright
import pathlib as _pl
ROOT=_pl.Path(__file__).resolve().parents[2]
APP='file://'+str(ROOT/'index.html')
MEDIA=str(ROOT/'dev/tests/media')
OUT=ROOT/'dev/tests/output';OUT.mkdir(exist_ok=True)

async def m():
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required']);pg=await b.new_page(viewport={'width':400,'height':860})
    errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.goto(APP);await pg.evaluate("localStorage.setItem('phj-ui','zh')");await pg.reload();await pg.wait_for_timeout(600)
    await pg.click('[data-a="demo"]');await pg.wait_for_timeout(2500)
    await pg.evaluate("__S().draft.set.board=false");await pg.evaluate("wzGo('fin')");await pg.wait_for_timeout(300)
    await pg.screenshot(path=str(OUT)+'/step4.png',full_page=True)
    await pg.click('#wzNext')
    for i in range(120):
      await pg.wait_for_timeout(1000)
      if await pg.evaluate("__S().view==='res'&&!!(__S().proj&&__S().proj.video)"):break
    print('direct render secs',i)
    v1=await pg.evaluate("__S().proj.video.size")
    await pg.fill('.sg >> nth=1 >> textarea[data-f="subtitle"]','改过的字幕');await pg.wait_for_timeout(200)
    print('btn',await pg.evaluate("document.querySelector('#applyB').textContent"))
    await pg.click('#applyB')
    await pg.wait_for_timeout(1500)
    for i in range(120):
      await pg.wait_for_timeout(1000)
      if await pg.evaluate("__S().view==='res'&&document.querySelector('#busy').classList.contains('hide')"):break
    print('rerender secs',i,'sub',await pg.evaluate("__S().proj.plan.segs[1].subtitle"),'hist',await pg.evaluate("__S().proj.hist.length"),'undo visible',await pg.evaluate("!document.querySelector('#undoB').classList.contains('hide')"))
    # reopen from home
    await pg.click('#vRes [data-a="home"]');await pg.wait_for_timeout(800);await pg.click('[data-open] >> nth=0');await pg.wait_for_timeout(1000)
    print('reopen view',await pg.evaluate("__S().view"),'has video',await pg.evaluate("!!__S().proj.video"))
    print('errs',errs);await b.close()
asyncio.run(m())
