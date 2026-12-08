"""Busqueda por voz en la PC: graba del microfono y lo pasa a texto SIN internet (Whisper).

La primera vez instala el reconocedor (faster-whisper + sounddevice) y descarga el modelo
(~150 MB). Despues todo pasa en la PC: la voz no se envia a ningun lado.
"""
import importlib
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

MODELO = "base"           # multilingue: entiende titulos en espanol, ingles, etc.
PAQUETES = ["faster-whisper", "sounddevice"]
FRECUENCIA = 16000         # lo que usa Whisper

_carpeta = None
_modelo = None
_bloqueo = threading.Lock()
estado = {"preparando": False, "mensaje": "", "error": ""}
_parar = threading.Event()


def configurar(cache_dir):
    global _carpeta
    _carpeta = Path(cache_dir) / "voz"


def _instalado():
    try:
        importlib.import_module("faster_whisper")
        importlib.import_module("sounddevice")
        return True
    except Exception:
        return False


def _modelo_listo():
    return _carpeta is not None and any(_carpeta.glob(f"models--*faster-whisper-{MODELO}/snapshots/*/model.bin"))


def info():
    return {"disponible": True, "listo": _instalado() and _modelo_listo(), **estado}


def preparar():
    """Instala lo que falte y descarga el modelo, en segundo plano."""
    if estado["preparando"]:
        return
    estado.update(preparando=True, error="", mensaje="Instalando el reconocedor de voz…")

    def trabajo():
        try:
            if not _instalado():
                python = sys.executable.replace("pythonw", "python")
                sin_ventana = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                r = subprocess.run([python, "-m", "pip", "install", "-q", *PAQUETES], capture_output=True, text=True,
                                   creationflags=sin_ventana)
                uv = Path(__file__).parent / ("uv.exe" if os.name == "nt" else "bin/uv")
                if r.returncode != 0 and uv.exists():   # sin pip: usa uv (viene con el instalador)
                    r = subprocess.run([str(uv), "pip", "install", "--link-mode", "copy", "--python", python, *PAQUETES],
                                       capture_output=True, text=True, creationflags=sin_ventana)
                if r.returncode != 0:
                    raise RuntimeError("no se pudo instalar: " + (r.stderr or r.stdout)[-300:])
                importlib.invalidate_caches()
            estado["mensaje"] = "Descargando el modelo de voz (~150 MB, solo esta vez)…"
            _cargar()
            estado["mensaje"] = "Listo"
        except Exception as ex:
            estado["error"] = str(ex)[:300]
        finally:
            estado["preparando"] = False

    threading.Thread(target=trabajo, daemon=True).start()


def _cargar():
    global _modelo
    with _bloqueo:
        if _modelo is None:
            from faster_whisper import WhisperModel
            _carpeta.mkdir(parents=True, exist_ok=True)
            os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
            os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
            os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
            _modelo = WhisperModel(MODELO, device="cpu", compute_type="int8", download_root=str(_carpeta))
    return _modelo


def parar():
    _parar.set()


def _grabar(max_seg=8.0, espera_seg=5.0, silencio_seg=1.2):
    """Graba hasta que la persona deja de hablar (o hasta max_seg). Devuelve el audio o None."""
    import numpy as np
    import sounddevice as sd

    bloque = int(FRECUENCIA * 0.1)
    partes, hablo, callado, ruido = [], False, 0.0, None
    inicio = time.time()
    _parar.clear()
    with sd.InputStream(samplerate=FRECUENCIA, channels=1, dtype="float32", blocksize=bloque) as ent:
        while not _parar.is_set():
            datos, _ = ent.read(bloque)
            datos = datos[:, 0].copy()
            partes.append(datos)
            nivel = float(np.sqrt(np.mean(datos ** 2)))
            if ruido is None:
                ruido = nivel
            ruido = min(ruido, nivel) if not hablo else ruido
            umbral = max(0.012, ruido * 3)
            if nivel > umbral:
                hablo, callado = True, 0.0
            elif hablo:
                callado += 0.1
            t = time.time() - inicio
            if (hablo and callado >= silencio_seg) or t >= max_seg or (not hablo and t >= espera_seg):
                break
    if _parar.is_set() or not hablo:
        return None
    return np.concatenate(partes)


def escuchar():
    """Graba la voz y devuelve el texto (sin internet)."""
    if not (_instalado() and _modelo_listo()):
        raise RuntimeError("falta preparar")
    _cargar()
    audio = _grabar()
    if audio is None:
        return ""
    return transcribir(audio)


def transcribir(audio):
    modelo = _cargar()
    # Con frases cortas Whisper adivina mal el idioma (hasta hebreo): solo elige entre espanol e ingles
    _, _, probs = modelo.detect_language(audio)
    p = dict(probs)
    idioma = "en" if p.get("en", 0) > p.get("es", 0) else "es"
    segmentos, _ = modelo.transcribe(audio, language=idioma, beam_size=5, vad_filter=False,
                                     condition_on_previous_text=False,
                                     initial_prompt="Canciones, artistas y letras de música.")
    texto = " ".join(s.text.strip() for s in segmentos).strip().strip(" .¿?¡!")
    # "pon la canción que dice ..." -> "..."
    texto = re.sub(r"^(?:(?:pon(?:me)?|busca(?:me)?|reproduce|quiero escuchar|play)\s+)?"
                   r"(?:(?:la|una)\s+canci[oó]n\s+(?:que\s+dice|de|del?|llamada)\s+)?", "", texto, flags=re.I)
    return texto.strip(" ,.")
