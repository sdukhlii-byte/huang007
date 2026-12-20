import asyncio, json, urllib.request
from playwright.async_api import async_playwright
B="http://127.0.0.1:5077"
req=urllib.request.Request(B+"/api/lead",data=json.dumps({"answers":{"tradicion":"evangelico","edad":"45-54","frecuencia":"rara","entiendes":"partes","barrera":"dificil","objetivo":"liderar","q_libros":"66","q_cartas":"pablo","q_mar":"exodo","minutos":"10","compromiso":"si"},"email":"s4@example.com"}).encode(),headers={"Content-Type":"application/json"})
lid=json.load(urllib.request.urlopen(req))["lead_id"]
tok=json.load(open("toks.json"))["evangelico"][1]
async def shot(pg,name,full=False):
    await pg.evaluate("document.querySelectorAll('img').forEach(i=>i.loading='eager')")
    if full: await pg.evaluate("(async()=>{for(let y=0;y<document.body.scrollHeight;y+=500){scrollTo(0,y);await new Promise(r=>setTimeout(r,150))}scrollTo(0,0)})()")
    await pg.wait_for_timeout(2500 if full else 900)
    await pg.screenshot(path=f"p_{name}.png",full_page=full)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        pg=await b.new_page(viewport={"width":390,"height":844})
        await pg.goto(B+"/quiz"); await shot(pg,"q1")
        await pg.evaluate("document.querySelectorAll('#screens .opt')[0].click()"); await pg.wait_for_timeout(500); await shot(pg,"q2")
        for i in range(9):
            await pg.evaluate("(()=>{const n=document.getElementById('next');if(n){n.click();return}const o=[...document.querySelectorAll('#screens .opt')];if(o.length)o[1].click()})()"); await pg.wait_for_timeout(450)
        await pg.wait_for_timeout(600); await shot(pg,"q_loader")
        await pg.goto(B+f"/resultado/{lid}"); await pg.add_style_tag(content=".sticky{display:none!important}"); await shot(pg,"res",True)
        await pg.evaluate("document.querySelector('.go-btn').click()"); await pg.wait_for_timeout(400)
        el=await pg.query_selector("#checkout-zone"); await el.screenshot(path="p_checkout.png")
        for st in ["1","1d","2","3"]:
            await pg.goto(B+f"/oto/{st}/{lid}"); await shot(pg,"oto"+st)
        await pg.goto(B+f"/mi-plan/{tok}"); await shot(pg,"miplan",True)
        await pg.goto(B+f"/oferta/{lid}"); await shot(pg,"oferta")
        await b.close()
asyncio.run(main())
