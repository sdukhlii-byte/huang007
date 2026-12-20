import asyncio, base64, pathlib
from playwright.async_api import async_playwright
from PIL import Image
I="/home/claude/biblia-clara/static/img/"
def u(f): return "data:image/webp;base64,"+base64.b64encode(open(I+f,"rb").read()).decode()
def compose(main_book, extras, phone="phone-dia1.webp", pdf="pdf-plan90.webp"):
    ex="".join(f'<img src="{u(b)}" style="position:absolute;bottom:0px;left:{l}px;height:{h}px">' for b,l,h in extras)
    return f'''<div style="position:relative;width:1200px;height:900px">
<img src="{u(pdf)}" style="position:absolute;left:10px;top:40px;width:640px;opacity:.97">
<img src="{u(main_book)}" style="position:absolute;left:330px;bottom:20px;height:800px">
{ex}
<img src="{u(phone)}" style="position:absolute;right:90px;bottom:10px;height:640px">
</div>'''
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        for name,html in [
          ("bundle-plan90",compose("book-plan90.webp",[])),
          ("bundle-oferta",compose("book-plan30.webp",[],"phone-dia1.webp")),
          ("bundle-completo",compose("book-plan90.webp",[("book-parabolas.webp",60,400),("book-oraciones.webp",250,370)])),
        ]:
            pg=await b.new_page(viewport={"width":1200,"height":900})
            f=pathlib.Path("/home/claude/gen/_b.html"); f.write_text(f"<!doctype html><meta charset=utf-8><body style='margin:0;background:transparent'>{html}")
            await pg.goto(f.as_uri()); await pg.wait_for_timeout(300)
            await pg.screenshot(path=f"out/{name}.png",omit_background=True); await pg.close()
            im=Image.open(f"out/{name}.png"); bb=im.getchannel("A").point(lambda v:255 if v>6 else 0).getbbox(); im=im.crop(bb)
            im.thumbnail((1080,1080)); im.save(I+name+".webp","WEBP",quality=82,method=6); print(name,im.size)
        await b.close()
asyncio.run(main())
