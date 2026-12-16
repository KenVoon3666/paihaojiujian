import asyncio,base64,sys,glob,json
from playwright.async_api import async_playwright
import pathlib as _pl
ROOT=_pl.Path(__file__).resolve().parents[2]
APP='file://'+str(ROOT/'index.html')
MEDIA=str(ROOT/'dev/tests/media')
OUT=ROOT/'dev/tests/output';OUT.mkdir(exist_ok=True)

UI,STYK,AR,LANG=sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[4]
async def m():
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required']);pg=await b.new_page(viewport={'width':400,'height':860})
    errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));pg.on('console',lambda c: c.type=='error' and errs.append('console:'+c.text[:150]))
    await pg.goto(APP);await pg.evaluate(f"localStorage.setItem('phj-ui','{UI}')");await pg.reload();await pg.wait_for_timeout(600)
    await pg.click('[data-a="new"]') if await pg.locator('[data-a="new"]').count() else await pg.evaluate("newDraft()")
    await pg.click('[data-cm="self"]');await pg.wait_for_timeout(300)
    await pg.set_input_files('#fAll',sorted(glob.glob(MEDIA+'/*.*g'))+[MEDIA+'/v1.webm']);
    for i in range(30):
      await pg.wait_for_timeout(1000)
      if await pg.evaluate("__S().draft.media.length===7&&__S().draft.media.every(m=>m._t||m.bad)"):break
    print('media',await pg.evaluate("JSON.stringify(__S().draft.media.map(m=>[m.name,m.type,m.shp,m.lu,m.ss,m.hs&&m.hs.slice(0,6)]))"))
    await pg.click('#wzNext');await pg.wait_for_timeout(300)
    await pg.click('#modeSel button >> nth=1');await pg.wait_for_timeout(300)
    await pg.click('#wzNext');await pg.wait_for_timeout(300)
    await pg.click(f'[data-sty="{STYK}"]');await pg.click('#wzNext');await pg.fill('#place','Penang' if UI!='zh' else '槟城');await pg.click('#wzNext');await pg.wait_for_timeout(300)
    await pg.click('#wzNext');await pg.wait_for_timeout(300)  # sticker step: skip
    await pg.click(f'#arA [data-v="{AR}"]');await pg.click(f'#slA [data-v="{LANG}"]');await pg.wait_for_timeout(200)
    await pg.screenshot(path=f'{OUT}/e_step4_{UI}.png',full_page=True)
    await pg.click('#wzNext')
    for i in range(30):
      await pg.wait_for_timeout(500)
      if await pg.evaluate("__S().view==='res'"):break
    await pg.wait_for_timeout(500)
    print('board',await pg.evaluate("document.querySelector('#boardSum').textContent"),'| btn',await pg.evaluate("document.querySelector('#applyB').textContent"))
    print('plan',await pg.evaluate("JSON.stringify(__S().proj.plan.segs.map(x=>[__S().proj.media[x.m].name,x.role,x.sec,x.ss,x.subtitle]))"))
    await pg.screenshot(path=f'{OUT}/e_board_{UI}.png',full_page=True)
    # storyboard edit: move last up, delete one
    await pg.click('.sg >> nth=2 >> [data-s="down"]');await pg.wait_for_timeout(200)
    await pg.click('#applyB')
    for i in range(150):
      await pg.wait_for_timeout(1000)
      if await pg.evaluate("__S().view==='res'&&!!(__S().proj&&__S().proj.video)"):break
    print('rendered after',i,'s; res',await pg.evaluate("JSON.stringify(__S().proj.res)"),'note',await pg.evaluate("document.querySelector('#dlNote').textContent"))
    data=await pg.evaluate("new Promise(r=>{const fr=new FileReader();fr.onload=()=>r(fr.result.split(',')[1]);fr.readAsDataURL(__S().proj.video)})")
    open(f'{OUT}/e_{UI}_{STYK}_{AR}.webm','wb').write(base64.b64decode(data))
    await pg.screenshot(path=f'{OUT}/e_res_{UI}.png',full_page=True)
    print('errs',errs);await b.close()
asyncio.run(m())
