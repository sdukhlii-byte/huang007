import asyncio, base64, io, pathlib
from playwright.async_api import async_playwright
from PIL import Image
def b64(p,maxw=1024):
    im=Image.open(p).convert("RGB"); b=io.BytesIO(); im.save(b,"JPEG",quality=90); return "data:image/jpeg;base64,"+base64.b64encode(b.getvalue()).decode()
DARK="#3b2414"; CREAM="#f6ead0"
C={ # key: (art, kicker, title, big, sub, text color)
"plan90":("cover-plan90","Biblia Clara","Plan Bíblico Personalizado","90 días","Toda la historia de la Biblia, en orden",DARK),
"plan30":("cover-plan30","Biblia Clara","Plan Bíblico","30 días","De la Creación a la salida de Egipto",DARK),
"plan_resto":("cover-plan90","Biblia Clara · Tu plan continúa","Días 31 a 90","","Del Éxodo al Apocalipsis",DARK),
"parabolas":("cover-parabolas","Biblia Clara","Las 40 parábolas de Jesús","","explicadas una por una",DARK),
"oraciones":("cover-oraciones","Biblia Clara","365 oraciones","","una para cada día del año",CREAM),
"kit_lider":("cover-kit-lider","Biblia Clara","Kit del Líder","52","estudios bíblicos listos para tu grupo",CREAM),
"kit_lider_lite":("cover-kit-lider","Biblia Clara","Kit del Líder Esencial","26","estudios bíblicos listos para tu grupo",CREAM),
"ninos":("cover-ninos","Biblia Clara","Biblia para niños","100","historias + actividades",DARK),
"ninos_lite":("cover-ninos","Biblia Clara","Biblia para niños","50","historias + actividades",DARK),
"audio":("cover-audio","Biblia Clara","Tu plan en audio","","cada día, narrado",CREAM),
"club":("cover-club","Biblia Clara","Club","","un plan nuevo de 30 días cada mes",DARK),
"club-salmos":("cover-club-salmos","Club Biblia Clara · Mes 1","Salmos","","30 días para aprender a orar",DARK),
"guia":("cover-guia","Regalo · Guía rápida","Cómo leer la Biblia sin perderte","","las 8 etapas de la historia y 4 preguntas para cualquier pasaje",DARK),
"club-sermon":("cover-club-sermon","Club Biblia Clara · Mes 2","El Sermón del Monte","","30 días con las palabras de Jesús",DARK),
}
FONT="""@font-face{font-family:Lora;src:url(file:///usr/share/fonts/truetype/google-fonts/Lora-Variable.ttf)}
@font-face{font-family:Lora;font-style:italic;src:url(file:///usr/share/fonts/truetype/google-fonts/Lora-Italic-Variable.ttf)}
*{margin:0;padding:0;box-sizing:border-box}body{background:transparent}"""
def cover_html(k):
    art,kick,title,big,sub,col=C[k]; light=col==CREAM
    shade="rgba(20,10,0,.35)" if light else "rgba(255,248,230,.55)"
    return f"""<div id=c style="width:1024px;height:1536px;position:relative;background:url({b64('src/'+art+'.png')}) center/cover;font-family:Lora;color:{col};text-align:center;overflow:hidden">
<div style="position:absolute;inset:0;background:linear-gradient(180deg,{shade} 0%,transparent 42%)"></div>
<div style="position:absolute;left:70px;right:70px;top:96px">
<div style="font:600 30px Inter;letter-spacing:.32em;text-transform:uppercase;opacity:.85">{kick}</div>
<div style="width:120px;height:2px;background:{col};opacity:.6;margin:26px auto 30px"></div>
<div style="font-weight:700;font-size:{96 if len(title)<14 else 78 if len(title)<22 else 68}px;line-height:1.06">{title}</div>
{f'<div style="font-weight:700;font-size:170px;line-height:1;margin-top:6px">{big}</div>' if big else ''}
<div style="font-style:italic;font-size:44px;line-height:1.25;margin-top:{18 if big else 26}px;opacity:.92">{sub}</div></div>
<div style="position:absolute;inset:26px;border:2px solid {col};opacity:.35;border-radius:6px"></div></div>"""
def book_html(src,thick=70):
    return f"""<div style="width:980px;height:1180px;display:flex;align-items:center;justify-content:center;perspective:2400px">
<div style="position:relative;width:640px;height:960px;transform:rotateY(-28deg) rotateX(3deg) translateX(-30px);transform-style:preserve-3d">
<div style="position:absolute;left:0;top:0;width:640px;height:960px;transform:translateZ(-{thick}px);background:#24140a;border-radius:4px;box-shadow:-30px 50px 90px rgba(40,20,0,.45)"></div>
<div style="position:absolute;left:100%;top:8px;height:944px;width:{thick}px;transform-origin:left center;transform:translateX(-6px) rotateY(90deg);background:linear-gradient(90deg,#d9cbb0,#f5eddc 20%,#efe4cf 80%,#cdbd9e),repeating-linear-gradient(0deg,rgba(0,0,0,.05) 0 1px,transparent 1px 3px);background-blend-mode:multiply"></div>
<div style="position:absolute;left:0;top:952px;width:634px;height:{thick}px;transform-origin:top center;transform:rotateX(-90deg);background:#efe4cf"></div>
<div style="position:absolute;inset:0;background:url({src}) center/cover;border-radius:3px 6px 6px 3px;box-shadow:inset 10px 0 14px -6px rgba(0,0,0,.45),inset -2px 0 0 rgba(255,255,255,.18)"></div>
<div style="position:absolute;inset:0;border-radius:3px 6px 6px 3px;background:linear-gradient(100deg,rgba(255,255,255,.0) 40%,rgba(255,255,255,.14) 55%,rgba(255,255,255,0) 70%)"></div>
</div></div>"""
async def main():
    W=pathlib.Path("/home/claude/biblia-clara/static/img"); W.mkdir(exist_ok=True)
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        pg=await b.new_page(viewport={"width":1024,"height":1536})
        for k in [x for x in C if x in __import__('os').environ.get('ONLY','').split(',')] or C:
            f=pathlib.Path(f"/home/claude/gen/_c.html"); f.write_text(f"<!doctype html><meta charset=utf-8><style>{FONT}</style>{cover_html(k)}")
            await pg.goto(f.as_uri()); await pg.wait_for_timeout(200)
            await pg.screenshot(path=f"out/cover_{k}.png")
            im=Image.open(f"out/cover_{k}.png").convert("RGB"); im.resize((800,1200),Image.LANCZOS).save(W/f"cover-{k}.webp","WEBP",quality=84,method=6)
            # libro 3D
            buf=io.BytesIO(); im.resize((640,960),Image.LANCZOS).save(buf,"JPEG",quality=90); src="data:image/jpeg;base64,"+base64.b64encode(buf.getvalue()).decode()
            pg2=await b.new_page(viewport={"width":980,"height":1180})
            f.write_text(f"<!doctype html><meta charset=utf-8><style>{FONT}</style>{book_html(src, 40 if k.startswith('club-') or k in ('parabolas','oraciones','audio') else 70)}")
            await pg2.goto(f.as_uri()); await pg2.wait_for_timeout(200)
            await pg2.screenshot(path=f"out/book_{k}.png",omit_background=True); await pg2.close()
            bk=Image.open(f"out/book_{k}.png"); bb=bk.getchannel("A").point(lambda v:255 if v>6 else 0).getbbox(); bk=bk.crop((bb[0]-20,bb[1]-20,bb[2]+20,bb[3]+20))
            bk.thumbnail((700,900)); bk.save(W/f"book-{k}.webp","WEBP",quality=84,method=6); print(k, bk.size)
        await b.close()
asyncio.run(main())
