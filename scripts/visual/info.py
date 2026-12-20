from render import render
ERA={"o":("#8a5a2b","Orígenes y patriarcas"),"e":("#c0873f","Éxodo y conquista"),"r":("#5d7a4f","Reyes"),"p":("#4f6d8a","Profetas, exilio y regreso"),"j":("#9b4b3f","Jesús"),"i":("#6b5a8a","Iglesia y final")}
canon=[("Génesis","o"),("Éxodo","e"),("Josué","e"),("1 Samuel","r"),("2 Reyes","r"),("Esdras","p"),("Job","o"),("Salmos","r"),("Proverbios","r"),("Isaías","p"),("Jeremías","p"),("Daniel","p"),("Hageo","p"),("Mateo","j"),("Hechos","i"),("Romanos","i"),("Apocalipsis","i")]
order="oerpji"
N=dict(canon)
plan=[(n,N[n]) for n in ["Génesis","Job","Éxodo","Josué","1 Samuel","Salmos","Proverbios","2 Reyes","Isaías","Jeremías","Daniel","Esdras","Hageo","Mateo","Hechos","Romanos","Apocalipsis"]]
# en el plan Job va justo después de Génesis
def chips(lst):
    return "".join(f'<span style="display:inline-block;margin:3px 2px;padding:6px 10px;border-radius:999px;background:{ERA[e][0]};color:#fff;font:600 14px Inter">{n}</span>' for n,e in lst)
legend="".join(f'<span style="display:inline-flex;align-items:center;margin:3px 7px;font:500 12.5px Inter;color:#4a4950"><i style="width:12px;height:12px;border-radius:50%;background:{c};margin-right:7px;display:inline-block"></i>{t}</span>' for c,t in ERA.values())
html=f'''<div style="width:420px;background:#fbf8f3;padding:26px 18px 20px;border-radius:20px;font-family:Inter">
<div style="font:700 12px Inter;letter-spacing:.12em;color:#b8782f;text-transform:uppercase">Por qué te pierdes</div>
<div style="font:700 26px/1.15 Lora;margin:6px 0 16px;color:#23222a">La Biblia no está escrita en orden cronológico</div>
<div style="background:#fff;border:1px solid #e8e2d8;border-radius:16px;padding:14px 10px 12px">
<div style="font:700 15px Inter;color:#b33a2c;margin:0 4px 6px">✕ Así está en tu Biblia</div>
<div>{chips(canon)}</div>
<div style="font:400 13px/1.4 Inter;color:#6b6a73;margin:8px 4px 0">Los colores saltan: Job vivió en tiempos de Abraham, los Salmos son de la época de David y Esdras cuenta el regreso del exilio.</div></div>
<div style="text-align:center;font:700 22px Inter;color:#b8782f;margin:4px 0">↓</div>
<div style="background:#fff;border:2px solid #2f7a4a;border-radius:16px;padding:14px 10px 12px">
<div style="font:700 15px Inter;color:#2f7a4a;margin:0 4px 6px">✓ Así la recorres en tu plan</div>
<div>{chips(plan)}</div>
<div style="font:400 13px/1.4 Inter;color:#6b6a73;margin:8px 4px 0">Una sola historia, de la Creación al Apocalipsis. Un paso cada día.</div></div>
<div style="text-align:center;margin-top:12px">{legend}</div></div>'''
seal='''<div style="width:300px;height:300px;display:flex;align-items:center;justify-content:center">
<svg width="280" height="280" viewBox="0 0 280 280"><defs><path id="c" d="M140,140 m-102,0 a102,102 0 1,1 204,0 a102,102 0 1,1 -204,0"/>
<path id="d" d="M40,140 a100,100 0 0,0 200,0"/><radialGradient id="g" cx="50%" cy="40%"><stop offset="0" stop-color="#3d9461"/><stop offset="1" stop-color="#245e39"/></radialGradient></defs>
<g>'''+"".join(f'<circle cx="{140+128*__import__("math").cos(i*0.2244)}" cy="{140+128*__import__("math").sin(i*0.2244)}" r="13" fill="#2f7a4a"/>' for i in range(28))+'''</g>
<circle cx="140" cy="140" r="128" fill="url(#g)"/><circle cx="140" cy="140" r="116" fill="none" stroke="#e9d8a6" stroke-width="2"/>
<circle cx="140" cy="140" r="84" fill="none" stroke="#e9d8a6" stroke-width="1.5" stroke-dasharray="3 5"/>
<text font-family="Inter" font-weight="700" font-size="17" letter-spacing="3" fill="#f4e7c3"><textPath href="#c" startOffset="25%" text-anchor="middle">GARANTÍA TOTAL</textPath></text><text font-family="Inter" font-weight="700" font-size="15" letter-spacing="3" fill="#f4e7c3"><textPath href="#d" startOffset="50%" text-anchor="middle">SIN PREGUNTAS</textPath></text>
<text x="140" y="150" text-anchor="middle" font-family="Lora" font-weight="700" font-size="74" fill="#fff">30</text>
<text x="140" y="180" text-anchor="middle" font-family="Inter" font-weight="700" font-size="20" letter-spacing="4" fill="#f4e7c3">DÍAS</text>
<text x="140" y="206" text-anchor="middle" font-size="15" fill="#f4e7c3">★ ★ ★</text></svg></div>'''
render([("infografia-orden",html,420,0,True,84),("sello-garantia",seal,300,300,True,85)])
