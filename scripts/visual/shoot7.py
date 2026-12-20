import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        pg=await b.new_page(viewport={"width":390,"height":844},device_scale_factor=2)
        errs=[]; pg.on("pageerror",lambda e: errs.append(str(e)))
        await pg.goto("http://127.0.0.1:5077/quiz"); await pg.wait_for_timeout(700)
        n=0
        for step in range(40):
            h=await pg.evaluate("(document.querySelector('#screens h1')||{}).textContent||''")
            if await pg.evaluate("!!document.getElementById('email')"):
                await pg.screenshot(path=f"s7_{n}.png"); break
            if step in (0,1,4,8,10,11) or 'perfil' in h:
                await pg.wait_for_timeout(350); await pg.screenshot(path=f"s7_{n}.png"); n+=1
            if await pg.evaluate("!!document.querySelector('#commit .opt')"):
                await pg.evaluate("document.querySelector('#commit .opt').click()"); await pg.wait_for_timeout(2500); continue
            st=await pg.evaluate("(()=>({next:!!document.getElementById('next'),multi:!!document.querySelector('.opts.multi')}))()")
            if st['multi']: await pg.evaluate("(()=>{const o=document.querySelectorAll('#screens .opt');o[0].click();o[2].click()})()"); await pg.wait_for_timeout(300); await pg.screenshot(path=f"s7_m.png"); await pg.evaluate("document.getElementById('next').click()")
            elif st['next']: await pg.evaluate("document.getElementById('next').click()")
            else: await pg.evaluate("(()=>{const o=document.querySelectorAll('#screens .opt');if(o.length)o[Math.min(1,o.length-1)].click()})()")
            await pg.wait_for_timeout(500)
        print(n, errs); await b.close()
asyncio.run(main())
