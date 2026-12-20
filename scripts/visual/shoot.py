import json, asyncio
from playwright.async_api import async_playwright
t=json.load(open("toks.json"))["evangelico"][1]
B="http://127.0.0.1:5077"
pages={"s_dia1":f"/mi-plan/{t}/dia/1","s_miplan":f"/mi-plan/{t}","s_club":f"/mi-plan/{t}/club/1/1",
 "s_kit":f"/mi-plan/{t}/producto/kit_lider","s_ninos":f"/mi-plan/{t}/producto/ninos","s_parab":f"/mi-plan/{t}/producto/parabolas",
 "s_orac":f"/mi-plan/{t}/producto/oraciones","s_dia27":f"/mi-plan/{t}/dia/24"}
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        pg=await b.new_page(viewport={"width":390,"height":844},device_scale_factor=2)
        for k,u in pages.items():
            await pg.goto(B+u); await pg.wait_for_timeout(300)
            await pg.add_style_tag(content=".footer,footer{display:none!important}")
            await pg.screenshot(path=f"{k}.png")
            print(k, await pg.evaluate("document.body.innerText.slice(0,80)"))
        await b.close()
asyncio.run(main())
