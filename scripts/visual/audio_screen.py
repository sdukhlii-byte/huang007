import asyncio
from playwright.async_api import async_playwright
html='''<!doctype html><meta charset=utf-8><style>@font-face{font-family:Lora;src:url(file:///usr/share/fonts/truetype/google-fonts/Lora-Variable.ttf)}
body{margin:0;background:#fbf8f3;font-family:Inter;color:#23222a;width:390px}
.h{text-align:center;color:#7a4a1f;font-weight:700;font-size:20px;padding:22px 0 8px}
.lbl{font:700 12px Inter;letter-spacing:.1em;color:#7a4a1f;text-transform:uppercase}
.card{margin:16px 18px;background:#fff;border:1px solid #e8e2d8;border-radius:22px;padding:22px;box-shadow:0 6px 24px rgba(40,30,10,.08)}
.art{height:210px;border-radius:16px;background:linear-gradient(160deg,#8a5a2b,#c0873f 60%,#e9c98f);display:flex;align-items:flex-end;padding:18px;color:#fff;font:700 28px/1.1 Lora;position:relative;overflow:hidden}
.art:after{content:"";position:absolute;right:-30px;top:-30px;width:180px;height:180px;border-radius:50%;background:rgba(255,255,255,.12)}
.bar{height:5px;background:#eee6da;border-radius:3px;margin:22px 0 6px;position:relative}.bar i{position:absolute;left:0;top:0;bottom:0;width:38%;background:#7a4a1f;border-radius:3px}
.bar b{position:absolute;left:38%;top:50%;width:14px;height:14px;margin:-7px;border-radius:50%;background:#7a4a1f}
.t{display:flex;justify-content:space-between;font-size:13px;color:#6b6a73}
.ctl{display:flex;justify-content:center;align-items:center;gap:34px;margin-top:14px;font-size:24px;color:#23222a}
.play{width:68px;height:68px;border-radius:50%;background:#7a4a1f;display:flex;align-items:center;justify-content:center}
.row{display:flex;justify-content:space-between;align-items:center;padding:13px 0;border-bottom:1px solid #eee6da;font-size:15px}
.row span{color:#6b6a73;font-size:13px}</style>
<div class=h>Biblia Clara</div>
<div style="padding:4px 18px 0"><div class=lbl>Tu plan en audio</div></div>
<div class=card><div class=art>Día 1<br>La Creación</div>
<div style="margin-top:16px;font:600 17px Inter">Génesis 1:1–2:3</div><div style="color:#6b6a73;font-size:14px;margin-top:2px">Contexto · Versículo clave · Oración</div>
<div class=bar><i></i><b></b></div><div class=t><span>0:34</span><span>1:32</span></div>
<div class=ctl><span>↺</span><div class=play><svg width="26" height="26" viewBox="0 0 24 24"><rect x="5" y="4" width="5" height="16" rx="1.5" fill="#fff"/><rect x="14" y="4" width="5" height="16" rx="1.5" fill="#fff"/></svg></div><span>↻</span></div></div>
<div style="margin:0 18px"><div class=lbl style="margin:10px 0 4px">Siguientes</div>
<div class=row>Día 2 · El Edén y la caída<span>▶</span></div><div class=row>Día 3 · Caín y Abel<span>▶</span></div><div class=row>Día 4 · Noé construye el arca<span>▶</span></div></div>'''
async def m():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        pg=await b.new_page(viewport={"width":390,"height":844},device_scale_factor=2)
        open("_audio.html","w").write(html); await pg.goto("file:///home/claude/viz/_audio.html"); await pg.wait_for_timeout(200)
        await pg.screenshot(path="s_audio.png"); await b.close()
asyncio.run(m())
