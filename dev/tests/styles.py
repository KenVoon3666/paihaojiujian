import asyncio,base64,json
from playwright.async_api import async_playwright
import pathlib as _pl
ROOT=_pl.Path(__file__).resolve().parents[2]
APP='file://'+str(ROOT/'index.html')
MEDIA=str(ROOT/'dev/tests/media')
OUT=ROOT/'dev/tests/output';OUT.mkdir(exist_ok=True)

async def m():
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required']);pg=await b.new_page(viewport={'width':400,'height':860})
    await pg.goto(APP);await pg.evaluate("localStorage.setItem('phj-ui','zh')");await pg.reload();await pg.wait_for_timeout(600)
    await pg.click('[data-a="demo"]');await pg.wait_for_timeout(2500)
    r=await pg.evaluate("""()=>{const d=__S().draft;const plan=fallbackPlan({...d,set:d.set});const out={};for(const k of Object.keys(__X().STY)){const set={...d.set};applySty(set,k);const t=timeline({...d,plan,set});out[k]=[+t.main.toFixed(1),+(t.main/t.tl.length).toFixed(2),__X().STY[k].tr,set.look,set.mstyle,set.frame]}return out}""")
    for k,v in r.items():print(k,v)
    for k in ['emo','comm','happy','product']:
      await pg.evaluate(f"(()=>{{const d=__S().draft;applySty(d.set,'{k}');d.set.board=false;d.set.music=false}})()")
      plan=await pg.evaluate("(()=>{const d=__S().draft;const pl=fallbackPlan(d);const t=timeline({...d,plan:pl,set:d.set});return t.tl[2].t0})()")
      await pg.click('#wzNext') if await pg.evaluate("__S().view==='new'") else None
      await pg.evaluate("wzGo('fin')");await pg.click('#wzNext')
      for i in range(120):
        await pg.wait_for_timeout(1000)
        if await pg.evaluate("__S().view==='res'&&!!(__S().proj&&__S().proj.video)"):break
      t0=await pg.evaluate("(()=>{const p=__S().proj;return timeline(p).tl[2].t0})()")
      data=await pg.evaluate("new Promise(r=>{const fr=new FileReader();fr.onload=()=>r(fr.result.split(',')[1]);fr.readAsDataURL(__S().proj.video)})")
      open(f'{OUT}/sty_{k}.webm','wb').write(base64.b64decode(data));print(k,'cut at',t0)
      open(f'{OUT}/sty_{k}.t','w').write(str(t0))
      await pg.click('#vRes [data-a="home"]');await pg.wait_for_timeout(500);await pg.click('[data-a="demo"]');await pg.wait_for_timeout(2500)
    await b.close()
asyncio.run(m())
