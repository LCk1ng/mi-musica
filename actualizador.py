"""Actualizador automatico de Mi Musica.

Revisa en GitHub si hay una version nueva (version.json). Si la hay, baja el
codigo nuevo y reemplaza los archivos del programa. Los datos del usuario
(cache, favoritos, motor de Python) no se tocan.
"""
import io
import json
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

AQUI = Path(__file__).parent
CONFIG = AQUI / "actualizar.json"     # {"repo": "usuario/mi-musica", "rama": "main"}
VERSION = AQUI / "version.json"       # {"version": "1.0.0", "notas": "..."}
NO_TOCAR = {".venv", "cache", "datos", "actualizar.json", ".git", "__pycache__"}


def _leer(ruta, defecto):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:
        return defecto


def version_local():
    return _leer(VERSION, {"version": "0.0.0"})


def _num(v):
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return (0,)


def _bajar(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "MiMusica-actualizador", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def revisar():
    """Devuelve la info de la version nueva, o None si no hay (o no hay internet)."""
    cfg = _leer(CONFIG, {})
    if not cfg.get("repo"):
        return None
    rama = cfg.get("rama", "main")
    try:
        remota = json.loads(_bajar(f"https://raw.githubusercontent.com/{cfg['repo']}/{rama}/version.json", 6))
    except Exception:
        return None
    if _num(remota.get("version")) > _num(version_local().get("version")):
        return remota
    return None


def aplicar(nueva):
    """Baja el codigo nuevo y lo copia sobre el programa. Devuelve True si salio bien."""
    cfg = _leer(CONFIG, {})
    rama = cfg.get("rama", "main")
    try:
        datos = _bajar(f"https://codeload.github.com/{cfg['repo']}/zip/refs/heads/{rama}", 120)
        req_antes = (AQUI / "requirements.txt").read_bytes() if (AQUI / "requirements.txt").exists() else b""
        with zipfile.ZipFile(io.BytesIO(datos)) as z:
            raiz = z.namelist()[0].split("/")[0] + "/"
            for nombre in z.namelist():
                rel = nombre[len(raiz):]
                if not rel or rel.split("/")[0] in NO_TOCAR:
                    continue
                destino = AQUI / rel
                if nombre.endswith("/"):
                    destino.mkdir(parents=True, exist_ok=True)
                    continue
                destino.parent.mkdir(parents=True, exist_ok=True)
                tmp = destino.with_suffix(destino.suffix + ".nuevo")
                with z.open(nombre) as src, open(tmp, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                tmp.replace(destino)
        # Si cambiaron las librerias necesarias, se instalan
        req = AQUI / "requirements.txt"
        if req.exists() and req.read_bytes() != req_antes:
            subprocess.run(
                [sys.executable.replace("pythonw", "python"), "-m", "pip", "install", "-q", "-r", str(req)],
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                timeout=600,
            )
        return True
    except Exception:
        return False
