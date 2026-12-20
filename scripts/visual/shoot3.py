import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        pg=await b.new_page(viewport={"width":390,"height":844})
        await pg.goto("http://127.0.0.1:5077/quiz"); await pg.wait_for_timeout(500)
        for i in range(9):
            await pg.evaluate("(()=>{const o=[...document.querySelectorAll('#screens .opt')];if(o.length)o[1].click()})()"); await pg.wait_for_timeout(450)
        await pg.wait_for_timeout(800); await pg.screenshot(path="q_info.png")
        await b.close()
asyncio.run(main())
