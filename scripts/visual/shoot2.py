import json, asyncio
from playwright.async_api import async_playwright
import urllib.request
req=urllib.request.Request("http://127.0.0.1:5077/api/lead",data=json.dumps({"answers":{"tradicion":"evangelico","edad":"45-54","frecuencia":"rara","entiendes":"partes","barrera":"dificil","objetivo":"liderar","q_libros":"66","q_cartas":"pablo","q_mar":"exodo","minutos":"10","compromiso":"si"},"email":"shot@example.com"}).encode(),headers={"Content-Type":"application/json"})
lid=json.load(urllib.request.urlopen(req))["lead_id"]
B="http://127.0.0.1:5077"
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        pg=await b.new_page(viewport={"width":390,"height":844},device_scale_factor=1)
        await pg.goto(B+f"/resultado/{lid}"); await pg.wait_for_timeout(300)
        await pg.evaluate("document.querySelectorAll('img').forEach(i=>i.loading='eager')"); await pg.evaluate("(async()=>{for(let y=0;y<document.body.scrollHeight;y+=600){scrollTo(0,y);await new Promise(r=>setTimeout(r,120))}scrollTo(0,0)})()"); await pg.wait_for_timeout(3000)
        await pg.add_style_tag(content=".sticky{display:none!important}"); await pg.screenshot(path="r_full.png",full_page=True)
        await pg.evaluate("document.querySelector('.go-btn').click()"); await pg.wait_for_timeout(500)
        el=await pg.query_selector("#checkout-zone"); await el.screenshot(path="r_checkout.png")
        for st in ["1","2","3"]:
            await pg.goto(B+f"/oto/{st}/{lid}"); await pg.wait_for_timeout(500)
            await pg.screenshot(path=f"o_{st}.png",full_page=True)
        await pg.goto(B+"/quiz"); await pg.wait_for_timeout(500)
        await b.close()
asyncio.run(main())
