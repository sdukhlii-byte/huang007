import os, sys, json
os.environ.update({"DATABASE_URL":"sqlite:////home/claude/viz/viz.db","PDF_CACHE_DIR":"/home/claude/viz/pdfs","BASE_URL":"http://127.0.0.1:5077",
 "WHOP_ACCOUNT_ID":"biz_x","WHOP_API_KEY":"k"})
for k in ["plan90","parabolas","oraciones","kit_lider","ninos","plan30","club","plan_resto","kit_lider_lite","ninos_lite","audio"]:
    os.environ[f"WHOP_PLAN_{k.upper()}"]="plan_"+k
sys.path.insert(0,"/home/claude/biblia-clara")
import app as A
from models import Lead, Session
c=A.app.test_client()
toks={}
for canon in ("evangelico","catolico"):
    r=c.post("/api/lead",json={"answers":{"tradicion":canon,"edad":"45-54","frecuencia":"rara","entiendes":"partes","barrera":"dificil","objetivo":"familia","q_libros":"66","q_cartas":"pablo","q_mar":"exodo","minutos":"10","compromiso":"si"},"email":f"{canon}@example.com"})
    lid=r.get_json()["lead_id"]; s=Session(); lead=s.get(Lead,lid)
    A.grant(lead,["plan90","parabolas","oraciones","kit_lider","ninos","audio","club"])
    s.commit(); toks[canon]=(lid,lead.access_token)
json.dump(toks,open("/home/claude/viz/toks.json","w"))
A.app.run(port=5077)
