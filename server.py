"""Mi Musica - reproductor personal de YouTube sin anuncios.
Lo usa app.py (programa de escritorio); tambien se puede correr solo con python server.py.
"""
import socket
import threading
from pathlib import Path

import imageio_ffmpeg
import yt_dlp
from flask import Flask, abort, jsonify, request, send_file, send_from_directory

app = Flask(__name__, static_folder="static", static_url_path="")

BASE_OPTS = {
    "quiet": True,
    "no_warnings": True,
    "js_runtimes": {"node": {"path": None}},
}

CACHE = Path(__file__).parent / "cache"
CACHE.mkdir(exist_ok=True)
LIMITE_CACHE = 2 * 1024**3  # 2 GB de canciones guardadas como maximo
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
_locks = {}
_locks_lock = threading.Lock()


def _limpiar(e):
    vid = e.get("id")
    if not vid or len(vid) != 11:
        return None
    return {
        "id": vid,
        "titulo": e.get("title") or "Sin titulo",
        "canal": e.get("channel") or e.get("uploader") or "",
        "duracion": e.get("duration") or 0,
        "miniatura": _miniatura(e, vid),
    }


def _miniatura(e, vid):
    fotos = [t for t in (e.get("thumbnails") or []) if t.get("url")]
    medianas = [t for t in fotos if (t.get("width") or 0) >= 300]
    if medianas or fotos:
        return (medianas or fotos)[0]["url"]
    return f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"


@app.get("/")
def inicio():
    return send_from_directory("static", "index.html")


@app.get("/api/buscar")
def buscar():
    q = (request.args.get("q") or "").strip()
    if not q:
        return jsonify([])
    opts = dict(BASE_OPTS, extract_flat=True)
    # Si pegan un enlace (video o lista), se abre tal cual; si no, se busca.
    objetivo = q if q.startswith("http") else f"ytsearch25:{q}"
    try:
        with yt_dlp.YoutubeDL(opts) as y:
            info = y.extract_info(objetivo, download=False)
    except Exception as ex:
        return jsonify({"error": str(ex)[:200]}), 400
    entradas = info.get("entries") or [info]
    return jsonify([r for r in (_limpiar(e) for e in entradas) if r])


TIPOS = {
    # tipo: (formato de yt-dlp, nombre del archivo, extensiones validas)
    "audio": ("bestaudio[ext=m4a]/bestaudio", "%(id)s.audio.%(ext)s", (".m4a", ".webm")),
    "video": (
        "bv*[vcodec^=avc1][height<=720]+ba[ext=m4a]/b[ext=mp4][height<=720]/b",
        "%(id)s.video.%(ext)s",
        (".mp4",),
    ),
}
MIMES = {".m4a": "audio/mp4", ".webm": "audio/webm", ".mp4": "video/mp4"}


def _buscar_en_cache(vid, tipo):
    for f in CACHE.glob(f"{vid}.{tipo}.*"):
        if f.suffix in TIPOS[tipo][2] and f.stat().st_size > 0:
            return f
    return None


def _limpiar_cache():
    archivos = sorted(
        (f for f in CACHE.iterdir() if f.suffix in MIMES), key=lambda f: f.stat().st_atime
    )
    total = sum(f.stat().st_size for f in archivos)
    while archivos and total > LIMITE_CACHE:
        f = archivos.pop(0)
        total -= f.stat().st_size
        f.unlink(missing_ok=True)


def _descargar(vid, tipo):
    with _locks_lock:
        lock = _locks.setdefault((vid, tipo), threading.Lock())
    with lock:  # si dos piden lo mismo, se baja una sola vez
        f = _buscar_en_cache(vid, tipo)
        if f:
            return f
        formato, nombre, _ = TIPOS[tipo]
        opts = dict(
            BASE_OPTS,
            format=formato,
            outtmpl=str(CACHE / nombre),
            noprogress=True,
            ffmpeg_location=FFMPEG,
            merge_output_format="mp4",
        )
        with yt_dlp.YoutubeDL(opts) as y:
            y.download([f"https://www.youtube.com/watch?v={vid}"])
        _limpiar_cache()
        return _buscar_en_cache(vid, tipo)


def _servir(vid, tipo):
    if len(vid) != 11 or not all(ch.isalnum() or ch in "-_" for ch in vid):
        abort(404)
    try:
        f = _descargar(vid, tipo)
    except Exception:
        f = None
    if not f:
        abort(502)
    return send_file(f, mimetype=MIMES[f.suffix], conditional=True, max_age=86400)


@app.get("/api/audio/<vid>")
def audio(vid):
    return _servir(vid, "audio")


@app.get("/api/video/<vid>")
def video(vid):
    return _servir(vid, "video")


def ip_local():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


if __name__ == "__main__":
    from waitress import serve

    print("=" * 50)
    print("  MI MUSICA esta encendida")
    print("  En esta PC abre:   http://localhost:8765")
    print(f"  En tu celular:     http://{ip_local()}:8765")
    print("  (el celular debe estar en la misma WiFi)")
    print("  Para apagar: cierra esta ventana")
    print("=" * 50)
    serve(app, host="0.0.0.0", port=8765, threads=16)
