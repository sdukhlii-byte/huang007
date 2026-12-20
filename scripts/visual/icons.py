import asyncio, pathlib
from playwright.async_api import async_playwright
GLYPH='''<svg viewBox="0 0 24 24" fill="none" stroke="#f6ead0" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" style="width:100%;height:100%"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/><path d="M12 6v7M9.5 8.5h5"/></svg>'''
def html(size, maskable, radius):
    g=0.50 if maskable else 0.60
    return f'''<div style="width:{size}px;height:{size}px;border-radius:{radius}px;background:radial-gradient(circle at 30% 25%,#a5672c,#7a4a1f 55%,#5b3414);display:flex;align-items:center;justify-content:center">
<div style="width:{int(size*g)}px;height:{int(size*g)}px">{GLYPH}</div></div>'''
async def m():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        for name,size,mask,rad in [("icon-192",192,False,40),("icon-512",512,False,108),("maskable-512",512,True,0),("apple-touch-icon",180,True,0),("favicon-32",32,False,7)]:
            pg=await b.new_page(viewport={"width":size,"height":size})
            f=pathlib.Path("/home/claude/gen/_i.html"); f.write_text(f"<!doctype html><body style='margin:0;background:transparent'>{html(size,mask,rad)}")
            await pg.goto(f.as_uri()); await pg.screenshot(path=f"/home/claude/biblia-clara/static/icons/{name}.png",omit_background=True); await pg.close()
        await b.close()
asyncio.run(m())
