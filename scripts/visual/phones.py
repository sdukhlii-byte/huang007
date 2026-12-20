from render import render
import base64
def b64(p): return "data:image/png;base64,"+base64.b64encode(open(p,"rb").read()).decode()
def phone(img, tilt=0):
    return f"""<div style="width:500px;height:980px;display:flex;align-items:center;justify-content:center">
<div style="width:390px;height:820px;border-radius:58px;background:#1c1b1f;padding:13px;box-shadow:0 22px 40px rgba(40,25,5,.22),0 6px 14px rgba(40,25,5,.14),inset 0 0 0 2px #3a3940;transform:rotate({tilt}deg);position:relative">
<div style="width:100%;height:100%;border-radius:46px;overflow:hidden;background:#fbf8f3;display:flex;flex-direction:column">
<div style="height:50px;flex:none;display:flex;justify-content:space-between;align-items:center;padding:6px 30px 0;font:600 15px Inter;color:#23222a"><span>9:41</span><svg width="62" height="14" viewBox="0 0 62 14"><g fill="#23222a"><rect x="0" y="9" width="3" height="4" rx="1"/><rect x="5" y="6" width="3" height="7" rx="1"/><rect x="10" y="3" width="3" height="10" rx="1"/><rect x="15" y="0" width="3" height="13" rx="1"/></g><path d="M24 5.5a9 9 0 0 1 12 0M26.5 8.3a5 5 0 0 1 7 0" stroke="#23222a" stroke-width="1.8" fill="none" stroke-linecap="round"/><circle cx="30" cy="11" r="1.5" fill="#23222a"/><rect x="40" y="1.5" width="19" height="10" rx="3" fill="none" stroke="#23222a" stroke-opacity=".5"/><rect x="42" y="3.5" width="13" height="6" rx="1.5" fill="#23222a"/><rect x="60" y="5" width="1.6" height="3.5" rx=".8" fill="#23222a" fill-opacity=".5"/></svg></div>
<div style="flex:1;background:url({b64(img)}) top center/100% auto no-repeat"></div></div>
<div style="position:absolute;top:24px;left:50%;transform:translateX(-50%);width:110px;height:30px;border-radius:20px;background:#0d0d10"></div></div></div>"""
jobs=[]
for k in ["s_dia1","s_miplan","s_club","s_kit","s_ninos","s_parab","s_orac","s_audio"]:
    jobs.append(("phone-"+k[2:], phone(f"/home/claude/viz/{k}.png"), 500, 980, True, 82))
render(jobs)
