"""Arranque del motor de MusicaFV dentro de Android (lo llama MotorService)."""
import os


def iniciar(datos, cache, musica, videos, puerto):
    os.environ["MUSICAFV_ANDROID"] = "1"
    os.environ["MUSICAFV_DATOS"] = os.path.join(datos, "datos")
    os.environ["MUSICAFV_CACHE"] = os.path.join(cache, "canciones")
    os.environ["MUSICAFV_MUSICA"] = musica
    os.environ["MUSICAFV_VIDEOS"] = videos

    from waitress import serve

    import server

    serve(server.app, host="127.0.0.1", port=int(puerto), threads=12)
