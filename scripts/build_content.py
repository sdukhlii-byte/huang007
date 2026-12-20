"""Une los archivos fuente del plan (content/_src) en content/plan_base.json y valida todo el contenido.
Uso: python scripts/build_content.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "content" / "_src"
OUT = ROOT / "content"

DAY_FIELDS = ["d", "etapa", "titulo", "lectura", "extra", "clave", "contexto", "explicacion", "aplicacion", "pregunta", "oracion"]
SPECS = {
    "parabolas.json": (["titulo", "ref", "resumen", "significado", "aplicacion"], 40),
    "oraciones.json": (["n", "mes", "tema_mes", "ref", "texto"], 365),
    "estudios.json": (["titulo", "ref", "objetivo", "rompehielo", "puntos", "preguntas", "aplicacion", "oracion"], 52),
    "historias_ninos.json": (["titulo", "ref", "historia", "pregunta", "actividad", "memorizar"], 100),
}


def fail(msg):
    print("ERROR:", msg)
    sys.exit(1)


def build_plan():
    days = []
    for f in sorted(SRC.glob("plan_0*.json")):
        days += json.loads(f.read_text(encoding="utf-8"))
    days.sort(key=lambda d: d["d"])
    if [d["d"] for d in days] != list(range(1, 91)):
        fail("El plan debe tener los días 1 a 90 sin huecos")
    for d in days:
        missing = [k for k in DAY_FIELDS if not d.get(k)]
        if missing:
            fail(f"Día {d['d']}: faltan {missing}")
    meta = json.loads((SRC / "plan_meta.json").read_text(encoding="utf-8"))
    out = {"intro": meta["intro"], "days": days}
    (OUT / "plan_base.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    ov = json.loads((OUT / "plan_catolico_overrides.json").read_text(encoding="utf-8"))["days"]
    for k, v in ov.items():
        if not 1 <= int(k) <= 90:
            fail(f"Override católico fuera de rango: {k}")
        bad = [f for f in v if f not in DAY_FIELDS]
        if bad:
            fail(f"Override {k}: campos desconocidos {bad}")
    words = sum(len(" ".join(str(d[k]) for k in DAY_FIELDS[5:]).split()) for d in days)
    print(f"plan_base.json: 90 días, ~{words} palabras; {len(ov)} reemplazos católicos")


def build_oraciones():
    items, cur = [], None
    for f in sorted(SRC.glob("oraciones_*.txt")):
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith("## "):
                cur = line[3:].split("|")
                continue
            ref, texto = line.split("|", 1)
            items.append({"n": len(items) + 1, "mes": cur[0], "tema_mes": cur[1], "ref": ref.strip(), "texto": texto.strip()})
    if items:
        (OUT / "oraciones.json").write_text(json.dumps({"items": items}, ensure_ascii=False, indent=1), encoding="utf-8")


def _blocks(pattern):
    """Formato de bloques: '### Título|Ref' y líneas 'X: valor' (listas separadas por ' || ')."""
    out = []
    for f in sorted(SRC.glob(pattern)):
        cur = None
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith("### "):
                titulo, ref = line[4:].split("|", 1)
                cur = {"titulo": titulo.strip(), "ref": ref.strip()}
                out.append(cur)
                continue
            key, _, val = line.partition(":")
            cur[key.strip()] = val.strip()
    return out


def build_estudios():
    keys = {"O": "objetivo", "R": "rompehielo", "P": "puntos", "Q": "preguntas", "A": "aplicacion", "G": "oracion"}
    items = []
    for b in _blocks("estudios_*.txt"):
        it = {"titulo": b["titulo"], "ref": b["ref"]}
        for k, name in keys.items():
            v = b.get(k, "")
            it[name] = [x.strip() for x in v.split("||")] if k in "PQ" else v
        items.append(it)
    if items:
        (OUT / "estudios.json").write_text(json.dumps({"items": items}, ensure_ascii=False, indent=1), encoding="utf-8")


def build_historias():
    keys = {"H": "historia", "Q": "pregunta", "A": "actividad", "M": "memorizar"}
    items = [{"titulo": b["titulo"], "ref": b["ref"], **{v: b.get(k, "") for k, v in keys.items()}}
             for b in _blocks("historias_*.txt")]
    if items:
        (OUT / "historias_ninos.json").write_text(json.dumps({"items": items}, ensure_ascii=False, indent=1), encoding="utf-8")


def check_products():
    for name, (fields, expected) in SPECS.items():
        path = OUT / name
        if not path.exists():
            print(f"(falta {name})")
            continue
        items = json.loads(path.read_text(encoding="utf-8"))["items"]
        if len(items) != expected:
            fail(f"{name}: {len(items)} elementos, se esperaban {expected}")
        for i, it in enumerate(items, 1):
            missing = [k for k in fields if not it.get(k)]
            if missing:
                fail(f"{name} #{i}: faltan {missing}")
        titles = [it.get("titulo") or it.get("texto") for it in items]
        dup = {t for t in titles if titles.count(t) > 1}
        if dup:
            fail(f"{name}: duplicados {list(dup)[:3]}")
        print(f"{name}: {len(items)} OK")


if __name__ == "__main__":
    build_plan()
    build_oraciones()
    build_estudios()
    build_historias()
    check_products()
