import asyncio,json
from playwright.async_api import async_playwright
import pathlib as _pl
ROOT=_pl.Path(__file__).resolve().parents[2]
APP='file://'+str(ROOT/'index.html')
MEDIA=str(ROOT/'dev/tests/media')
OUT=ROOT/'dev/tests/output';OUT.mkdir(exist_ok=True)

async def run(mode):
  async with async_playwright() as p:
    b=await p.chromium.launch();c=await b.new_context(permissions=['clipboard-read','clipboard-write']);pg=await c.new_page()
    hits=[]
    async def h(route):
      u=route.request.url;hits.append(u.split('/v1beta/')[1][:60])
      if mode=='hang': return  # never answer
      if '/models?' in u:
        if mode=='badkey': return await route.fulfill(status=400,body=json.dumps({"error":{"message":"API key not valid"}}))
        return await route.fulfill(status=200,body=json.dumps({"models":[{"name":"models/gemini-3.5-flash","supportedGenerationMethods":["generateContent"]},{"name":"models/gemini-3.5-flash-lite","supportedGenerationMethods":["generateContent"]},{"name":"models/gemini-3.5-flash-image","supportedGenerationMethods":["generateContent"]},{"name":"models/gemini-3.6-pro","supportedGenerationMethods":["generateContent"]}]}))
      await route.fulfill(status=200,body=json.dumps({"candidates":[{"content":{"parts":[{"text":"好"}]}}]}))
    await pg.route('https://generativelanguage.googleapis.com/**',h)
    await pg.goto(APP);await pg.wait_for_timeout(800)
    await pg.evaluate("navigator.clipboard.writeText('AQ.Ab8RN6Ltest_key_abcdefghijklmnopqrstu')")
    await pg.evaluate('openAI()')
    await pg.click('[data-a=aiPaste]')
    for i in range(30):
      await pg.wait_for_timeout(1000)
      t=await pg.evaluate("document.querySelector('#toast').textContent")
      if t: break
    print(mode,'| toast:',t,'| model:',await pg.evaluate("localStorage.getItem('phj-gmodel')"),'| hits:',hits[:3],'| secs',i+1)
    await b.close()
for m in ['ok','badkey','hang']: asyncio.run(run(m))
