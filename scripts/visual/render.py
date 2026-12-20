import asyncio, sys, pathlib
from playwright.async_api import async_playwright
from PIL import Image
OUT=pathlib.Path("/home/claude/biblia-clara/static/img"); OUT.mkdir(parents=True,exist_ok=True)
FONTS="""@font-face{font-family:Lora;src:url(file:///usr/share/fonts/truetype/google-fonts/Lora-Variable.ttf)}
@font-face{font-family:Lora;font-style:italic;src:url(file:///usr/share/fonts/truetype/google-fonts/Lora-Italic-Variable.ttf)}
*{box-sizing:border-box;margin:0;padding:0} html,body{background:transparent}
body{font-family:Inter,system-ui,sans-serif;color:#23222a}"""
async def _render(jobs):
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        for name,html,w,h,transparent,q in jobs:
            pg=await b.new_page(viewport={"width":w,"height":h or 2000},device_scale_factor=2)
            f=pathlib.Path(f"/home/claude/viz/_{name}.html"); f.write_text(f"<!doctype html><html><head><meta charset=utf-8><style>{FONTS}</style></head><body>{html}</body></html>")
            await pg.goto(f.as_uri()); await pg.wait_for_timeout(250)
            png=f"/home/claude/viz/{name}.png"
            el=await pg.query_selector("body > *")
            await (el.screenshot(path=png,omit_background=transparent) if h==0 else pg.screenshot(path=png,omit_background=transparent))
            im=Image.open(png); im=im.resize((w*2*3//4 if w>700 else w*2, h*2*3//4 if w>700 else h*2), Image.LANCZOS) if False else im
            im.save(OUT/f"{name}.webp","WEBP",quality=q,method=6)
            print(name, im.size, (OUT/f"{name}.webp").stat().st_size//1024,"KB")
            await pg.close()
        await b.close()
def render(jobs): asyncio.run(_render(jobs))
