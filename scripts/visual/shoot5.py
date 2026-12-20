import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        pg=await b.new_page(viewport={"width":390,"height":844})
        errs=[]; pg.on("pageerror",lambda e: errs.append(str(e)))
        await pg.goto("http://127.0.0.1:5077/quiz"); await pg.wait_for_timeout(500)
        shots={}
        for step in range(40):
            st=await pg.evaluate("""(()=>{const h=document.querySelector('#screens h1');return {h:h?h.textContent:'',email:!!document.getElementById('email'),next:!!document.getElementById('next'),multi:!!document.querySelector('#next')&&!!document.querySelector('.opt'),commit:!!document.querySelector('#commit .opt')}})()""")
            key=st['h'][:40]
            if st['email']: await pg.screenshot(path="z_email.png"); break
            if 'perfil' in key or 'presente' in key or 'cambiara' in key or 'Estés' in key or 'difícil no' in key:
                await pg.wait_for_timeout(300); await pg.screenshot(path=f"z_{len(shots)}.png",full_page=True); shots[key]=1
            if st['commit']:
                await pg.evaluate("document.querySelector('#commit .opt').click()"); await pg.wait_for_timeout(2500); continue
            if st['multi']:
                await pg.evaluate("(()=>{const o=document.querySelectorAll('#screens .opt');o[0].click();o[2].click();document.getElementById('next').click()})()")
            elif st['next']:
                await pg.evaluate("document.getElementById('next').click()")
            else:
                ok=await pg.evaluate("(()=>{const o=document.querySelectorAll('#screens .opt');if(o.length){o[Math.min(1,o.length-1)].click();return true}return false})()")
                if not ok: await pg.wait_for_timeout(1500)
            await pg.wait_for_timeout(500)
        print(step, list(shots), errs)
        await b.close()
asyncio.run(main())
