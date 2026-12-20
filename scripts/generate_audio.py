"""Genera los 90 audios del plan (por canon) con un servicio de texto a voz y los guarda en
audio_out/<canon>/dia-XX.mp3. Súbelos después a un almacenamiento (Cloudflare R2, S3, Bunny…) y pon
AUDIO_BASE_URL=https://tu-cdn/audio en Railway: la app enlazará <AUDIO_BASE_URL>/<canon>/dia-XX.mp3.

Proveedor por defecto: OpenAI TTS (necesita OPENAI_API_KEY). Para ElevenLabs u otro, cambia tts().
Uso:  OPENAI_API_KEY=... python scripts/generate_audio.py evangelico [--desde 1 --hasta 90]
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from services import content  # noqa: E402

OUT = ROOT / "audio_out"


REF = re.compile(r"(\d+):(\d+)(?:\s*[-–]\s*(?:(\d+):)?(\d+))?")


def spoken_refs(text):
    """'Génesis 1:1–2:3' -> 'Génesis, capítulo 1, versículo 1, al capítulo 2, versículo 3' para que la voz lo lea bien."""
    def rep(m):
        c1, v1, c2, v2 = m.groups()
        if not v2:
            return f"capítulo {c1}, versículo {v1}"
        if c2 and c2 != c1:
            return f"capítulo {c1}, versículo {v1}, al capítulo {c2}, versículo {v2}"
        return f"capítulo {c1}, versículos del {v1} al {v2}"
    text = REF.sub(rep, text)
    text = re.sub(r"\s*\((\d+)\),\s*(\d+)", r", versículo \2", text)  # 'Salmo 51 (50), 12'
    text = re.sub(r"\s*\(\s*(capítulo [^)]*)\)", r", en el \1", text)  # '(3:15)' dentro de una frase
    return text


def script_for(d):
    parts = [
        f"Día {d['d']}. {d['titulo']}.",
        f"Hoy lee {spoken_refs(d['lectura'])}.",
        f"Un poco de contexto. {d['contexto']}",
    ]
    if d.get("clave_texto"):
        parts.append(f"El versículo clave, {spoken_refs(d['clave'])}, dice: {d['clave_texto']}")
    parts += [
        f"¿Qué significa? {spoken_refs(d['explicacion'])}",
        f"Para tu vida hoy. {d['aplicacion']}",
        f"Una pregunta para pensar. {d['pregunta']}",
        f"Oremos. {d['oracion']}",
    ]
    return "\n\n".join(parts)


def tts(text, path):
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise SystemExit("Falta OPENAI_API_KEY")
    r = requests.post("https://api.openai.com/v1/audio/speech", timeout=120,
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": os.environ.get("TTS_MODEL", "gpt-4o-mini-tts"),
                            "voice": os.environ.get("TTS_VOICE", "alloy"),
                            "input": text, "response_format": "mp3",
                            "instructions": "Habla en español latinoamericano neutro, con voz cálida y pausada."})
    if r.status_code >= 400:
        raise SystemExit(f"TTS error {r.status_code}: {r.text[:300]}")
    path.write_bytes(r.content)


def normalize(path):
    """Sube el volumen a -16 LUFS (estándar de podcasts para celular). Necesita ffmpeg; sin él, no toca nada."""
    ff = shutil.which("ffmpeg")
    if not ff:
        return False
    tmp = path.with_suffix(".norm.mp3")
    r = subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(path), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                        "-ar", "44100", "-b:a", "96k", "-ac", "1", str(tmp)])
    if r.returncode == 0:
        tmp.replace(path)
        return True
    tmp.unlink(missing_ok=True)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("canon", choices=["evangelico", "catolico"])
    ap.add_argument("--desde", type=int, default=1)
    ap.add_argument("--hasta", type=int, default=90)
    ap.add_argument("--solo-texto", action="store_true", help="Guarda los guiones .txt sin llamar al TTS")
    ap.add_argument("--normalizar", action="store_true", help="Solo normaliza el volumen de los mp3 ya generados")
    a = ap.parse_args()
    folder = OUT / a.canon
    folder.mkdir(parents=True, exist_ok=True)
    if not shutil.which("ffmpeg"):
        print("Aviso: sin ffmpeg el volumen queda bajo (-28 LUFS). En Mac: brew install ffmpeg")
    if a.normalizar:
        for mp3 in sorted(folder.glob("dia-*.mp3")):
            print("normalizado" if normalize(mp3) else "sin cambios", mp3.name)
        return
    for d in content.plan(a.canon)[a.desde - 1:a.hasta]:
        text = script_for(d)
        (folder / f"dia-{d['d']:02d}.txt").write_text(text, encoding="utf-8")
        if not a.solo_texto:
            mp3 = folder / f"dia-{d['d']:02d}.mp3"
            if not mp3.exists():
                tts(text, mp3)
                normalize(mp3)
                print("ok", mp3.name)


if __name__ == "__main__":
    main()
