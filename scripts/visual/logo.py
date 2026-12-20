import asyncio, pathlib
from playwright.async_api import async_playwright
from PIL import Image
FONT="@font-face{font-family:Lora;src:url(file:///usr/share/fonts/truetype/google-fonts/Lora-Variable.ttf)}*{margin:0}body{background:transparent}"
GLYPH='<svg viewBox="0 0 24 24" fill="none" stroke="#f6ead0" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" style="width:62%;height:62%"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/><path d="M12 6v7M9.5 8.5h5"/></svg>'
ICON='<div style="width:44px;height:44px;border-radius:12px;background:radial-gradient(circle at 30% 25%,#a5672c,#7a4a1f 55%,#5b3414);display:flex;align-items:center;justify-content:center;box-shadow:0 2px 6px rgba(90,50,10,.25)">'+GLYPH+'</div>'
H='<div id=l style="display:inline-flex;align-items:center;gap:11px;padding:4px">'+ICON+'<span style="font:700 30px Lora;color:#3b2414;letter-spacing:-.01em">Biblia <span style="color:#9a5b22">Clara</span></span></div>'
async def m():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome"); pg=await b.new_page(viewport={"width":400,"height":80},device_scale_factor=3)
        f=pathlib.Path("/home/claude/gen/_l.html"); f.write_text(f"<!doctype html><meta charset=utf-8><style>{FONT}</style>{H}")
        await pg.goto(f.as_uri()); await pg.wait_for_timeout(200)
        el=await pg.query_selector("#l"); await el.screenshot(path="out/logo.png",omit_background=True); await b.close()
    im=Image.open("out/logo.png"); print(im.size)
    im.save("/home/claude/biblia-clara/static/img/logo.webp","WEBP",quality=90,method=6)
    im.save("/home/claude/biblia-clara/static/img/logo.png",optimize=True)
asyncio.run(m())
