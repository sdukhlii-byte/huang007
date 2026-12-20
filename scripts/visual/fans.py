from render import render
from PIL import Image
import base64, io
def crop(p, frac=0.62):
    im=Image.open(p).convert("RGB"); w,h=im.size; im=im.crop((int(w*.08),int(h*.035),int(w*.92),int(h*.56)))
    b=io.BytesIO(); im.save(b,"JPEG",quality=88); return "data:image/jpeg;base64,"+base64.b64encode(b.getvalue()).decode(), im.size
def fan(pages):
    out=""; n=len(pages)
    for i,p in enumerate(pages):
        src,(w,h)=crop(p); ang=(i-(n-1)/2)*7; dx=(i-(n-1)/2)*120
        out+=f'<div style="position:absolute;left:50%;top:60px;width:330px;height:{int(330*h/w)}px;margin-left:-165px;transform:translateX({dx}px) rotate({ang}deg);transform-origin:50% 90%;background:#fff url({src}) top/100% auto no-repeat;border-radius:6px;box-shadow:0 18px 40px rgba(40,25,5,.22),0 2px 6px rgba(40,25,5,.12)"></div>'
    return f'<div style="position:relative;width:720px;height:480px">{out}</div>'
P="/home/claude/viz/pages/"
render([
 ("pdf-plan90", fan([P+"p90-04.png",P+"p90-05.png",P+"p90-03.png"]),720,480,True,80),
 ("pdf-kit", fan([P+"kit_lider-03.png",P+"kit_lider-04.png",P+"kit_lider-02.png"]),720,480,True,80),
 ("pdf-ninos", fan([P+"ninos-03.png",P+"ninos-04.png",P+"ninos-02.png"]),720,480,True,80),
 ("pdf-parabolas", fan([P+"parabolas-03.png",P+"parabolas-04.png",P+"parabolas-02.png"]),720,480,True,80),
 ("pdf-oraciones", fan([P+"oraciones-03.png",P+"oraciones-04.png",P+"oraciones-02.png"]),720,480,True,80),
])
