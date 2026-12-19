"""MusicaFV - programa de escritorio (ventana propia).
Abre el motor por dentro y muestra la pantalla en una ventana de Windows.
"""
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import webview

AQUI = Path(__file__).parent
os.chdir(AQUI)
PUERTO = 8765


def puerto_libre(p):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", p)) != 0


def encender_motor():
    from waitress import serve

    from server import app

    serve(app, host="127.0.0.1", port=PUERTO, threads=16)


def actualizar_youtube():
    # YouTube cambia seguido: se actualiza el motor en silencio (se usa al proximo inicio)
    try:
        subprocess.run(
            [sys.executable.replace("pythonw", "python"), "-m", "pip", "install", "-q", "-U", "yt-dlp", "yt-dlp-ejs"],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            timeout=300,
        )
    except Exception:
        pass


_actualizacion = {"lista": False, "version": "", "notas": ""}


def vigilar_actualizaciones():
    """Al abrir y cada 30 minutos revisa si hay version nueva; si hay, la baja."""
    import actualizador

    while True:
        nueva = actualizador.revisar()
        if nueva and actualizador.aplicar(nueva):
            _actualizacion.update(lista=True, version=nueva.get("version", ""), notas=nueva.get("notas", ""))
            return
        time.sleep(30 * 60)


class Api:
    def abrir_apoyo(self):
        # Abre la pagina de apoyo (Ko-fi) en el navegador; direccion fija, no acepta otras
        import webbrowser

        webbrowser.open("https://ko-fi.com/musicafv")

    def pantalla_completa(self):
        webview.windows[0].toggle_fullscreen()

    def version(self):
        import actualizador

        return actualizador.version_local().get("version", "")

    def actualizacion(self):
        return _actualizacion

    def reiniciar(self):
        # Abre el programa de nuevo (ya con lo nuevo) y cierra este
        subprocess.Popen(
            [sys.executable, str(AQUI / "app.py"), "--reiniciado"],
            cwd=AQUI,
            creationflags=getattr(subprocess, "DETACHED_PROCESS", 0),
        )
        webview.windows[0].destroy()
        os._exit(0)


if __name__ == "__main__":
    if "--reiniciado" in sys.argv:  # espera a que el programa viejo termine de cerrarse
        for _ in range(50):
            if puerto_libre(PUERTO):
                break
            time.sleep(0.1)
    if puerto_libre(PUERTO):
        threading.Thread(target=encender_motor, daemon=True).start()
    threading.Thread(target=actualizar_youtube, daemon=True).start()
    threading.Thread(target=vigilar_actualizaciones, daemon=True).start()
    for _ in range(100):  # espera a que el motor este listo (max 10 s)
        if not puerto_libre(PUERTO):
            break
        time.sleep(0.1)

    # Para que Windows muestre el icono de MusicaFV en la barra de tareas (y no el de Python)
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("LCk1ng.MusicaFV")
    except Exception:
        pass

    ventana = webview.create_window(
        "MusicaFV",
        f"http://127.0.0.1:{PUERTO}/",
        width=1200,
        height=760,
        min_size=(720, 520),
        background_color="#131318",
        js_api=Api(),
    )
    def poner_icono():
        try:
            from System import Action  # viene con pywebview en Windows
            from System.Drawing import Icon

            form = ventana.native
            icono = Icon(str(AQUI / "icono.ico"))
            form.Invoke(Action(lambda: setattr(form, "Icon", icono)))
        except Exception:
            pass

    ventana.events.shown += poner_icono
    # private_mode=False para que se guarden favoritos y cola entre usos
    webview.start(private_mode=False, storage_path=str(AQUI / "datos"))
