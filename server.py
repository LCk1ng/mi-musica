"""MusicaFV - reproductor personal de YouTube sin anuncios.
Lo usa app.py (programa de escritorio); tambien se puede correr solo con python server.py.
"""
import atexit
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

try:  # en Android no hay ffmpeg: se usan otros caminos
    import imageio_ffmpeg
except ImportError:
    imageio_ffmpeg = None
import yt_dlp
from flask import Flask, Response, abort, jsonify, redirect, request, send_file, send_from_directory

app = Flask(__name__, static_folder="static", static_url_path="")

def _motores_js():
    """yt-dlp necesita un motor de JavaScript: Deno (viene con el programa) y, si hay, Node."""
    import shutil

    motores = {}
    bin_dir = Path(sys.executable).parent
    deno = shutil.which("deno", path=str(bin_dir)) or shutil.which("deno")
    if deno:
        motores["deno"] = {"path": deno}
    motores["node"] = {"path": None}
    return motores


BASE_OPTS = {
    "quiet": True,
    "no_warnings": True,
    "js_runtimes": _motores_js(),
}

ANDROID = os.environ.get("MUSICAFV_ANDROID") == "1"
DATOS = Path(os.environ.get("MUSICAFV_DATOS") or Path(__file__).parent / "datos")
CACHE = Path(os.environ.get("MUSICAFV_CACHE") or Path(__file__).parent / "cache")
CACHE.mkdir(parents=True, exist_ok=True)
LIMITE_CACHE = 2 * 1024**3  # 2 GB de canciones guardadas como maximo
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe() if imageio_ffmpeg else None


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
        "en_vivo": e.get("live_status") == "is_live" or bool(e.get("is_live")),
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
    """Busqueda. Devuelve {items, sig, canales}: 'sig' sirve para pedir mas al bajar (como YouTube)."""
    q = (request.args.get("q") or "").strip()
    sig = request.args.get("sig") or None
    if not q:
        return jsonify({"items": [], "sig": None, "canales": []})
    if request.args.get("tipo") == "canciones" and not q.startswith("http"):
        # Solo canciones (YouTube Music): la version de estudio, con caratula cuadrada
        try:
            lista, sig = _ytmusic_pagina(q, sig)
            return jsonify({"items": [{"id": c["id"], "titulo": c["titulo"], "canal": c["artistas"], "canal_id": c.get("artista_id", ""),
                                       "duracion": c["duracion"], "miniatura": c["miniatura"], "en_vivo": False} for c in lista],
                            "sig": sig, "canales": []})
        except Exception as ex:
            return jsonify({"error": str(ex)[:200]}), 400
    if request.args.get("tipo") == "canales" and not q.startswith("http"):
        try:
            return jsonify(_busqueda_canales(q, sig))
        except Exception as ex:
            return jsonify({"error": str(ex)[:200]}), 400
    if not q.startswith("http"):
        try:
            return jsonify(_busqueda_youtube(q, sig))
        except Exception:
            if sig:
                return jsonify({"items": [], "sig": None, "canales": []})
            # si la forma rapida falla, se usa yt-dlp (sin "cargar mas")
    opts = dict(BASE_OPTS, extract_flat=True)
    # Si pegan un enlace (video o lista), se abre tal cual; si no, se busca.
    objetivo = q if q.startswith("http") else f"ytsearch25:{q}"
    try:
        with yt_dlp.YoutubeDL(opts) as y:
            info = y.extract_info(objetivo, download=False)
    except Exception as ex:
        return jsonify({"error": str(ex)[:200]}), 400
    entradas = info.get("entries") or [info]
    return jsonify({"items": [r for r in (_limpiar(e) for e in entradas) if r], "sig": None, "canales": []})


_sugerencias = {}   # texto -> lista (como YouTube al escribir en su buscador)


@app.get("/api/sugerencias")
def sugerencias():
    q = (request.args.get("q") or "").strip()[:100]
    if not q or q.startswith("http"):
        return jsonify([])
    clave = q.lower()
    if clave in _sugerencias:
        return jsonify(_sugerencias[clave])
    url = ("https://suggestqueries-clients6.youtube.com/complete/search?client=youtube&ds=yt&hl=es&gl=PE&q="
           + urllib.parse.quote(q))
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=5)
        texto = r.read().decode(r.headers.get_content_charset() or "utf-8", "replace")
        datos = json.loads(texto[texto.index("(") + 1: texto.rindex(")")])   # viene como window.google.ac.h([...])
        lista = [s[0] for s in datos[1] if isinstance(s, list) and s and isinstance(s[0], str)][:10]
    except Exception:
        return jsonify([])
    if len(_sugerencias) > 500:
        _sugerencias.clear()
    _sugerencias[clave] = lista
    return jsonify(lista)


# ---------- API interna de YouTube (la misma que usa su pagina) ----------
def _yt(punto, cuerpo, musica=False):
    if musica:
        cliente, host = {"clientName": "WEB_REMIX", "clientVersion": "1.20251201.01.00", "hl": "es", "gl": "PE"}, "music.youtube.com"
    else:
        cliente, host = {"clientName": "WEB", "clientVersion": "2.20251201.01.00", "hl": "es", "gl": "PE"}, "www.youtube.com"
    cuerpo = dict(cuerpo, context={"client": cliente})
    req = urllib.request.Request(
        f"https://{host}/youtubei/v1/{punto}?prettyPrint=false",
        data=json.dumps(cuerpo).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0", "Origin": f"https://{host}"},
    )
    return json.loads(urllib.request.urlopen(req, timeout=12).read())


def _todos(n, clave, out=None):
    """Todos los valores de 'clave' en cualquier parte de la respuesta."""
    out = [] if out is None else out
    if isinstance(n, dict):
        if clave in n:
            out.append(n[clave])
        for v in n.values():
            _todos(v, clave, out)
    elif isinstance(n, list):
        for v in n:
            _todos(v, clave, out)
    return out


def _txt(n):
    """Texto de un campo de YouTube ({simpleText}, {runs:[...]} o {content})."""
    if not isinstance(n, dict):
        return n if isinstance(n, str) else ""
    if "simpleText" in n:
        return n["simpleText"]
    if "content" in n:
        return n["content"]
    return "".join(r.get("text", "") for r in n.get("runs") or [])


def _vistas(txt):
    """'5,8 M de visualizaciones' -> 5800000 ; '629 K' -> 629000 ; '1,2 mil' -> 1200."""
    t = (txt or "").lower().replace("\xa0", " ")
    m = re.search(r"(\d[\d.,]*)\s*(k|mil|m|mill|b)?\b", t)
    if not m:
        return 0
    num, uni = m.group(1), m.group(2) or ""
    if uni:
        num = float(num.replace(".", "").replace(",", ".")) if num.count(",") <= 1 else 0
    else:
        num = float(re.sub(r"[.,]", "", num))
    return int(num * {"k": 1e3, "mil": 1e3, "m": 1e6, "mill": 1e6, "b": 1e9}.get(uni, 1))


def _corto(n):
    for lim, s in ((1e9, " B"), (1e6, " M"), (1e3, " K")):
        if n >= lim:
            v = n / lim
            return (f"{v:.1f}".rstrip("0").rstrip(".").replace(".", ",")) + s
    return str(n)


def _sig(datos):
    """Ficha para pedir la siguiente pagina (o None si no hay mas)."""
    fichas = [c["continuationEndpoint"]["continuationCommand"]["token"]
              for c in _todos(datos, "continuationItemRenderer")
              if (c.get("continuationEndpoint") or {}).get("continuationCommand")]
    return fichas[-1] if fichas else None


def _del_video(v):
    """Un 'videoRenderer' (resultado de busqueda) -> fila de la app."""
    vid = v.get("videoId") or ""
    if len(vid) != 11:
        return None
    dueno = ((v.get("ownerText") or v.get("longBylineText") or {}).get("runs") or [{}])[0]
    insignias = " ".join(_txt(b.get("metadataBadgeRenderer", {}).get("label")) or b.get("metadataBadgeRenderer", {}).get("label", "")
                         for b in v.get("badges") or [])
    vivo = "LIVE" in insignias.upper() or "VIVO" in insignias.upper() or (not v.get("lengthText") and bool(v.get("viewCountText", {}).get("runs")))
    vistas = _vistas(_txt(v.get("viewCountText")))
    detalle = " · ".join(x for x in ((_corto(vistas) + " vistas") if vistas else "", _txt(v.get("publishedTimeText"))) if x)
    fotos = (v.get("thumbnail") or {}).get("thumbnails") or []
    return {
        "id": vid,
        "titulo": _txt(v.get("title")) or "Sin titulo",
        "canal": dueno.get("text", ""),
        "canal_id": ((dueno.get("navigationEndpoint") or {}).get("browseEndpoint") or {}).get("browseId", ""),
        "duracion": _segundos(_txt(v.get("lengthText"))) if v.get("lengthText") else 0,
        "miniatura": fotos[0]["url"] if fotos else f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
        "en_vivo": vivo,
        "vistas": vistas,
        "detalle": detalle,
    }


def _del_canal(c):
    """Un 'channelRenderer' (artista o canal que sale al buscar)."""
    fotos = (c.get("thumbnail") or {}).get("thumbnails") or []
    foto = fotos[-1]["url"] if fotos else ""
    if foto.startswith("//"):
        foto = "https:" + foto
    # YouTube pone el @usuario en subscriberCountText y los suscriptores en videoCountText
    subs = next((t for t in (_txt(c.get("videoCountText")), _txt(c.get("subscriberCountText"))) if "suscript" in t.lower()), "")
    usuario = next((t for t in (_txt(c.get("subscriberCountText")), _txt(c.get("videoCountText"))) if t.startswith("@")), "")
    estilos = [((b.get("metadataBadgeRenderer") or {}).get("style") or "") for b in (c.get("ownerBadges") or [])]
    verificado = "artista" if any("ARTIST" in e for e in estilos) else "si" if any("VERIFIED" in e for e in estilos) else ""
    return {"id": c.get("channelId", ""), "nombre": _txt(c.get("title")), "foto": foto, "subs": subs,
            "usuario": usuario, "verificado": verificado, "descripcion": _txt(c.get("descriptionSnippet"))[:160]}


def _busqueda_canales(q, sig=None):
    """Todos los canales de YouTube con ese nombre (filtro 'Canales'), con insignia de verificado y suscriptores."""
    datos = _yt("search", {"continuation": sig} if sig else {"query": q, "params": "EgIQAg%3D%3D"})
    canales = [c for c in (_del_canal(x) for x in _todos(datos, "channelRenderer")) if c["id"]]
    return {"items": [], "sig": _sig(datos) if canales else None, "canales": canales}


def _busqueda_youtube(q, sig=None):
    datos = _yt("search", {"continuation": sig} if sig else {"query": q})
    items, vistos = [], set()
    for v in _todos(datos, "videoRenderer"):
        f = _del_video(v)
        if f and f["id"] not in vistos:
            vistos.add(f["id"])
            items.append(f)
    canales = [] if sig else [c for c in (_del_canal(x) for x in _todos(datos, "channelRenderer")) if c["id"]][:3]
    if not sig and not canales:   # sin tarjeta del artista: el canal que mas sale arriba (si es claro)
        cuenta = {}
        for f in items[:10]:
            if f["canal_id"]:
                cuenta.setdefault(f["canal_id"], []).append(f["canal"])
        mejor = max(cuenta.items(), key=lambda kv: len(kv[1]), default=None)
        if mejor and len(mejor[1]) >= 3:
            canales = [{"id": mejor[0], "nombre": mejor[1][0], "foto": "", "subs": ""}]
    return {"items": items, "sig": _sig(datos) if items else None, "canales": canales}


def _del_lockup(l):
    """Un 'lockupViewModel' (recomendados y videos de un canal) -> fila de la app."""
    rid = l.get("contentId") or ""
    if l.get("contentType") != "LOCKUP_CONTENT_TYPE_VIDEO" or len(rid) != 11:
        return None
    meta = (l.get("metadata") or {}).get("lockupMetadataViewModel") or {}
    filas = (((meta.get("metadata") or {}).get("contentMetadataViewModel") or {}).get("metadataRows")) or []
    partes = [[_txt(p.get("text")) for p in (f.get("metadataParts") or [])] for f in filas]
    insignias = [b["text"] for b in _todos(l.get("contentImage"), "thumbnailBadgeViewModel") if isinstance(b, dict) and b.get("text")]
    dur = next((t for t in insignias if re.fullmatch(r"\d+(:\d\d){1,2}", t)), "")
    vivo = not dur and any(p in t.upper() for t in insignias for p in ("VIVO", "DIRECTO", "LIVE"))
    canal_id = next(iter(_todos(meta.get("metadata"), "browseId")), "")
    # en la pagina de un canal la 1a fila ya son las vistas (no el nombre del canal)
    if len(partes) == 1:
        canal, resto = "", partes[0]
    else:
        canal, resto = (partes[0][0] if partes and partes[0] else ""), (partes[1] if len(partes) > 1 else [])
    vistas = next((_vistas(x) for x in resto if _vistas(x) and "hace" not in x.lower()), 0)
    resto = [(_corto(vistas) + " vistas") if vistas and _vistas(x) == vistas and "hace" not in x.lower() else _fecha(x) for x in resto]
    return {
        "id": rid,
        "titulo": _txt(meta.get("title")) or "Sin titulo",
        "canal": canal,
        "canal_id": canal_id,
        "detalle": " · ".join(x for x in resto if x),
        "duracion": _segundos(dur) if dur else 0,
        "miniatura": f"https://i.ytimg.com/vi/{rid}/mqdefault.jpg",
        "en_vivo": vivo,
        "vistas": vistas,
    }


def _fecha(t):
    """'hace 3 a' -> 'hace 3 años' (YouTube a veces lo manda abreviado)."""
    m = re.fullmatch(r"\s*hace (\d+) (a|m|sem|d|h|min)\.?\s*", t or "")
    if not m:
        return (t or "").strip()
    n, u = int(m.group(1)), m.group(2)
    nombres = {"a": ("año", "años"), "m": ("mes", "meses"), "sem": ("semana", "semanas"), "d": ("día", "días"),
               "h": ("hora", "horas"), "min": ("minuto", "minutos")}[u]
    return f"hace {n} {nombres[n != 1]}"


def _del_mix(p):
    """Un 'playlistPanelVideoRenderer' (canciones del Mix de YouTube)."""
    vid = p.get("videoId") or ""
    if len(vid) != 11:
        return None
    dueno = ((p.get("longBylineText") or p.get("shortBylineText") or {}).get("runs") or [{}])[0]
    return {
        "id": vid,
        "titulo": _txt(p.get("title")) or "Sin titulo",
        "canal": dueno.get("text", ""),
        "canal_id": ((dueno.get("navigationEndpoint") or {}).get("browseEndpoint") or {}).get("browseId", ""),
        "detalle": "",
        "duracion": _segundos(_txt(p.get("lengthText"))) if p.get("lengthText") else 0,
        "miniatura": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
        "en_vivo": not p.get("lengthText"),
        "vistas": 0,
        "mix": True,
    }


_relacionados = {}   # (id, sig) -> (hora, respuesta): se guardan 30 min
_duenos = {}         # id de video -> id del canal


def _mezclar(mix, rel, vistos):
    """2 del Mix (los exitos del mismo artista y del genero) por cada 1 parecido (los MAS vistos primero)."""
    rel = sorted(rel, key=lambda r: r["vistas"], reverse=True)
    if len(rel) >= 8:   # lo que casi nadie escucha se va al final
        tope = rel[len(rel) // 3]["vistas"] / 20
        rel = [r for r in rel if r["vistas"] >= tope] + [r for r in rel if r["vistas"] < tope]
    out = []
    while mix or rel:
        for fuente, n in ((mix, 2), (rel, 1)):
            for _ in range(n):
                while fuente:
                    c = fuente.pop(0)
                    if c["id"] not in vistos:
                        vistos.add(c["id"])
                        out.append(c)
                        break
    return out


def _recomendados_youtube(vid, sig=None):
    """Lo que sonara despues: el Mix de YouTube (como su reproduccion automatica) + los videos
    parecidos de al lado, ordenados por vistas. 'sig' = la pagina siguiente (al bajar)."""
    import base64
    from concurrent.futures import ThreadPoolExecutor

    estado = json.loads(base64.urlsafe_b64decode(sig.encode())) if sig else {}
    with ThreadPoolExecutor(2) as pool:
        if not sig:
            f_rel = pool.submit(_yt, "next", {"videoId": vid})
            f_mix = pool.submit(_yt, "next", {"videoId": vid, "playlistId": "RD" + vid})
        else:
            f_rel = pool.submit(_yt, "next", {"continuation": estado["r"]}) if estado.get("r") else None
            f_mix = (pool.submit(_yt, "next", {"videoId": estado["m"], "playlistId": "RD" + vid, "index": estado["i"]})
                     if estado.get("m") else None)
        datos_rel = f_rel.result() if f_rel else {}
        try:
            datos_mix = f_mix.result() if f_mix else {}
        except Exception:
            datos_mix = {}
    if not sig:
        dueno = next(iter(_todos(_todos(datos_rel, "videoOwnerRenderer"), "browseId")), "")
        if dueno:
            _duenos[vid] = dueno
        datos_rel = ((datos_rel.get("contents") or {}).get("twoColumnWatchNextResults") or {}).get("secondaryResults") or {}
    rel = [r for r in (_del_lockup(l) for l in _todos(datos_rel, "lockupViewModel")) if r]
    mix = [m for m in (_del_mix(p) for p in _todos(datos_mix, "playlistPanelVideoRenderer")) if m]
    vistos = {vid}
    items = _mezclar(mix, rel, vistos)
    sig_rel = _sig(datos_rel)
    nuevo = {"r": sig_rel, "m": mix[-1]["id"] if mix else None, "i": estado.get("i", 0) + len(mix)}
    hay_mas = bool(items) and (nuevo["r"] or nuevo["m"])
    return {"items": items, "sig": base64.urlsafe_b64encode(json.dumps(nuevo).encode()).decode() if hay_mas else None}


@app.get("/api/relacionados/<vid>")
def relacionados(vid):
    if not re.fullmatch(r"[\w-]{11}", vid):
        abort(404)
    sig = request.args.get("sig") or None
    clave = (vid, sig)
    guardado = _relacionados.get(clave)
    if guardado and time.time() - guardado[0] < 1800:
        return jsonify(guardado[1])
    try:
        resp = _recomendados_youtube(vid, sig)
    except Exception as ex:
        return jsonify({"error": str(ex)[:200]}), 502
    if len(_relacionados) > 300:
        _relacionados.clear()
    _relacionados[clave] = (time.time(), resp)
    return jsonify(resp)


# ---------- Importar playlists de Spotify, YouTube Music, SoundCloud, Deezer, Apple Music o una lista en texto ----------
import importar  # noqa: E402  (va aparte para que server.py no crezca mas)

_importaciones = {}   # id -> estado del trabajo (la pantalla pregunta cada segundo)


def _importar_trabajo(tid, entrada):
    t = _importaciones[tid]
    try:
        with yt_dlp.YoutubeDL(dict(BASE_OPTS, extract_flat=True, ignoreerrors=True, quiet=True, no_warnings=True)) as ydl:
            p = importar.leer(entrada, ydl)
        if not p["canciones"]:
            raise ValueError("No encontré canciones en esa playlist (¿es privada o está vacía?)")
        t.update(estado="buscando", nombre=p["nombre"], servicio=p["servicio"], aviso=p["aviso"], total=len(p["canciones"]))
        buscar = lambda q: _ytmusic_pagina(q)[0]
        videos = lambda q: _busqueda_youtube(q)["items"]
        resultados = [None] * len(p["canciones"])

        def una(i):
            c = p["canciones"][i]
            try:
                r = importar.emparejar(c, buscar, videos)
            except Exception:
                r = {"estado": "no", "elegida": None, "opciones": [], "motivo": "sin internet"}
            resultados[i] = dict(r, origen={k: c[k] for k in ("titulo", "artista", "duracion")})
            t["hechas"] += 1

        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(5) as ex:
            list(ex.map(una, range(len(resultados))))
        t.update(estado="listo", resultados=resultados)
    except Exception as ex:
        t.update(estado="error", mensaje=str(ex)[:300] if isinstance(ex, ValueError) else "No se pudo leer la playlist. Revisa el enlace y tu internet.")


@app.post("/api/importar")
def importar_empezar():
    entrada = ((request.get_json(silent=True) or {}).get("entrada") or "").strip()[:200000]
    if not entrada:
        return jsonify({"error": "Pega el enlace de tu playlist"}), 400
    for k in [k for k, v in _importaciones.items() if time.time() - v["hora"] > 3600]:
        _importaciones.pop(k, None)
    tid = hashlib.sha1(f"{time.time()}{entrada}".encode()).hexdigest()[:12]
    _importaciones[tid] = {"hora": time.time(), "estado": "leyendo", "total": 0, "hechas": 0, "nombre": "", "servicio": "", "aviso": ""}
    threading.Thread(target=_importar_trabajo, args=(tid, entrada), daemon=True).start()
    return jsonify({"id": tid})


@app.get("/api/importar/<tid>")
def importar_estado(tid):
    t = _importaciones.get(tid)
    if not t:
        abort(404)
    return jsonify({k: v for k, v in t.items() if k != "hora"})


# ---------- Detalles del video: vistas, me gusta y comentarios (como debajo del video en YouTube) ----------
_detalles = {}      # id -> (hora, respuesta)
_comentarios = {}   # (id, sig) -> (hora, respuesta)


def _num_texto(t):
    """'9.776.295' -> 9776295 (los numeros largos que YouTube escribe con puntos)."""
    m = re.search(r"\d[\d.,\s\u00a0]*", t or "")
    return int(re.sub(r"\D", "", m.group(0))) if m else 0


def _detalles_youtube(vid):
    datos = _yt("next", {"videoId": vid})
    pri = next(iter(_todos(datos, "videoPrimaryInfoRenderer")), {}) or {}
    vc = (pri.get("viewCount") or {}).get("videoViewCountRenderer") or {}
    vistas_txt = _txt(vc.get("viewCount"))
    vistas = _num_texto(vistas_txt)
    en_vivo = bool(vc.get("isLive"))
    likes, likes_exacto = "", 0
    lb = next(iter(_todos(datos, "likeButtonViewModel")), None)
    for b in _todos(lb, "buttonViewModel"):
        if b.get("iconName") in ("LIKE", None) and b.get("title"):
            likes = (b.get("title") or "").replace("\u00a0", " ")
            likes_exacto = _num_texto(b.get("accessibilityText"))
            break
    coms_total = ""
    for e in _todos(datos, "engagementPanelSectionListRenderer"):
        if e.get("panelIdentifier") == "engagement-panel-comments-section":
            h = (e.get("header") or {}).get("engagementPanelTitleHeaderRenderer") or {}
            coms_total = _txt(h.get("contextualInfo")).replace("\u00a0", " ")
    coms_sig = None
    for it in _todos(datos, "itemSectionRenderer"):
        if it.get("sectionIdentifier") == "comment-item-section":
            coms_sig = _sig(it)
            break
    own = next(iter(_todos(datos, "videoOwnerRenderer")), {}) or {}
    estilos = [((x.get("metadataBadgeRenderer") or {}).get("style") or "") for x in own.get("badges") or []]
    fotos = ((own.get("thumbnail") or {}).get("thumbnails")) or []
    canal = {
        "id": next(iter(_todos(own, "browseId")), ""),
        "nombre": _txt(own.get("title")),
        "subs": _txt(own.get("subscriberCountText")).replace("\u00a0", " "),
        "foto": fotos[-1]["url"] if fotos else "",
        "verificado": "artista" if any("ARTIST" in e for e in estilos) else "si" if any("VERIFIED" in e for e in estilos) else "",
    }
    return {
        "vistas": vistas, "vistas_txt": (f"{vistas:,}".replace(",", ".") + " vistas") if vistas else vistas_txt,
        "vistas_corto": (_corto(vistas) + " vistas") if vistas else "",
        "en_vivo": en_vivo,
        "fecha": _txt(pri.get("relativeDateText")) or _txt(pri.get("dateText")),
        "likes": likes, "likes_exacto": likes_exacto,
        "comentarios_total": coms_total, "coms_sig": coms_sig if coms_total != "0" else None,
        "canal": canal,
        "musica": _ficha_musica(datos),
    }


def _ficha_musica(datos):
    """La ficha 'Musica' que YouTube pone bajo las canciones: nombre, artista y album (para las estadisticas)."""
    def texto(v):
        return (v.get("content") if isinstance(v, dict) else v) or ""
    for x in _todos(datos, "videoAttributeViewModel"):
        cancion, artista, album = texto(x.get("title")), texto(x.get("subtitle")), texto(x.get("secondarySubtitle"))
        if cancion and artista:
            return {"cancion": cancion[:150], "artista": artista[:120], "album": album[:150]}
    return None


@app.get("/api/detalles/<vid>")
def detalles(vid):
    if not re.fullmatch(r"[\w-]{11}", vid):
        abort(404)
    guardado = _detalles.get(vid)
    if guardado and time.time() - guardado[0] < 1800:
        return jsonify(guardado[1])
    try:
        resp = _detalles_youtube(vid)
    except Exception as ex:
        return jsonify({"error": str(ex)[:200]}), 502
    if len(_detalles) > 300:
        _detalles.clear()
    _detalles[vid] = (time.time(), resp)
    if resp["canal"]["id"]:
        _duenos[vid] = resp["canal"]["id"]
    return jsonify(resp)


def _del_comentario(p):
    pr = p.get("properties") or {}
    au = p.get("author") or {}
    tb = p.get("toolbar") or {}
    return {
        "id": pr.get("commentId", ""),
        "texto": ((pr.get("content") or {}).get("content") or "")[:3000],
        "fecha": pr.get("publishedTime", ""),
        "autor": au.get("displayName", ""),
        "foto": au.get("avatarThumbnailUrl", ""),
        "verificado": bool(au.get("isVerified")),
        "creador": bool(au.get("isCreator")),
        "likes": (tb.get("likeCountNotliked") or "").replace("\u00a0", " ").strip(),
        "respuestas": (tb.get("replyCount") or "").strip() if isinstance(tb.get("replyCount"), str) else "",
    }


@app.get("/api/comentarios/<vid>")
def comentarios(vid):
    """Comentarios del video (los mas destacados primero) y 'sig' para cargar mas al bajar."""
    if not re.fullmatch(r"[\w-]{11}", vid):
        abort(404)
    sig = request.args.get("sig") or None
    clave = (vid, sig)
    guardado = _comentarios.get(clave)
    if guardado and time.time() - guardado[0] < 1800:
        return jsonify(guardado[1])
    try:
        if not sig:
            sig = _detalles_youtube(vid)["coms_sig"]
            if not sig:
                return jsonify({"items": [], "sig": None})
        datos = _yt("next", {"continuation": sig})
        cargas = {p.get("key"): p for p in _todos(datos, "commentEntityPayload") if isinstance(p, dict)}
        items = []
        for hilo in _todos(datos, "commentThreadRenderer"):   # en el orden en que YouTube los muestra
            clave_c = next(iter(_todos(hilo, "commentKey")), None)
            if clave_c in cargas:
                items.append(_del_comentario(cargas.pop(clave_c)))
        if not items:
            items = [_del_comentario(p) for p in cargas.values() if (p.get("properties") or {}).get("replyLevel", 0) == 0]
        resp = {"items": [c for c in items if c["texto"]], "sig": _sig(datos) if items else None}
    except Exception as ex:
        return jsonify({"error": str(ex)[:200]}), 502
    if len(_comentarios) > 300:
        _comentarios.clear()
    _comentarios[clave] = (time.time(), resp)
    return jsonify(resp)


# ---------- Perfil de un canal o artista (como entrar a su canal en YouTube) ----------
_canales = {}   # (id, orden, sig) -> (hora, respuesta)


@app.get("/api/canal-de/<vid>")
def canal_de(vid):
    """El canal que subio un video (para lo guardado antes, que no tenia el id del canal)."""
    if not re.fullmatch(r"[\w-]{11}", vid):
        abort(404)
    if vid not in _duenos:
        try:
            datos = _yt("next", {"videoId": vid})
            dueno = next(iter(_todos(_todos(datos, "videoOwnerRenderer"), "browseId")), "")
        except Exception as ex:
            return jsonify({"error": str(ex)[:200]}), 502
        if not dueno:
            return jsonify({"error": "sin canal"}), 404
        _duenos[vid] = dueno
    return jsonify({"id": _duenos[vid]})


def _cabecera_canal(datos):
    md = (datos.get("metadata") or {}).get("channelMetadataRenderer") or {}
    fotos = (md.get("avatar") or {}).get("thumbnails") or []
    textos = [_txt(p.get("text")) for f in _todos(datos.get("header"), "metadataRows") for fila in f
              for p in (fila.get("metadataParts") or [])]
    subs = next((t for t in textos if "suscript" in t.lower()), "")
    nvideos = next((t for t in textos if re.search(r"v[ií]deos?\b", t.lower())), "")
    return {"nombre": md.get("title", ""), "foto": fotos[0]["url"] if fotos else "",
            "subs": " · ".join(x for x in (subs, nvideos) if x), "descripcion": (md.get("description") or "")[:300]}


def _perfil(cid, orden, sig):
    if sig:
        datos = _yt("browse", {"continuation": sig})
        return {"items": [r for r in (_del_lockup(l) for l in _todos(datos, "lockupViewModel")) if r], "sig": _sig(datos)}
    inicio = _yt("browse", {"browseId": cid})
    cab = _cabecera_canal(inicio)
    pestanas = [t for t in _todos(inicio, "tabRenderer")
                if "dmlkZW9z" in (((t.get("endpoint") or {}).get("browseEndpoint") or {}).get("params") or "")]   # "videos"
    params = ((pestanas[0].get("endpoint") or {}).get("browseEndpoint") or {}).get("params") if pestanas else "EgZ2aWRlb3PyBgQKAjoA"
    datos = _yt("browse", {"browseId": cid, "params": params})
    if orden == "populares":
        fichas = [c["tapCommand"]["innertubeCommand"]["continuationCommand"]["token"] for c in _todos(datos, "chipViewModel")
                  if "popular" in (c.get("text") or "").lower()
                  and ((c.get("tapCommand") or {}).get("innertubeCommand") or {}).get("continuationCommand")]
        if fichas:
            datos = _yt("browse", {"continuation": fichas[0]})
    items = [r for r in (_del_lockup(l) for l in _todos(datos, "lockupViewModel")) if r]
    for r in items:
        r["canal"], r["canal_id"] = r["canal"] or cab["nombre"], r["canal_id"] or cid
    return dict(cab, id=cid, orden=orden, items=items, sig=_sig(datos))


@app.get("/api/canal/<cid>")
def canal(cid):
    if not re.fullmatch(r"UC[\w-]{20,24}", cid):
        abort(404)
    orden = "populares" if request.args.get("orden") == "populares" else "recientes"
    sig = request.args.get("sig") or None
    clave = (cid, orden, sig)
    guardado = _canales.get(clave)
    if guardado and time.time() - guardado[0] < 1800:
        return jsonify(guardado[1])
    try:
        resp = _perfil(cid, orden, sig)
    except Exception as ex:
        return jsonify({"error": str(ex)[:200]}), 502
    if sig:
        nombre = next((v[1].get("nombre") for k, v in _canales.items() if k[0] == cid and v[1].get("nombre")), "")
        for r in resp["items"]:
            r["canal"], r["canal_id"] = r["canal"] or nombre, r["canal_id"] or cid
    if len(_canales) > 200:
        _canales.clear()
    _canales[clave] = (time.time(), resp)
    return jsonify(resp)


TIPOS = {
    # tipo: (formato de yt-dlp, nombre del archivo, extensiones validas)
    "audio": ("bestaudio[ext=m4a]/bestaudio", "%(id)s.audio.%(ext)s", (".m4a", ".webm")),
    # Calidad de audio (Ajustes): "maxima" = Opus ~160 kbps, lo mejor que tiene YouTube; "baja" = ~50 kbps (ahorra datos)
    "audiomax": ("251/bestaudio[acodec=opus]/bestaudio", "%(id)s.audiomax.%(ext)s", (".webm", ".m4a")),
    "audiobaja": ("139/bestaudio[ext=m4a][abr<80]/bestaudio[ext=m4a]/bestaudio", "%(id)s.audiobaja.%(ext)s", (".m4a", ".webm")),
    "video": (
        # Sin ffmpeg (Android) no se puede unir imagen y sonido: se usa un video que ya viene unido
        "bv*[vcodec^=avc1][height<=1080]+ba[ext=m4a]/b[ext=mp4][height<=1080]/b" if FFMPEG
        else "b[ext=mp4][vcodec^=avc1][height<=720]/b[ext=mp4]/18",
        "%(id)s.video.%(ext)s",
        (".mp4",),
    ),
}
MIMES = {".m4a": "audio/mp4", ".webm": "audio/webm", ".mp4": "video/mp4", ".mp3": "audio/mpeg"}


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


class _Trabajo:
    """Una descarga en curso. Deja escuchar el audio MIENTRAS baja."""

    def __init__(self):
        self.empezo = threading.Event()   # ya hay un pedacito para empezar a sonar (o termino / fallo)
        self.fin = threading.Event()
        self.tmp = None                   # archivo que se esta escribiendo
        self.total = 0                    # tamanio final exacto
        self.archivo = None               # archivo terminado
        self.error = None
        self.vivo = False                 # es una transmision en vivo: no se baja, se transmite
        self.url = None                   # direccion en YouTube de lo que se baja (para saltar adelante)
        self.cabeceras = {}


_en_curso = {}
_vivos = set()  # ids que ya sabemos que son transmisiones en vivo
_en_curso_lock = threading.Lock()
_previas = threading.Semaphore(3)  # maximo 3 canciones preparandose "por adelantado" a la vez


def _bajar(vid, tipo, t):
    formato, nombre, _ = TIPOS[tipo]

    def avance(d):
        if d.get("status") == "downloading" and tipo.startswith("audio"):
            t.tmp = d.get("tmpfilename") or d.get("filename")
            fi = d.get("info_dict") or {}
            if fi.get("url") and not t.url:
                t.url, t.cabeceras = fi["url"], dict(fi.get("http_headers") or {})
            t.total = d.get("total_bytes") or 0   # solo si YouTube da el tamanio exacto
            if t.total and (d.get("downloaded_bytes") or 0) >= 96 * 1024:
                t.empezo.set()

    opts = dict(
        BASE_OPTS,
        format=formato,
        outtmpl=str(CACHE / nombre),
        noprogress=True,
        ffmpeg_location=FFMPEG,
        merge_output_format="mp4",
        progress_hooks=[avance],
        # Una transmision EN VIVO nunca termina de bajar: no se baja (se transmite con /api/vivo)
        match_filter=lambda info, *, incomplete=False: _marcar_vivo(info, t),
        # El audio se deja tal cual llega: asi lo que suena mientras baja es igual al archivo final
        fixup="never" if tipo.startswith("audio") else "detect_or_warn",
    )
    url = f"https://www.youtube.com/watch?v={vid}"
    if tipo == "video" and not FFMPEG and ANDROID:
        try:
            _video_android(vid, url, opts, t)
        except Exception as ex:
            t.error = str(ex)
        finally:
            t.fin.set()
            t.empezo.set()
            with _en_curso_lock:
                _en_curso.pop((vid, tipo), None)
        return
    try:
        try:
            # Conexion "visionOS": YouTube no le pide esperar 5 s (la normal si). Mucho mas rapido.
            rapida = dict(opts, extractor_args={"youtube": {"player_client": ["visionos"]}})
            with yt_dlp.YoutubeDL(rapida) as y:
                y.download([url])
        except Exception:
            if _buscar_en_cache(vid, tipo):
                raise
            with yt_dlp.YoutubeDL(opts) as y:  # respaldo: la conexion normal
                y.download([url])
        t.archivo = _buscar_en_cache(vid, tipo)
        if t.vivo:
            _vivos.add(vid)
            t.error = "en_vivo"
        elif not t.archivo:
            t.error = "sin archivo"
        _limpiar_cache()
    except Exception as ex:
        t.error = str(ex)
    finally:
        t.fin.set()
        t.empezo.set()
        with _en_curso_lock:
            _en_curso.pop((vid, tipo), None)


def _video_android(vid, url, opts, t):
    """Celular (sin ffmpeg): baja la imagen en 1080p y el audio por separado y Android los une
    (MediaMuxer, sin volver a codificar). Si falla, la cancion sigue sonando como audio."""
    final = CACHE / f"{vid}.video.mp4"
    solo = CACHE / f"{vid}.vsolo.mp4"
    son = CACHE / f"{vid}.vaudio.m4a"
    tmp = CACHE / f"{vid}.vunir.tmp"
    rapida = {"youtube": {"player_client": ["visionos"]}}
    try:
        with yt_dlp.YoutubeDL(dict(opts, outtmpl=str(solo), extractor_args=rapida,
                                   format="bv[vcodec^=avc1][height<=1080][ext=mp4][protocol=https]"
                                          "/bv[vcodec^=avc1][ext=mp4][protocol=https]/bv[vcodec^=avc1][ext=mp4]")) as y:
            y.download([url])
        if t.vivo:
            _vivos.add(vid)
            t.error = "en_vivo"
            return
        audio = _buscar_en_cache(vid, "audio")
        if not audio or audio.suffix != ".m4a":
            with yt_dlp.YoutubeDL(dict(opts, outtmpl=str(son), extractor_args=rapida, format="ba[ext=m4a]")) as y:
                y.download([url])
            audio = son
        from java import jclass  # Chaquopy: llama a Kotlin
        jclass("io.github.lck1ng.musicafv.Unir").unir(str(solo), str(audio), str(tmp))
        tmp.replace(final)
    except Exception:
        if t.vivo:
            _vivos.add(vid)
            t.error = "en_vivo"
            return
        raise
    finally:
        for f in (solo, son, tmp):
            f.unlink(missing_ok=True)
    t.archivo = _buscar_en_cache(vid, "video")
    if not t.archivo:
        t.error = "sin archivo"
    _limpiar_cache()


def _marcar_vivo(info, t):
    if info.get("is_live") or info.get("live_status") in ("is_live", "is_upcoming"):
        t.vivo = True
        return "en vivo: no se baja"
    return None


def _iniciar(vid, tipo):
    """Empieza a bajar (si no estaba ya bajando) y devuelve el trabajo."""
    if vid in _vivos:
        t = _Trabajo()
        t.vivo, t.error = True, "en_vivo"
        t.fin.set()
        t.empezo.set()
        return t
    with _en_curso_lock:
        t = _en_curso.get((vid, tipo))
        if t:
            return t
        t = _Trabajo()
        f = _buscar_en_cache(vid, tipo)
        if f:
            t.archivo = f
            t.fin.set()
            t.empezo.set()
            return t
        _en_curso[(vid, tipo)] = t
    threading.Thread(target=_bajar, args=(vid, tipo, t), daemon=True).start()
    return t


def _descargar(vid, tipo):
    """Baja completo y devuelve el archivo (para descargas MP3/MP4 y video)."""
    t = _iniciar(vid, tipo)
    t.fin.wait(900)
    if t.error:
        raise RuntimeError(t.error)
    return t.archivo


def _abrir_compartido(ruta):
    """Abre un archivo dejando que el que lo esta bajando lo siga escribiendo y lo renombre al terminar."""
    if os.name != "nt":
        return open(ruta, "rb")
    import ctypes
    import msvcrt

    k32 = ctypes.windll.kernel32
    k32.CreateFileW.restype = ctypes.c_void_p
    h = k32.CreateFileW(str(ruta), 0x80000000, 1 | 2 | 4, None, 3, 0x80, None)  # leer, compartir todo
    if h in (None, ctypes.c_void_p(-1).value):
        raise OSError("no se pudo abrir")
    return os.fdopen(msvcrt.open_osfhandle(h, os.O_RDONLY | os.O_BINARY), "rb")


def _servir_mientras_baja(t, mime):
    total = t.total
    inicio, final = 0, total - 1
    rango = re.match(r"bytes=(\d*)-(\d*)", request.headers.get("Range", ""))
    if rango:
        if rango.group(1):
            inicio = int(rango.group(1))
            if rango.group(2):
                final = min(int(rango.group(2)), total - 1)
        elif rango.group(2):  # los ultimos N bytes
            inicio = max(0, total - int(rango.group(2)))
    if inicio >= total:
        return Response(status=416, headers={"Content-Range": f"bytes */{total}"})
    try:
        bajado = os.path.getsize(t.tmp)
    except OSError:
        bajado = 0
    if t.url and inicio > bajado + (1 << 20):
        # Adelantaron a una parte que todavia no bajo: se pide ese pedazo a YouTube (sin esperar)
        return _respuesta_remota(t.url, t.cabeceras, inicio, final, total, mime, bool(rango))
    f = _abrir_compartido(t.tmp)

    def chorro():
        try:
            f.seek(inicio)
            falta = final - inicio + 1
            espera = 0
            while falta > 0:
                bloque = f.read(min(64 * 1024, falta))
                if bloque:
                    espera = 0
                    falta -= len(bloque)
                    yield bloque
                    continue
                if t.fin.is_set() and espera > 20:  # termino y ya no llega mas
                    break
                espera += 1
                if espera > 1200:  # 60 s sin datos nuevos: se corta
                    break
                time.sleep(0.05)
        finally:
            f.close()

    resp = Response(chorro(), status=206 if rango else 200, mimetype=mime, direct_passthrough=True)
    resp.headers["Content-Length"] = str(final - inicio + 1)
    resp.headers["Accept-Ranges"] = "bytes"
    if rango:
        resp.headers["Content-Range"] = f"bytes {inicio}-{final}/{total}"
    return resp


def _servir(vid, tipo, estricto=False):
    if len(vid) != 11 or not all(ch.isalnum() or ch in "-_" for ch in vid):
        abort(404)
    if not estricto:
        # Si ya esta descargada, suena desde tu carpeta (funciona sin internet)
        local = _archivo_descargado(vid, tipo)
        if local:
            return send_file(local, mimetype=MIMES[local.suffix], conditional=True, max_age=86400)
    t = _iniciar(vid, tipo)
    t.empezo.wait(90)
    if t.vivo:
        if estricto:
            raise RuntimeError("en_vivo")
        return redirect(f"/api/vivo/{vid}" + ("?video=1" if tipo == "video" else ""))
    if t.archivo:
        return send_file(t.archivo, mimetype=MIMES[t.archivo.suffix], conditional=True, max_age=86400)
    if t.tmp and t.total and not t.error and not t.fin.is_set():
        ext = Path(t.tmp.replace(".part", "")).suffix
        try:
            return _servir_mientras_baja(t, MIMES.get(ext, "audio/mp4"))
        except OSError:
            t.fin.wait(60)  # justo termino y cambio de nombre: se manda el archivo final
            if t.archivo:
                return send_file(t.archivo, mimetype=MIMES[t.archivo.suffix], conditional=True, max_age=86400)
    t.fin.wait(900)  # video: hay que esperar a que se una imagen y sonido
    if t.archivo:
        return send_file(t.archivo, mimetype=MIMES[t.archivo.suffix], conditional=True, max_age=86400)
    if estricto:
        raise RuntimeError("sin archivo")
    abort(502)


@app.get("/api/audio/<vid>")
def audio(vid):
    a = request.args
    tipo = {"max": "audiomax", "baja": "audiobaja"}.get(a.get("cal"), "audio")
    if a.get("musica") and len(vid) == 11 and not _archivo_descargado(vid, "audio"):
        # Modo "solo audio": la cancion sin el relleno del video, si existe
        v = _version_musica(vid, a.get("titulo", ""), a.get("canal", ""), float(a.get("duracion") or 0))
        if v.get("musica"):
            try:
                return _servir(v["musica"], tipo, estricto=True)
            except Exception:
                pass  # si falla, suena la del video
    if tipo != "audio" and not _archivo_descargado(vid, "audio"):   # descargada: suena tu archivo
        try:
            return _servir(vid, tipo, estricto=True)
        except Exception:
            pass  # si esa calidad falla, suena la normal
    return _servir(vid, "audio")


@app.get("/api/video/<vid>")
def video(vid):
    return _servir(vid, "video")


# ------------------------------------------------------------------
# Celular: la IMAGEN del video (sin sonido) se pide a YouTube por pedazos, solo lo que se ve.
# Asi empieza al instante, adelantar no espera a que baje y se puede ver en 2K, 4K u 8K.
# ------------------------------------------------------------------
_formatos = {}  # id -> (momento, info de yt-dlp)


def _info_formatos(vid):
    guardado = _formatos.get(vid)
    if guardado and time.time() - guardado[0] < 2 * 3600:   # las direcciones de YouTube duran unas 6 h
        return guardado[1]
    opts = dict(BASE_OPTS, extractor_args={"youtube": {"player_client": ["visionos"]}})
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False)
    _formatos[vid] = (time.time(), info)
    return info


def _calidad_de(f):
    """La "p" de un formato: el lado CORTO (asi un video vertical 1080x1920 es 1080p)."""
    lados = [x for x in (f.get("width"), f.get("height")) if x]
    return min(lados) if lados else 0


def _imagenes(info):
    return [f for f in info.get("formats") or []
            if f.get("protocol") == "https" and f.get("vcodec") not in (None, "none")
            and f.get("acodec") in (None, "none") and f.get("filesize") and f.get("url")]


def _elegir_imagen(info, h):
    """La mejor imagen que no pase de h. Hasta 1080p: H.264 (lo lee cualquier celular);
    mas arriba: VP9 y si no hay, AV1 (el 8K solo existe en AV1)."""
    todas = _imagenes(info)
    if not todas:
        return None
    validas = [f for f in todas if _calidad_de(f) <= h] or todas

    def preferencia(f):
        c = str(f.get("vcodec"))
        if c.startswith("avc1"):
            p = 3 if _calidad_de(f) <= 1080 else 0
        elif c.startswith(("vp9", "vp09")):
            p = 2
        elif c.startswith("av01"):
            p = 1
        else:
            p = 0
        return (_calidad_de(f), p, f.get("fps") or 0)

    return max(validas, key=preferencia)


def _pedazos_remotos(url, cabeceras, inicio, final):
    """Pide a YouTube los bytes inicio..final en pedazos, varios a la vez (rapido aun en 8K)."""
    from collections import deque
    from concurrent.futures import ThreadPoolExecutor

    def bajar(a, b):
        for intento in range(3):
            try:
                req = urllib.request.Request(url, headers={**cabeceras, "Range": f"bytes={a}-{b}"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    return r.read()
            except Exception:
                if intento == 2:
                    raise
                time.sleep(0.4)

    rangos, a, tam = [], inicio, 512 * 1024   # el primer pedazo chico: la imagen sale antes
    while a <= final:
        b = min(a + tam - 1, final)
        rangos.append((a, b))
        a, tam = b + 1, 4 << 20
    pool = ThreadPoolExecutor(4)
    cola = deque()
    siguientes = iter(rangos)
    try:
        for r in siguientes:
            cola.append(pool.submit(bajar, *r))
            if len(cola) >= 4:
                break
        while cola:
            datos = cola.popleft().result()
            r = next(siguientes, None)
            if r:
                cola.append(pool.submit(bajar, *r))
            yield datos
    finally:   # dejaron de mirar (adelantaron o cambiaron de video): se deja de pedir
        for c in cola:
            c.cancel()
        pool.shutdown(wait=False, cancel_futures=True)


def _respuesta_remota(url, cabeceras, inicio, final, total, mime, parcial=True):
    resp = Response(_pedazos_remotos(url, cabeceras, inicio, final), status=206 if parcial else 200,
                    mimetype=mime, direct_passthrough=True)
    resp.headers["Content-Length"] = str(final - inicio + 1)
    resp.headers["Accept-Ranges"] = "bytes"
    if parcial:
        resp.headers["Content-Range"] = f"bytes {inicio}-{final}/{total}"
    return resp


def _id_valido(vid):
    return len(vid) == 11 and all(ch.isalnum() or ch in "-_" for ch in vid)


@app.get("/api/calidades/<vid>")
def calidades(vid):
    """Las calidades que tiene este video (para el menu del celular), de mayor a menor."""
    if not _id_valido(vid):
        abort(404)
    try:
        info = _info_formatos(vid)
    except Exception:
        return jsonify([])
    return jsonify(sorted({_calidad_de(f) for f in _imagenes(info) if _calidad_de(f) >= 144}, reverse=True))


@app.get("/api/imagen/<vid>")
def imagen(vid):
    """Solo la imagen del video (sin sonido) en la calidad pedida (?h=1080). La usa el celular."""
    if not _id_valido(vid):
        abort(404)
    h = max(144, min(request.args.get("h", 1080, type=int), 4320))
    try:
        info = _info_formatos(vid)
    except Exception:
        abort(502)
    if info.get("is_live"):
        abort(404)
    f = _elegir_imagen(info, h)
    if not f:
        abort(502)
    total = int(f["filesize"])
    inicio, final = 0, total - 1
    rango = re.match(r"bytes=(\d*)-(\d*)", request.headers.get("Range", ""))
    if rango:
        if rango.group(1):
            inicio = int(rango.group(1))
            if rango.group(2):
                final = min(int(rango.group(2)), total - 1)
        elif rango.group(2):
            inicio = max(0, total - int(rango.group(2)))
    if inicio >= total:
        return Response(status=416, headers={"Content-Range": f"bytes */{total}"})
    mime = "video/webm" if f.get("ext") == "webm" else "video/mp4"
    resp = _respuesta_remota(f["url"], dict(f.get("http_headers") or {}), inicio, final, total, mime, bool(rango))
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["X-Calidad"] = str(_calidad_de(f))
    return resp


_procesos_vivo = set()


def _info_vivo(vid, formato):
    url = f"https://www.youtube.com/watch?v={vid}"
    opts = dict(BASE_OPTS, format=formato)
    try:
        rapida = dict(opts, extractor_args={"youtube": {"player_client": ["visionos"]}})
        with yt_dlp.YoutubeDL(rapida) as y:
            return y.extract_info(url, download=False)
    except Exception:
        with yt_dlp.YoutubeDL(opts) as y:
            return y.extract_info(url, download=False)


@app.get("/api/vivo/<vid>")
def vivo(vid):
    """Transmision EN VIVO: se pasa directo (como una radio), sin guardar nada.
    ffmpeg se cierra apenas se deja de escuchar."""
    if len(vid) != 11 or not all(ch.isalnum() or ch in "-_" for ch in vid):
        abort(404)
    if not FFMPEG:
        abort(501)  # Android: todavia no
    con_video = request.args.get("video") == "1"
    formato = "bestvideo[height<=1080][vcodec^=avc1]+bestaudio/best[height<=1080]" if con_video else "bestaudio/best"
    try:
        info = _info_vivo(vid, formato)
    except Exception:
        abort(502)
    urls = [f["url"] for f in (info.get("requested_formats") or [info]) if f.get("url")]
    if not urls:
        abort(502)
    fmp4 = ["-f", "mp4", "-movflags", "frag_keyframe+empty_moov+default_base_moof"]
    if con_video and len(urls) == 2:
        args = ["-i", urls[0], "-i", urls[1], "-map", "0:v", "-map", "1:a", "-c", "copy", "-bsf:a", "aac_adtstoasc", *fmp4]
        mime = "video/mp4"
    elif con_video:
        args = ["-i", urls[0], "-c", "copy", "-bsf:a", "aac_adtstoasc", *fmp4]
        mime = "video/mp4"
    else:
        args = ["-i", urls[0], "-vn", "-c:a", "copy", "-f", "adts"]
        mime = "audio/aac"
    proc = subprocess.Popen(
        [FFMPEG, "-loglevel", "error", *args, "pipe:1"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    _procesos_vivo.add(proc)

    def chorro():
        try:
            while True:
                pedazo = proc.stdout.read(16384)
                if not pedazo:
                    break
                yield pedazo
        finally:  # se dejo de escuchar (o termino la transmision): se apaga ffmpeg
            proc.kill()
            _procesos_vivo.discard(proc)

    return Response(chorro(), mimetype=mime, headers={"Cache-Control": "no-store"})


@atexit.register
def _apagar_vivos():
    for proc in list(_procesos_vivo):
        proc.kill()


@app.post("/api/preparar")
def preparar():
    """Prepara canciones por adelantado (las primeras de una busqueda, la que señalas con el mouse)."""
    for c in (request.get_json(silent=True) or {}).get("canciones", [])[:5]:
        vid = c.get("id", "")
        if len(vid) != 11 or not all(ch.isalnum() or ch in "-_" for ch in vid):
            continue
        threading.Thread(target=_preparar_una, args=(c,), daemon=True).start()
    return Response(status=204)


def _preparar_una(c):
    vid = c["id"]
    if _archivo_descargado(vid, "audio"):
        return
    destino = vid
    if c.get("musica"):
        try:
            v = _version_musica(vid, c.get("titulo", ""), c.get("canal", ""), float(c.get("duracion") or 0))
            destino = v.get("musica") or vid
        except Exception:
            pass
    tipo = {"max": "audiomax", "baja": "audiobaja"}.get(c.get("cal"), "audio")
    if _buscar_en_cache(destino, tipo) or (destino, tipo) in _en_curso:
        return
    if not _previas.acquire(timeout=120):
        return
    try:
        t = _iniciar(destino, tipo)
        t.fin.wait(300)
    finally:
        _previas.release()


# ------------------------------------------------------------------
# Descargas: guardar en la PC lo que te gusta (MP3 o video MP4)
# ------------------------------------------------------------------
CARPETAS = {
    "audio": Path(os.environ.get("MUSICAFV_MUSICA") or Path.home() / "Music" / "MusicaFV"),
    "video": Path(os.environ.get("MUSICAFV_VIDEOS")
                  or Path.home() / ("Movies" if sys.platform == "darwin" else "Videos") / "MusicaFV"),
}
BIBLIOTECA = DATOS / "biblioteca.json"
_bib_lock = threading.Lock()
_trabajos = {}  # "id:tipo" -> {"estado": "bajando" | "listo" | "error", "titulo": ...}


def _leer_biblioteca():
    try:
        return json.loads(BIBLIOTECA.read_text(encoding="utf-8"))
    except Exception:
        return []


def _guardar_biblioteca(items):
    BIBLIOTECA.parent.mkdir(parents=True, exist_ok=True)
    tmp = BIBLIOTECA.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(BIBLIOTECA)


def _archivo_descargado(vid, tipo):
    for item in _leer_biblioteca():
        if item["id"] == vid and item["tipo"] == tipo:
            f = Path(item["archivo"])
            return f if f.exists() else None
    return None


def _nombre_seguro(texto):
    limpio = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", texto).strip(" .")
    return (limpio or "cancion")[:120]


def _ffmpeg(*args):
    subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", *args],
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        timeout=900,
    )


CALIDADES = {
    # audio: MP3 (PC, con ffmpeg) con estos kbps, "m4a" = sin convertir; en el celular "alta" o "ahorro"
    "audio": ("320", "256", "192", "128", "m4a", "alta", "ahorro", "max"),
    "video": ("1080", "720", "480", "360"),
}


def _bajar_a_medida(vid, tipo, calidad):
    """Descarga con otra calidad: se baja aparte (no toca lo que se usa para escuchar)."""
    url = f"https://www.youtube.com/watch?v={vid}"
    base = CACHE / f"{vid}.dl{calidad}"
    opts = dict(BASE_OPTS, noprogress=True, ffmpeg_location=FFMPEG, merge_output_format="mp4",
                extractor_args={"youtube": {"player_client": ["visionos"]}})

    def bajar(formato, destino):
        for f in CACHE.glob(destino.name + ".*"):
            f.unlink(missing_ok=True)
        try:
            with yt_dlp.YoutubeDL(dict(opts, format=formato, outtmpl=str(destino) + ".%(ext)s")) as y:
                y.download([url])
        except Exception:
            with yt_dlp.YoutubeDL(dict(opts, format=formato, outtmpl=str(destino) + ".%(ext)s", extractor_args={})) as y:
                y.download([url])
        hechos = [f for f in CACHE.glob(destino.name + ".*") if f.suffix in (".m4a", ".mp4", ".webm") and f.stat().st_size]
        if not hechos:
            raise RuntimeError("no se pudo bajar")
        return hechos[0]

    if tipo == "audio":  # "ahorro": la version liviana de YouTube (~50 kbps)
        return bajar("ba[ext=m4a][abr<80]/ba[ext=m4a]", base)
    alto = int(calidad)
    if FFMPEG:
        return bajar(f"bv*[vcodec^=avc1][height<={alto}]+ba[ext=m4a]/b[ext=mp4][height<={alto}]/b[height<={alto}]/b", base)
    # Celular: imagen y sonido por separado y Android los une (sin volver a codificar)
    solo = bajar(f"bv[vcodec^=avc1][height<={alto}][ext=mp4][protocol=https]/bv[vcodec^=avc1][height<={alto}][ext=mp4]", CACHE / f"{vid}.dl{calidad}v")
    son = bajar("ba[ext=m4a]", CACHE / f"{vid}.dl{calidad}a")
    final = CACHE / f"{vid}.dl{calidad}.mp4"
    try:
        from java import jclass  # Chaquopy: llama a Kotlin
        jclass("io.github.lck1ng.musicafv.Unir").unir(str(solo), str(son), str(final))
    finally:
        solo.unlink(missing_ok=True)
        son.unlink(missing_ok=True)
    return final


def _hacer_descarga(c, tipo, calidad=""):
    clave = f"{c['id']}:{tipo}"
    aparte = None
    try:
        origen = None
        if (tipo == "audio" and calidad == "ahorro") or (tipo == "video" and calidad in ("720", "480", "360")):
            origen = aparte = _bajar_a_medida(c["id"], tipo, calidad)
        # MP3 320/256 y "max": se parte de la mejor que tiene YouTube (Opus ~160 kbps)
        fuente = "audiomax" if calidad in ("320", "256", "max") else "audio"
        if not origen and tipo == "audio":  # el MP3 se guarda en "version musica" (sin el relleno del video)
            try:
                v = _version_musica(c["id"], c.get("titulo", ""), c.get("canal", ""), float(c.get("duracion") or 0))
                if v.get("musica"):
                    origen = _descargar(v["musica"], fuente)
            except Exception:
                origen = None
        if not origen and tipo == "audio" and fuente != "audio":
            try:
                origen = _descargar(c["id"], fuente)
            except Exception:
                origen = None
        origen = origen or _descargar(c["id"], tipo)
        if not origen:
            raise RuntimeError("no se pudo bajar")
        carpeta = CARPETAS[tipo]
        carpeta.mkdir(parents=True, exist_ok=True)
        sin_convertir = tipo == "audio" and (not FFMPEG or (calidad == "m4a" and origen.suffix == ".m4a"))
        ext = (origen.suffix if sin_convertir else ".mp3") if tipo == "audio" else ".mp4"
        destino = carpeta / f"{_nombre_seguro(c['titulo'])}{ext}"
        if destino.exists():
            destino = carpeta / f"{_nombre_seguro(c['titulo'])} ({c['id']}){ext}"
        meta = ["-metadata", f"title={c['titulo']}", "-metadata", f"artist={c.get('canal', '')}",
                "-metadata", "comment=Descargado con MusicaFV"]
        if not FFMPEG or sin_convertir:  # se copia tal cual y se le ponen titulo, artista y caratula
            _copiar_con_etiquetas(origen, destino, c)
        elif tipo == "audio":
            portada = CACHE / f"{c['id']}.portada.jpg"
            try:
                req = urllib.request.Request(f"https://i.ytimg.com/vi/{c['id']}/hqdefault.jpg",
                                             headers={"User-Agent": "Mozilla/5.0"})
                portada.write_bytes(urllib.request.urlopen(req, timeout=15).read())
                con_portada = ["-i", str(portada), "-map", "0:a", "-map", "1:v", "-c:v", "mjpeg",
                               "-disposition:v", "attached_pic", "-metadata:s:v", "title=Album cover",
                               "-metadata:s:v", "comment=Cover (front)"]
            except Exception:
                con_portada = ["-map", "0:a"]
            _ffmpeg("-i", str(origen), *con_portada, "-c:a", "libmp3lame", "-b:a", (calidad if calidad in ("320", "192", "128") else "256") + "k",
                    "-id3v2_version", "3", *meta, str(destino))
            portada.unlink(missing_ok=True)
        else:
            _ffmpeg("-i", str(origen), "-map", "0", "-c", "copy", *meta, str(destino))
        with _bib_lock:
            items = [i for i in _leer_biblioteca() if not (i["id"] == c["id"] and i["tipo"] == tipo)]
            items.insert(0, {
                "id": c["id"], "tipo": tipo, "titulo": c["titulo"], "canal": c.get("canal", ""),
                "duracion": c.get("duracion", 0), "miniatura": c.get("miniatura", ""),
                "archivo": str(destino), "fecha": time.strftime("%Y-%m-%d %H:%M"),
            })
            _guardar_biblioteca(items)
        _trabajos[clave] = {"estado": "listo", "titulo": c["titulo"], "tipo": tipo}
    except Exception:
        _trabajos[clave] = {"estado": "error", "titulo": c.get("titulo", ""), "tipo": tipo}
    finally:
        if aparte:
            aparte.unlink(missing_ok=True)


def _copiar_con_etiquetas(origen, destino, c):
    shutil.copyfile(origen, destino)
    try:
        from mutagen.mp4 import MP4, MP4Cover

        m = MP4(str(destino))
        m["©nam"] = c["titulo"]
        m["©ART"] = c.get("canal", "")
        m["©cmt"] = "Descargado con MusicaFV"
        try:
            req = urllib.request.Request(f"https://i.ytimg.com/vi/{c['id']}/hqdefault.jpg",
                                         headers={"User-Agent": "Mozilla/5.0"})
            m["covr"] = [MP4Cover(urllib.request.urlopen(req, timeout=15).read(), MP4Cover.FORMAT_JPEG)]
        except Exception:
            pass
        m.save()
    except Exception:
        pass  # sin etiquetas igual suena


@app.post("/api/descargar")
def descargar():
    datos = request.get_json(silent=True) or {}
    c, tipo = datos.get("cancion") or {}, datos.get("tipo")
    calidad = str(datos.get("calidad") or "")
    vid = c.get("id", "")
    if tipo not in CARPETAS or len(vid) != 11 or not all(ch.isalnum() or ch in "-_" for ch in vid):
        abort(400)
    clave = f"{vid}:{tipo}"
    if _trabajos.get(clave, {}).get("estado") == "bajando":
        return jsonify({"ok": True})
    if _archivo_descargado(vid, tipo):
        return jsonify({"ok": True, "ya": True})
    _trabajos[clave] = {"estado": "bajando", "titulo": c.get("titulo", ""), "tipo": tipo}
    if calidad not in CALIDADES.get(tipo, ()):
        calidad = ""
    threading.Thread(target=_hacer_descarga, args=(c, tipo, calidad), daemon=True).start()
    return jsonify({"ok": True})


@app.get("/api/descargas")
def descargas():
    items = [i for i in _leer_biblioteca() if Path(i["archivo"]).exists()]
    return jsonify({"items": items, "trabajos": _trabajos})


@app.post("/api/descargas/borrar")
def borrar_descarga():
    datos = request.get_json(silent=True) or {}
    with _bib_lock:
        items = _leer_biblioteca()
        for i in items:
            if i["id"] == datos.get("id") and i["tipo"] == datos.get("tipo"):
                Path(i["archivo"]).unlink(missing_ok=True)
        _guardar_biblioteca([i for i in items if not (i["id"] == datos.get("id") and i["tipo"] == datos.get("tipo"))])
    _trabajos.pop(f"{datos.get('id')}:{datos.get('tipo')}", None)
    return jsonify({"ok": True})


@app.post("/api/copia")
def guardar_copia():
    """Copia de seguridad (favoritos, listas, racha...): se guarda en Documentos/MusicaFV y se abre la carpeta."""
    d = request.get_json(silent=True) or {}
    texto, nombre = d.get("texto", ""), d.get("nombre", "")
    if ANDROID or not texto or len(texto) > 40_000_000 or not re.fullmatch(r"MusicaFV-copia-[0-9-]{10}\.json", nombre):
        return jsonify({"ok": False}), 400
    carpeta = Path(os.environ.get("MUSICAFV_COPIAS") or Path.home() / "Documents" / "MusicaFV")
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / nombre
    destino.write_text(texto, encoding="utf-8")
    try:
        if os.name == "nt":
            subprocess.Popen(["explorer", "/select,", str(destino)])
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(carpeta)])
    except Exception:
        pass
    return jsonify({"ok": True, "ruta": str(destino)})


@app.post("/api/abrir-carpeta")
def abrir_carpeta():
    tipo = (request.get_json(silent=True) or {}).get("tipo", "audio")
    carpeta = CARPETAS.get(tipo, CARPETAS["audio"])
    carpeta.mkdir(parents=True, exist_ok=True)
    if ANDROID:
        return jsonify({"ok": False})
    if os.name == "nt":
        os.startfile(carpeta)
    else:  # Mac: open / Linux: xdg-open
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(carpeta)])
    return jsonify({"ok": True})


# ------------------------------------------------------------------
# "Version musica": la cancion sola, sin el relleno del video (intros, escenas)
#  1) YouTube Music: la version oficial de audio de la misma cancion
#  2) Si no hay: SponsorBlock marca las partes sin musica para saltarlas
# ------------------------------------------------------------------
VERSIONES = DATOS / "versiones.json"
_ver_lock = threading.Lock()
_ver_locks = {}


def _normalizar(t):
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    t = re.sub(r"\(.*?\)|\[.*?\]", " ", t)
    return re.findall(r"[a-z0-9]+", t)


def _segundos(txt):
    try:
        partes = [int(x) for x in txt.split(":")]
        return sum(v * 60 ** i for i, v in enumerate(reversed(partes)))
    except ValueError:
        return 0


def _ytmusic_canciones(q):
    return _ytmusic_pagina(q)[0]


def _ytmusic_pagina(q, sig=None):
    """Canciones de YouTube Music y la ficha para pedir mas (sig)."""
    cuerpo = {
        "context": {"client": {"clientName": "WEB_REMIX", "clientVersion": "1.20251201.01.00", "hl": "es"}},
    }
    if sig:
        cuerpo["continuation"] = sig
    else:
        cuerpo["query"] = q
        cuerpo["params"] = "EgWKAQIIAWoKEAkQBRAKEAMQBA=="  # filtro: solo canciones
    req = urllib.request.Request(
        "https://music.youtube.com/youtubei/v1/search?prettyPrint=false",
        data=json.dumps(cuerpo).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0", "Origin": "https://music.youtube.com"},
    )
    datos = json.loads(urllib.request.urlopen(req, timeout=10).read())
    out = []

    def recorrer(n):
        if isinstance(n, dict):
            r = n.get("musicResponsiveListItemRenderer")
            if r:
                cols = r.get("flexColumns") or []

                def textos(i):
                    try:
                        return [x["text"] for x in cols[i]["musicResponsiveListItemFlexColumnRenderer"]["text"]["runs"]]
                    except Exception:
                        return []

                vid = (r.get("playlistItemData") or {}).get("videoId")
                info = textos(1)
                dur = next((t for t in reversed(info) if re.fullmatch(r"\d+(:\d\d){1,2}", t)), "")
                if vid:
                    try:
                        fotos = r["thumbnail"]["musicThumbnailRenderer"]["thumbnail"]["thumbnails"]
                        foto = re.sub(r"=w\d+-h\d+", "=w240-h240", fotos[-1]["url"])
                    except Exception:
                        foto = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
                    out.append({"id": vid, "titulo": "".join(textos(0)),
                                "artistas": "".join(info).split(" • ")[0], "duracion": _segundos(dur),
                                "artista_id": next((i for i in _todos(cols[1:2], "browseId") if i.startswith("UC")), ""),
                                "miniatura": foto})
                return
            for v in n.values():
                recorrer(v)
        elif isinstance(n, list):
            for v in n:
                recorrer(v)

    recorrer(datos)
    fichas = [c.get("continuation") for c in _todos(datos, "nextContinuationData")]
    return out, (fichas[0] if fichas and out else None)


def _sponsorblock_saltos(vid):
    prefijo = hashlib.sha256(vid.encode()).hexdigest()[:4]  # solo se envia un pedacito del codigo (privado)
    url = f"https://sponsor.ajay.app/api/skipSegments/{prefijo}?categories=%5B%22music_offtopic%22%5D"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "MusicaFV"})
        datos = json.loads(urllib.request.urlopen(req, timeout=8).read())
    except Exception:
        return []
    return [s["segment"] for d in datos if d.get("videoID") == vid for s in d.get("segments", [])]


def _version_musica(vid, titulo, canal, duracion):
    with _ver_lock:
        cache = _leer_json(VERSIONES, {})
        if vid in cache:
            return cache[vid]
        lock = _ver_locks.setdefault(vid, threading.Lock())
    with lock:
        cache = _leer_json(VERSIONES, {})
        if vid in cache:
            return cache[vid]
        palabras_video = set(_normalizar(f"{titulo} {canal}"))
        artista, cancion = _separar_titulo(titulo, canal)
        elegida = None
        try:
            q = f"{artista} {cancion}" if artista.lower() not in cancion.lower() else cancion
            for c in _ytmusic_canciones(q)[:6]:
                pal = _normalizar(c["titulo"])
                if not pal:
                    continue
                coincide = sum(p in palabras_video for p in pal) / len(pal)
                artistas = _normalizar(c["artistas"])
                mismo_artista = any(p in palabras_video for p in artistas if len(p) > 2)
                dur_ok = not duracion or not c["duracion"] or (duracion * 0.45 <= c["duracion"] <= duracion + 15)
                if coincide >= 0.75 and mismo_artista and dur_ok:
                    elegida = c
                    break
        except Exception:
            return {"musica": None, "saltos": [], "error": True}  # sin internet: no se guarda
        datos = {
            "musica": elegida["id"] if elegida and elegida["id"] != vid else None,
            "duracion": elegida["duracion"] if elegida else 0,
            "saltos": [] if elegida else _sponsorblock_saltos(vid),
        }
        with _ver_lock:
            cache = _leer_json(VERSIONES, {})
            cache[vid] = datos
            VERSIONES.parent.mkdir(parents=True, exist_ok=True)
            VERSIONES.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        return datos


def _leer_json(ruta, defecto):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:
        return defecto


@app.get("/api/version/<vid>")
def version_musica(vid):
    if len(vid) != 11:
        abort(404)
    a = request.args
    return jsonify(_version_musica(vid, a.get("titulo", ""), a.get("canal", ""), float(a.get("duracion") or 0)))


# ------------------------------------------------------------------
# Letras sincronizadas (LRCLIB, gratis y abierto: https://lrclib.net)
# ------------------------------------------------------------------
LETRAS = DATOS / "letras"
_RUIDO = re.compile(
    r"\b(official|oficial|music|video|videoclip|lyrics?|letras?|con letra|audio|visuali[sz]er|hd|hq|4k|remaster(ed)?|"
    r"en vivo|live|mv|clip|karaoke|cover|ac[uú]stico|acoustic|version|versi[oó]n|estreno|exclusivo|records?|"
    r"(19|20)\d\d)\b",
    re.I,
)


def _limpiar_titulo(t):
    t = re.sub(r"\(.*?\)|\[.*?\]|【.*?】|\{.*?\}|#\S+", " ", t)
    t = re.sub(r"\s(ft\.?|feat\.?|featuring|con)\s.*?(?=\s[-–—|/]\s|$)", " ", t, flags=re.I)
    t = re.sub(r"[^\w\s'&,.:!?¿¡\-–—|/]", " ", t)  # emojis y simbolos
    return re.sub(r"\s+", " ", t).strip()


def _separar_titulo(titulo, canal):
    t = _limpiar_titulo(titulo)
    partes = [p.strip(" -|\"'") for p in re.split(r"\s[-–—|/]\s|\s[-–—]|[-–—]\s|\s\|\s?|\|", t) if p.strip(" -|\"'")]
    partes = [p for p in (re.sub(r"\s+", " ", _RUIDO.sub(" ", p)).strip(" -|\"'.,") for p in partes) if p]
    canal_limpio = re.sub(r"\s*-\s*Topic$|VEVO$|\s*Official$|\s*Oficial$", "", canal or "", flags=re.I).strip()
    if len(partes) >= 2:
        artista, cancion = partes[0], partes[1]
    else:
        artista = canal_limpio
        cancion = partes[0] if partes else t
    artista = re.split(r"\s(x|&|,|y|and)\s|,", artista, maxsplit=1)[0].strip()
    return artista, cancion


def _palabras(t):
    import unicodedata

    t = unicodedata.normalize("NFKD", (t or "").lower())
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    return {w for w in re.findall(r"[a-z0-9]+", t) if len(w) > 1}


def _lrclib(params, timeout=10):
    url = "https://lrclib.net/api/search?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "MusicaFV (https://github.com/LCk1ng/mi-musica)"})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())


def _elegir_letra(resultados, duracion, titulo=""):
    """La mejor: que el nombre de la cancion aparezca en el titulo del video, con tiempos y de duracion parecida."""
    palabras_titulo = _palabras(titulo)

    def coincide(r):
        nombre = _palabras(r.get("trackName"))
        if not nombre or not palabras_titulo:
            return 1.0
        return len(nombre & palabras_titulo) / len(nombre)

    def delta(r):
        return abs((r.get("duration") or 0) - duracion) if duracion and r.get("duration") else 0

    def mismo_artista(r):
        return bool(_palabras(r.get("artistName")) & palabras_titulo) or not palabras_titulo

    def puntaje(r):
        d = delta(r)
        return (0 if mismo_artista(r) else 1, 0 if r.get("syncedLyrics") else 1, round(-coincide(r), 1), d if d <= 20 else 100 + d)

    buenos = [r for r in resultados if (r.get("syncedLyrics") or r.get("plainLyrics")) and not r.get("instrumental")]
    buenos = [r for r in buenos if coincide(r) >= 0.5]  # otra cancion que solo se parece: no sirve
    # dura muy distinto = es otra cancion (o un mix): fuera. Otro artista solo si dura casi igual
    buenos = [r for r in buenos if delta(r) <= max(60, 0.3 * duracion)]
    buenos = [r for r in buenos if mismo_artista(r) or delta(r) <= 3]
    return min(buenos, key=puntaje) if buenos else None


def _buscar_letra(titulo, canal, duracion, texto="", exacto=None):
    """Prueba varias formas de buscar (como esta, al reves, solo la cancion, el titulo entero)."""
    artista, cancion = _separar_titulo(titulo, canal)
    intentos = []
    if exacto and not texto:  # nombre y artista exactos de la ficha "Musica" de YouTube: lo mas seguro
        intentos.append({"track_name": exacto["cancion"], "artist_name": exacto["artista"]})
    if texto:
        intentos.append({"q": texto})
        referencia = texto
    else:
        referencia = f"{titulo} {canal}"
        if artista and cancion:
            intentos.append({"track_name": cancion, "artist_name": artista})
            otro = re.split(r"\s(x|&|,|y|and)\s|,", cancion, maxsplit=1)[0].strip()
            intentos.append({"track_name": artista, "artist_name": otro})  # "Cancion - Artista"
        intentos.append({"q": f"{artista} {cancion}".strip()})
        intentos.append({"q": cancion})
        if artista and artista.lower() not in (canal or "").lower():
            intentos.append({"q": artista})  # a veces el "artista" es en realidad la cancion
        corto = " ".join(cancion.split()[:4])
        if corto != cancion:
            intentos.append({"q": f"{artista} {corto}".strip()})
        limpio = re.sub(r"\s+", " ", _RUIDO.sub(" ", _limpiar_titulo(titulo))).strip()
        if limpio and limpio.lower() != cancion.lower():
            intentos.append({"q": limpio})
    elegida, fallos = None, 0
    for params in intentos:
        try:
            candidata = _elegir_letra(_lrclib(params), duracion, referencia)
        except Exception:
            fallos += 1
            continue
        if candidata and (not elegida or (candidata.get("syncedLyrics") and not elegida.get("syncedLyrics"))):
            elegida = candidata
        if elegida and elegida.get("syncedLyrics"):
            break  # con tiempos: listo; si no, se sigue buscando una mejor
    return elegida, artista, cancion, fallos == len(intentos)


def _letra_ytmusic(vid):
    """Letra de YouTube Music (de LyricFind o Musixmatch, sin tiempos) y de donde viene."""
    datos = _yt("next", {"videoId": vid}, musica=True)
    ids = [b for b in _todos(datos, "browseId") if str(b).startswith("MPLYt")]
    if not ids:
        return None
    hoja = next(iter(_todos(_yt("browse", {"browseId": ids[0]}, musica=True), "musicDescriptionShelfRenderer")), None)
    if not hoja:
        return None
    texto = "".join(r.get("text", "") for r in (hoja.get("description") or {}).get("runs", [])).replace("\r", "").strip()
    fuente = "".join(r.get("text", "") for r in (hoja.get("footer") or {}).get("runs", [])).strip()
    return {"texto": texto, "fuente": fuente.replace("Fuente:", "").replace("Source:", "").strip()} if texto else None


def _musica_de(vid):
    guardado = _detalles.get(vid)
    if guardado:
        return guardado[1].get("musica")
    try:
        return _ficha_musica(_yt("next", {"videoId": vid}))
    except Exception:
        return None


@app.get("/api/letra/<vid>")
def letra(vid):
    if len(vid) != 11 or not all(ch.isalnum() or ch in "-_" for ch in vid):
        abort(404)
    LETRAS.mkdir(parents=True, exist_ok=True)
    guardada = LETRAS / f"{vid}.json"
    texto = request.args.get("buscar", "").strip()[:150]
    if guardada.exists() and not texto:
        try:
            viejo = json.loads(guardada.read_text(encoding="utf-8"))
            # "No encontre" se vuelve a intentar despues de 1 dia (LRCLIB suma letras todos los dias)
            if viejo.get("sincronizada") or viejo.get("simple") or time.time() - guardada.stat().st_mtime < 86400:
                return jsonify(viejo)
        except Exception:
            pass
    titulo = request.args.get("titulo", "")
    canal = request.args.get("canal", "")
    duracion = float(request.args.get("duracion") or 0)
    # buscada a mano: puede ser otra version (en vivo, mas larga): no se descarta por la duracion
    exacto = None if texto else _musica_de(vid)
    # Se prefiere la letra medida sobre la cancion de estudio (la app la acomoda sola al video)
    ver = _leer_json(VERSIONES, {}).get(vid) or {}
    objetivo = float(ver["duracion"]) if ver.get("musica") and ver.get("duracion") else duracion
    elegida, artista, cancion, sin_internet = _buscar_letra(titulo, canal, 0 if texto else objetivo, texto, exacto)
    if sin_internet:
        return jsonify({"error": "sin conexion"})  # no se guarda: se reintenta luego
    fuente = "LRCLIB" if elegida else ""
    if not elegida and not texto and request.args.get("ytm") != "0":
        try:  # respaldo: la letra que muestra YouTube Music
            yt = _letra_ytmusic(vid)
        except Exception:
            yt = None
        if yt:
            elegida = {"plainLyrics": yt["texto"], "trackName": (exacto or {}).get("cancion") or cancion,
                       "artistName": (exacto or {}).get("artista") or artista}
            fuente = f"YouTube Music · {yt['fuente']}" if yt["fuente"] else "YouTube Music"
    if texto and not elegida:
        return jsonify({"nada": True, "buscado": texto})  # busqueda a mano sin suerte: no borra la que habia
    datos = {
        "sincronizada": (elegida or {}).get("syncedLyrics") or "",
        "simple": (elegida or {}).get("plainLyrics") or "",
        "cancion": (elegida or {}).get("trackName") or cancion,
        "artista": (elegida or {}).get("artistName") or artista,
        "duracion": (elegida or {}).get("duration") or 0,
        "fuente": fuente,
    }
    guardada.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    return jsonify(datos)


# ---------- Busqueda por voz (PC; en el celular la hace Android) ----------
def _voz():
    if ANDROID:
        return None
    try:
        import voz
    except Exception:
        return None
    voz.configurar(CACHE)
    return voz


@app.route("/api/voz")
def voz_estado():
    v = _voz()
    return jsonify(v.info() if v else {"disponible": False})


@app.route("/api/voz/preparar", methods=["POST"])
def voz_preparar():
    v = _voz()
    if not v:
        return jsonify({"disponible": False}), 501
    v.preparar()
    return jsonify(v.info())


@app.route("/api/voz/escuchar", methods=["POST"])
def voz_escuchar():
    v = _voz()
    if not v:
        return jsonify({"error": "no disponible"}), 501
    try:
        return jsonify({"texto": v.escuchar()})
    except Exception as ex:
        msg = str(ex)
        if "falta preparar" in msg:
            return jsonify({"error": "falta preparar"}), 409
        return jsonify({"error": "No se pudo usar el micrófono. Revisa que esté conectado y permitido."}), 500


@app.route("/api/voz/parar", methods=["POST"])
def voz_parar():
    v = _voz()
    if v:
        v.parar()
    return jsonify({"ok": True})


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
