"""Carga del contenido de los productos (JSON en /content) y armado del plan por canon."""
import json
from functools import lru_cache
from pathlib import Path

CONTENT_DIR = Path(__file__).resolve().parent.parent / "content"


@lru_cache(maxsize=None)
def _load(name):
    with open(CONTENT_DIR / name, encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=None)
def plan(canon="evangelico"):
    """90 días. El plan católico usa la base y aplica los reemplazos del canon católico."""
    days = [dict(d) for d in _load("plan_base.json")["days"]]
    if canon == "catolico":
        overrides = _load("plan_catolico_overrides.json")["days"]
        for d in days:
            ov = overrides.get(str(d["d"]))
            if ov:
                d.update(ov)
    verses = _verses(canon)
    for d in days:
        d["clave_texto"] = verses.get(d.get("clave", ""), "")
    return days


def _verses(canon):
    """Texto de los versículos clave si se cargó una traducción de dominio público
    (scripts/fill_verses.py). Si no existe, se muestra solo la referencia."""
    path = CONTENT_DIR / f"versiculos_{canon}.json"
    if path.exists():
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def day(canon, n):
    days = plan(canon)
    if 1 <= n <= len(days):
        return days[n - 1]
    return None


def intro(canon):
    return _load("plan_base.json")["intro"][canon]


def guia(canon):
    """Bonus: guía rápida «Cómo leer la Biblia sin perderte» (content/guia.json)."""
    import copy
    g = copy.deepcopy(_load("guia.json"))
    libros = "73" if canon == "catolico" else "66 (73 en la Biblia católica)"
    for sec in g["secciones"]:
        sec["parrafos"] = [p.replace("{libros}", libros) for p in sec.get("parrafos", [])]
    return g


def parabolas():
    return _load("parabolas.json")["items"]


def oraciones():
    return _load("oraciones.json")["items"]


def estudios():
    return _load("estudios.json")["items"]


def historias():
    return _load("historias_ninos.json")["items"]


LITE = {
    # Selección para las versiones "Esencial" (downsell)
    "kit_lider_lite": lambda: estudios()[::2],
    "ninos_lite": lambda: historias()[::2],
}


def product_items(key):
    return {
        "parabolas": parabolas,
        "oraciones": oraciones,
        "kit_lider": estudios,
        "ninos": historias,
        **LITE,
    }[key]()


def testimonios():
    """Testimonios REALES con permiso por escrito: content/testimonios.json -> [{"nombre","lugar","texto"}].
    Si el archivo no existe, la página no muestra el bloque."""
    path = CONTENT_DIR / "testimonios.json"
    if path.exists():
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return []


def club_months():
    """Planes mensuales del Club (content/club.json). Cada mes: {n, titulo, subtitulo, days[]}."""
    return _load("club.json")["months"]
