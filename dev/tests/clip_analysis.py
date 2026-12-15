import asyncio
from playwright.async_api import async_playwright
import pathlib as _pl
ROOT=_pl.Path(__file__).resolve().parents[2]
APP='file://'+str(ROOT/'index.html')
MEDIA=str(ROOT/'dev/tests/media')
OUT=ROOT/'dev/tests/output';OUT.mkdir(exist_ok=True)

async def m():
  async with async_playwright() as p:
    b=await p.chromium.launch();pg=await b.new_page()
    await pg.goto(APP);await pg.wait_for_timeout(500)
    await pg.evaluate("newDraft()");await pg.set_input_files('#fAll',[MEDIA+'/v1.webm']);await pg.wait_for_timeout(4000)
    r=await pg.evaluate("""async()=>{const m=__S().draft.media[0];const v=document.createElement('video');v.muted=true;v.src=URL.createObjectURL(m.blob);await new Promise(r=>v.onloadeddata=r);const out=[];
    for(const t of [0.5,2,3.5,4.5,5.5,7]){v.currentTime=t;await new Promise(r=>{v.onseeked=r;setTimeout(r,2500)});const g=gray(v,m.w,m.h,32,32);out.push([t,v.currentTime,Math.round(g.reduce((a,x)=>a+x,0)/1024),anImg(v,m.w,m.h).shp])}return {dur:m.dur,ss:m.ss,out}}""")
    print(r);await b.close()
asyncio.run(m())
