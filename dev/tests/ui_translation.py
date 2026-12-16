import asyncio
from playwright.async_api import async_playwright
import pathlib as _pl
ROOT=_pl.Path(__file__).resolve().parents[2]
APP='file://'+str(ROOT/'index.html')
MEDIA=str(ROOT/'dev/tests/media')
OUT=ROOT/'dev/tests/output';OUT.mkdir(exist_ok=True)

JS="""()=>{const out=new Set();const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;while(n=w.nextNode()){const pe=n.parentElement;if(!pe||pe.closest('[data-notr],script,style,textarea'))continue;if(/[\\u3400-\\u9fff]/.test(n.nodeValue)){const r=pe.getBoundingClientRect();if(r.width&&getComputedStyle(pe).display!=='none'&&!pe.closest('.hide'))out.add(n.nodeValue.trim().slice(0,40))}}document.querySelectorAll('[placeholder]').forEach(e=>{if(/[\\u3400-\\u9fff]/.test(e.placeholder)&&!e.closest('.hide'))out.add('PH:'+e.placeholder.slice(0,40))});return [...out]}"""
async def m():
  async with async_playwright() as p:
    b=await p.chromium.launch();pg=await b.new_page(viewport={'width':400,'height':860},device_scale_factor=2)
    errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.goto(APP);await pg.wait_for_timeout(700)
    await pg.screenshot(path=str(OUT)+'/l0.png')
    await pg.click('[data-uil=en]');await pg.wait_for_timeout(1000)
    await pg.screenshot(path=str(OUT)+'/l1.png');print('home left:',await pg.evaluate(JS))
    await pg.click('text=+ New video');await pg.wait_for_timeout(500)
    for cm in ['ai','self']:
      await pg.evaluate(f"__S().draft.cmode='{cm}'")
      for st in await pg.evaluate("flow()"):
        await pg.evaluate(f"wzGo('{st}')");await pg.wait_for_timeout(300)
        if st=='fin' and cm=='ai': await pg.click('[data-a="finSty"]');await pg.wait_for_timeout(200)
        print('step',cm,st,await pg.evaluate(JS))
    await pg.screenshot(path=str(OUT)+'/l4.png')
    await pg.evaluate('openAI()');await pg.wait_for_timeout(300);print('ai',await pg.evaluate(JS));await pg.screenshot(path=str(OUT)+'/l5.png')
    print('errs',errs);await b.close()
asyncio.run(m())
