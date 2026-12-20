"""Rellena el texto de los versículos clave del plan a partir de una Biblia en JSON que tú aportes,
y lo guarda en content/versiculos_<canon>.json (la app lo muestra si existe).

Usa SOLO traducciones de dominio público o con licencia para uso comercial, por ejemplo
Reina-Valera 1909 (dominio público). La Reina-Valera 1960 y las Biblias católicas modernas tienen
derechos de autor: para citarlas en un producto de pago necesitas permiso de quien los tiene.

Formato esperado del JSON:  {"Génesis": {"1": {"1": "En el principio…", "2": "…"}}, …}
Uso: python scripts/fill_verses.py biblia_rv1909.json evangelico
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from services import content  # noqa: E402

# "Génesis 1:27", "Salmo 51 (50), 12", "Lamentaciones 3:22", "1 Samuel 24:13", "Romanos 8:38-39"
REF = re.compile(r"^(?P<book>\d?\s?[A-Za-zÁÉÍÓÚÑáéíóúñü ]+?)\s+(?P<ch>\d+)(?:\s*\(\d+\))?(?:[:,]\s*(?P<v1>\d+)(?:-(?P<v2>\d+))?)$")
ALIASES = {"Salmo": "Salmos", "Eclesiástico": "Eclesiástico", "Sirácida": "Eclesiástico"}


def lookup(bible, ref):
    m = REF.match(ref.strip())
    if not m:
        return None
    book = ALIASES.get(m["book"].strip(), m["book"].strip())
    ch = bible.get(book, {}).get(m["ch"])
    if not ch or not m["v1"]:
        return None
    v1, v2 = int(m["v1"]), int(m["v2"] or m["v1"])
    verses = [ch.get(str(v)) for v in range(v1, v2 + 1)]
    return " ".join(v for v in verses if v) or None


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    bible = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    canon = sys.argv[2]
    content.plan.cache_clear()
    out, missing = {}, []
    for d in content.plan(canon):
        text = lookup(bible, d["clave"])
        if text:
            out[d["clave"]] = text
        else:
            missing.append(d["clave"])
    path = ROOT / "content" / f"versiculos_{canon}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(out)} versículos guardados en {path.name}")
    if missing:
        print("Sin encontrar (revisa nombres de libros o numeración):", ", ".join(missing))


if __name__ == "__main__":
    main()
