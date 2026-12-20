"""Generación de PDF de cada producto (fpdf2 + DejaVu para acentos y signos españoles)."""
import logging
import os
import tempfile
from pathlib import Path

from fpdf import FPDF

import config
from services import content

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "fonts"
CACHE = Path(os.environ.get("PDF_CACHE_DIR", Path(tempfile.gettempdir()) / "biblia_pdfs"))
AUDIO_DIR = ROOT / "static" / "audio"
logging.getLogger("fontTools").setLevel(logging.WARNING)

INK = (34, 34, 40)
ACCENT = (122, 74, 31)
MUTED = (110, 110, 118)


class Doc(FPDF):
    def __init__(self, title):
        super().__init__(format="A4")
        self.doc_title = title
        self.add_font("dv", "", str(FONTS / "DejaVuSans.ttf"))
        self.add_font("dv", "B", str(FONTS / "DejaVuSans-Bold.ttf"))
        self.add_font("dv", "I", str(FONTS / "DejaVuSans-Oblique.ttf"))
        self.set_auto_page_break(True, margin=18)
        self.set_margins(20, 18, 20)

    skip_pages = 1

    def header(self):
        if self.page_no() <= self.skip_pages:
            return
        self.set_font("dv", "", 8)
        self.set_text_color(*MUTED)
        self.cell(0, 6, f"{config.BRAND} · {self.doc_title}", align="R")
        self.ln(10)

    def footer(self):
        if self.page_no() <= self.skip_pages:
            return
        self.set_y(-14)
        self.set_font("dv", "", 8)
        self.set_text_color(*MUTED)
        self.cell(0, 6, str(self.page_no()), align="C")

    def cover(self, subtitle, note=""):
        self.add_page()
        self.ln(60)
        self.set_text_color(*ACCENT)
        self.set_font("dv", "B", 11)
        self.cell(0, 8, config.BRAND.upper(), align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(4)
        self.set_text_color(*INK)
        self.set_font("dv", "B", 24)
        self.multi_cell(0, 11, self.doc_title, align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(4)
        self.set_font("dv", "", 12)
        self.set_text_color(*MUTED)
        self.multi_cell(0, 7, subtitle, align="C", new_x="LMARGIN", new_y="NEXT")
        if note:
            self.ln(30)
            self.set_font("dv", "I", 9)
            self.multi_cell(0, 5, note, align="C", new_x="LMARGIN", new_y="NEXT")

    def h1(self, text):
        self.set_font("dv", "B", 16)
        self.set_text_color(*INK)
        self.multi_cell(0, 8, text, new_x="LMARGIN", new_y="NEXT")
        self.ln(1)

    def label(self, text):
        self.set_font("dv", "B", 9)
        self.set_text_color(*ACCENT)
        self.cell(0, 6, text.upper(), new_x="LMARGIN", new_y="NEXT")

    def para(self, text, italic=False, size=11):
        self.set_font("dv", "I" if italic else "", size)
        self.set_text_color(*INK)
        self.multi_cell(0, 6, text, new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

    def bullets(self, items):
        self.set_font("dv", "", 11)
        self.set_text_color(*INK)
        for it in items:
            self.multi_cell(0, 6, f"•  {it}", new_x="LMARGIN", new_y="NEXT")
        self.ln(2)


def _plan(pdf, canon, limit=90):
    intro = content.intro(canon)
    pdf.cover("Toda la historia de la Biblia, en orden, en 90 días",
              "Lee cada día la lectura indicada en tu Biblia. "
              + ("Traducción sugerida: una Biblia católica aprobada (73 libros)." if canon == "catolico"
                 else "Traducción sugerida: Reina-Valera 1960."))
    pdf.add_page()
    pdf.h1(intro["titulo"])
    for p in intro["parrafos"]:
        pdf.para(p)
    for d in content.plan(canon)[:limit]:
        pdf.add_page()
        pdf.label(f"Día {d['d']} de 90 · {d['etapa']}")
        pdf.h1(d["titulo"])
        pdf.para(f"Lectura: {d['lectura']}" + (f"   ·   Ampliada: {d['extra']}" if d.get("extra") else ""))
        pdf.label("Contexto")
        pdf.para(d["contexto"])
        pdf.label(f"Versículo clave · {d['clave']}")
        if d.get("clave_texto"):
            pdf.para(d["clave_texto"], italic=True)
        else:
            pdf.para("Búscalo en tu Biblia y subráyalo.", italic=True, size=10)
        pdf.label("Qué significa")
        pdf.para(d["explicacion"])
        pdf.label("Para tu vida hoy")
        pdf.para(d["aplicacion"])
        pdf.label("Pregunta para pensar")
        pdf.para(d["pregunta"], italic=True)
        pdf.label("Oración")
        pdf.para(d["oracion"], italic=True)


def _parabolas(pdf, items):
    pdf.cover("Qué quiso decir Jesús en cada una de sus parábolas")
    for i, it in enumerate(items, 1):
        pdf.add_page() if i % 2 == 1 else pdf.ln(6)
        pdf.label(f"Parábola {i} · {it['ref']}")
        pdf.h1(it["titulo"])
        pdf.para(it["resumen"])
        pdf.label("Qué significa")
        pdf.para(it["significado"])
        pdf.label("Para tu vida")
        pdf.para(it["aplicacion"])


def _oraciones(pdf, items):
    pdf.cover("Una oración breve para cada día del año",
              "Los Salmos se citan con la numeración de las Biblias evangélicas; en algunas Biblias católicas "
              "el número del salmo es uno menos (por ejemplo, Salmo 23 = Salmo 22).")
    month = None
    for it in items:
        if it["mes"] != month:
            month = it["mes"]
            pdf.add_page()
            pdf.h1(f"{month}: {it['tema_mes']}")
        pdf.label(f"Día {it['n']} · {it['ref']}")
        pdf.para(it["texto"], italic=True)


def _estudios(pdf, items, title):
    pdf.cover("Estudios listos para tu grupo, célula o familia",
              "Cada estudio dura 45–60 minutos: rompehielos, lectura, enseñanza, preguntas y oración.")
    for i, it in enumerate(items, 1):
        pdf.add_page()
        pdf.label(f"Estudio {i} · {it['ref']}")
        pdf.h1(it["titulo"])
        pdf.label("Objetivo")
        pdf.para(it["objetivo"])
        pdf.label("Para romper el hielo")
        pdf.para(it["rompehielo"])
        pdf.label("Enseñanza")
        pdf.bullets(it["puntos"])
        pdf.label("Preguntas para el grupo")
        pdf.bullets(it["preguntas"])
        pdf.label("Aplicación")
        pdf.para(it["aplicacion"])
        pdf.label("Oración final")
        pdf.para(it["oracion"], italic=True)


def _historias(pdf, items):
    pdf.cover("Historias de la Biblia para leer con tus hijos",
              "Para niños de 4 a 10 años. Lean la historia en voz alta y después hagan juntos la actividad.")
    for i, it in enumerate(items, 1):
        pdf.add_page() if i % 2 == 1 else pdf.ln(6)
        pdf.label(f"Historia {i} · {it['ref']}")
        pdf.h1(it["titulo"])
        pdf.para(it["historia"], size=12)
        pdf.label("Pregunta")
        pdf.para(it["pregunta"])
        pdf.label("Actividad")
        pdf.para(it["actividad"])
        pdf.label("Versículo para memorizar")
        pdf.para(it["memorizar"], italic=True)


def build(key, canon="evangelico"):
    """Genera (o reutiliza) el PDF del producto y devuelve la ruta."""
    CACHE.mkdir(parents=True, exist_ok=True)
    name = config.PRODUCTS[key]["name"]
    suffix = f"-{canon}" if key in ("plan90", "plan30") else ""
    path = CACHE / f"{key}{suffix}-v2.pdf"
    if path.exists():
        return path
    pdf = Doc(name)
    art = ROOT / "static" / "img" / "pdf-covers" / f"{key}.jpg"
    if art.exists():
        # portada ilustrada a página completa; la portada de texto queda como página 2
        pdf.skip_pages = 2
        pdf.add_page()
        pdf.image(str(art), x=0, y=-8.5, w=210)
    if key == "plan90":
        _plan(pdf, canon)
    elif key == "plan30":
        _plan(pdf, canon, limit=config.DOWNSELL_DAYS)
    elif key == "parabolas":
        _parabolas(pdf, content.parabolas())
    elif key == "oraciones":
        _oraciones(pdf, content.oraciones())
    elif key in ("kit_lider", "kit_lider_lite"):
        _estudios(pdf, content.product_items(key), name)
    elif key in ("ninos", "ninos_lite"):
        _historias(pdf, content.product_items(key))
    else:
        raise KeyError(key)
    tmp = path.with_suffix(".tmp")
    pdf.output(str(tmp))
    tmp.replace(path)
    return path


def audio_files(canon):
    """Audios del plan: desde AUDIO_BASE_URL (CDN, recomendado) o desde static/audio/<canon>."""
    base = os.environ.get("AUDIO_BASE_URL", "").rstrip("/")
    if base:
        return {n: f"{base}/{canon}/dia-{n:02d}.mp3" for n in range(1, 91)}
    folder = AUDIO_DIR / canon
    if not folder.exists():
        return {}
    return {int(p.stem.split("-")[-1]): f"/static/audio/{canon}/{p.name}"
            for p in sorted(folder.glob("dia-*.mp3"))}
