import asyncio
from playwright.async_api import async_playwright
import pathlib as _pl
ROOT=_pl.Path(__file__).resolve().parents[2]
APP='file://'+str(ROOT/'index.html')
MEDIA=str(ROOT/'dev/tests/media')
OUT=ROOT/'dev/tests/output';OUT.mkdir(exist_ok=True)

async def m():
  async with async_playwright() as p:
    b=await p.chromium.launch();pg=await b.new_page(viewport={'width':1280,'height':800})
    await pg.goto(APP);await pg.evaluate("localStorage.setItem('phj-ui','en')");await pg.reload();await pg.wait_for_timeout(600)
    await pg.click('[data-a="demo"]');await pg.wait_for_timeout(2000);await pg.evaluate("wzGo('fin')");await pg.wait_for_timeout(300)
    await pg.screenshot(path=str(OUT)+'/wide.png');
    ov=await pg.evaluate("document.documentElement.scrollWidth>innerWidth");print('horizontal overflow',ov);await b.close()
asyncio.run(m())
