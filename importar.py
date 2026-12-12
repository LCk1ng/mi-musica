"""Importar playlists de otras apps (Spotify, YouTube Music, SoundCloud, Deezer, Apple Music o una lista en texto).

Solo enlaces PUBLICOS o compartidos: nunca se entra a la cuenta del usuario ni se piden contrasenias.
Cada cancion se busca en YouTube Music y se compara nombre + artista + duracion para que sea LA MISMA
grabacion (no otra cancion que se llama igual):
  - segura:  coinciden las tres cosas -> entra sola a la lista
  - dudosa:  algo no cuadra (otra duracion, otra version) -> el usuario elige entre 2-3 opciones
  - no:      no hay ninguna confiable -> no se agrega
"""
import csv
import io
import json
import re
import ssl
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

try:   # certificados al dia (Spotify usa una raiz que Python de Windows a veces no trae)
    import certifi
    _CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    _CTX = ssl.create_default_context()

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept-Language": "es-419,es;q=0.9"}
MAX_CANCIONES = 500


def _bajar(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
        return r.read().decode("utf-8", "replace"), r.geturl()


def _cancion(titulo, artista, duracion=0, id_yt="", isrc=""):
    return {"titulo": (titulo or "").strip(), "artista": (artista or "").strip(),
            "duracion": int(round(duracion or 0)), "id_yt": id_yt, "isrc": isrc}


# ---------------------------------------------------------------- leer la playlist de cada app

def servicio_de(url):
    h = urllib.parse.urlparse(url).netloc.lower()
    if url.startswith("spotify:") or "spotify." in h or "spotify.link" in h:
        return "spotify"
    if "youtube." in h or "youtu.be" in h:
        return "youtube"
    if "soundcloud." in h or "on.soundcloud" in h:
        return "soundcloud"
    if "deezer." in h:
        return "deezer"
    if "music.apple." in h or "itunes.apple." in h:
        return "apple"
    return ""


def _spotify(url):
    if url.startswith("spotify:"):
        _, tipo, sid = url.split(":")[:3]
    else:
        if "spotify.link" in url:   # enlace corto de la app: se sigue hasta el real
            _, url = _bajar(url)
        m = re.search(r"/(playlist|album|track)/([A-Za-z0-9]{10,})", url)
        if not m:
            raise ValueError("No reconozco ese enlace de Spotify")
        tipo, sid = m.groups()
    html, _ = _bajar(f"https://open.spotify.com/embed/{tipo}/{sid}")
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.S)
    if not m:
        raise ValueError("Spotify no mostró la playlist (¿es privada?)")
    ent = json.loads(m.group(1))["props"]["pageProps"]["state"]["data"]["entity"]
    pistas = ent.get("trackList") or []
    if tipo == "track" and not pistas:
        pistas = [{"title": ent.get("name") or ent.get("title"), "subtitle": ", ".join(a.get("name", "") for a in ent.get("artists") or []),
                   "duration": ent.get("duration")}]
    canciones = [_cancion(p.get("title"), p.get("subtitle"), (p.get("duration") or 0) / 1000) for p in pistas if p.get("title")]
    aviso = ""
    if len(canciones) >= 100 and tipo == "playlist":
        aviso = ("Spotify solo deja ver las primeras 100 canciones sin entrar a tu cuenta. "
                 "Si tu playlist tiene más, usa «Pegar lista» con el archivo que da Exportify (exportify.app).")
    return {"nombre": ent.get("name") or ent.get("title") or "Spotify", "canciones": canciones, "aviso": aviso}


def _youtube(url, ydl):
    info = ydl.extract_info(url, download=False, process=False)
    entradas = list(info.get("entries") or [])[:MAX_CANCIONES] if info.get("entries") is not None else [info]
    canciones = []
    for e in entradas:
        vid = e.get("id") or ""
        if len(vid) != 11:
            continue
        c = _cancion(e.get("title"), e.get("channel") or e.get("uploader"), e.get("duration") or 0, id_yt=vid)
        miniaturas = e.get("thumbnails") or []
        c["miniatura"] = miniaturas[-1]["url"] if miniaturas else f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"
        canciones.append(c)
    return {"nombre": info.get("title") or "YouTube", "canciones": canciones, "aviso": ""}


def _soundcloud(url, ydl):
    info = ydl.extract_info(url, download=False, process=False)
    enlaces = [e.get("url") for e in (info.get("entries") or [])][:MAX_CANCIONES] if info.get("entries") is not None else [url]

    def una(u):
        slug = urllib.parse.urlparse(u or "").path.strip("/").split("/")
        if "api" in urllib.parse.urlparse(u or "").netloc or (slug and slug[0] == "tracks"):
            slug = []   # enlace sin nombre: si no se puede leer, no hay de donde sacar la cancion
        de_enlace = _cancion(slug[1].replace("-", " ") if len(slug) > 1 else "", slug[0].replace("-", " ") if slug else "")
        try:
            r = ydl.extract_info(u, download=False, process=False)
        except Exception:
            r = None
        if not r:   # no disponible en tu pais o borrada: se usa el nombre del enlace
            return de_enlace if de_enlace["titulo"] else None
        dur = r.get("duration") or 0
        if 29 <= dur <= 31:   # solo trae la muestra de 30 s: la duracion real no se sabe
            dur = 0
        titulo, artista = r.get("track") or r.get("title") or "", r.get("artist") or r.get("uploader") or ""
        if " - " in titulo and not r.get("artist"):   # "Artista - Cancion" en el titulo
            a, t = titulo.split(" - ", 1)
            artista, titulo = f"{a}, {artista}", t
        return _cancion(titulo, artista, dur)

    with ThreadPoolExecutor(6) as ex:
        canciones = [c for c in ex.map(una, enlaces) if c and c["titulo"]]
    faltan = len(enlaces) - len(canciones)
    aviso = "Algunas canciones de SoundCloud no dicen su duración real: esas saldrán para que confirmes."
    if faltan:
        aviso += f" {faltan} no se pudieron leer (no disponibles en tu país o borradas)."
    return {"nombre": info.get("title") or "SoundCloud", "canciones": canciones, "aviso": aviso}


def _deezer(url):
    if "deezer.page.link" in url or "link.deezer" in url:
        _, url = _bajar(url)
    m = re.search(r"/(playlist|album|track)/(\d+)", url)
    if not m:
        raise ValueError("No reconozco ese enlace de Deezer")
    tipo, did = m.groups()
    datos = json.loads(_bajar(f"https://api.deezer.com/{tipo}/{did}")[0])
    if datos.get("error"):
        raise ValueError("Deezer no mostró la playlist (¿es privada?)")
    if tipo == "track":
        pistas = [datos]
    else:
        pistas = list((datos.get("tracks") or {}).get("data") or [])
        sig = (datos.get("tracks") or {}).get("next")
        while sig and len(pistas) < MAX_CANCIONES:
            pagina = json.loads(_bajar(sig)[0])
            pistas += pagina.get("data") or []
            sig = pagina.get("next")
    canciones = [_cancion(p.get("title"), (p.get("artist") or {}).get("name"), p.get("duration") or 0, isrc=p.get("isrc") or "")
                 for p in pistas[:MAX_CANCIONES] if p.get("title")]
    return {"nombre": datos.get("title") or "Deezer", "canciones": canciones, "aviso": ""}


def _apple(url):
    html, _ = _bajar(url)
    m = re.search(r'<script type="application/json" id="serialized-server-data">(.*?)</script>', html, re.S)
    if not m:
        raise ValueError("Apple Music no mostró la playlist (¿es privada?)")
    datos = json.loads(m.group(1))
    canciones, vistas = [], set()

    def recorrer(n):
        if isinstance(n, dict):
            if n.get("title") and n.get("artistName") and n.get("duration"):
                clave = (n["title"], n["artistName"])
                if clave not in vistas:
                    vistas.add(clave)
                    canciones.append(_cancion(n["title"], n["artistName"], n["duration"] / 1000))
            for v in n.values():
                recorrer(v)
        elif isinstance(n, list):
            for v in n:
                recorrer(v)

    recorrer(datos)
    t = re.search(r"<title>(.*?)</title>", html, re.S)
    nombre = (t.group(1) if t else "Apple Music").replace("\u200e", "").strip()
    nombre = re.sub(r"\s*-\s*(Playlist|Lista|Álbum|Album).*$|\s+(en|on) Apple Music.*$", "", nombre).strip()
    return {"nombre": nombre or "Apple Music", "canciones": canciones[:MAX_CANCIONES], "aviso": ""}


def _texto(texto):
    """Una lista pegada: 'Artista - Cancion' por linea, o el CSV que dan Exportify, TuneMyMusic o Soundiiz."""
    texto = texto.strip()
    lineas = texto.splitlines()
    canciones = []
    if lineas and "," in lineas[0] and re.search(r"track|canci|title|t[ií]tulo|name", lineas[0], re.I):
        filas = csv.DictReader(io.StringIO(texto))
        for f in filas:
            g = {k.lower().strip(): (v or "") for k, v in f.items() if k}
            titulo = next((g[k] for k in g if re.search(r"^(track ?name|track|title|t[ií]tulo|canci[oó]n|name)$", k)), "")
            artista = next((g[k] for k in g if re.search(r"artist", k)), "")
            dur_ms = next((g[k] for k in g if re.search(r"duration|duraci", k)), "")
            isrc = next((g[k] for k in g if k == "isrc"), "")
            dur = 0
            if dur_ms.isdigit():
                dur = int(dur_ms) / (1000 if int(dur_ms) > 10000 else 1)
            elif re.fullmatch(r"\d+:\d\d", dur_ms.strip()):
                mm, ss = dur_ms.strip().split(":")
                dur = int(mm) * 60 + int(ss)
            if titulo:
                canciones.append(_cancion(titulo, artista.replace(";", ", "), dur, isrc=isrc))
    else:
        for ln in lineas:
            ln = re.sub(r"^\s*\d+[.)-]\s*", "", ln).strip()   # quita "1. " al inicio
            if not ln:
                continue
            for sep in (" - ", " – ", " — ", " by ", " de "):
                if sep in ln:
                    a, b = ln.split(sep, 1)
                    canciones.append(_cancion(b, a) if sep in (" - ", " – ", " — ") else _cancion(a, b))
                    break
            else:
                canciones.append(_cancion(ln, ""))
    return {"nombre": "Lista importada", "canciones": canciones[:MAX_CANCIONES], "aviso": ""}


def leer(entrada, ydl):
    entrada = (entrada or "").strip()
    if not entrada:
        raise ValueError("Pega el enlace de tu playlist")
    if "\n" in entrada or not re.match(r"^(https?://|spotify:)", entrada):
        r = _texto(entrada)
        r["servicio"] = "texto"
        return r
    s = servicio_de(entrada)
    if s == "spotify":
        r = _spotify(entrada)
    elif s == "youtube":
        r = _youtube(entrada, ydl)
    elif s == "soundcloud":
        r = _soundcloud(entrada, ydl)
    elif s == "deezer":
        r = _deezer(entrada)
    elif s == "apple":
        r = _apple(entrada)
    else:
        raise ValueError("Ese enlace no es de Spotify, YouTube, SoundCloud, Deezer ni Apple Music")
    r["servicio"] = s
    return r


# ---------------------------------------------------------------- comparar: ¿es la MISMA cancion?

_VERSIONES = ["live", "en vivo", "envivo", "directo", "remix", "acoustic", "acustico", "acustica", "karaoke", "cover",
              "instrumental", "sped up", "speed up", "slowed", "reverb", "8d", "nightcore", "remaster", "version", "edit",
              "mix", "demo", "bachata version", "unplugged", "sinfonico", "en concierto"]


def _norm(t):
    t = unicodedata.normalize("NFKD", (t or "").lower())
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    return t.replace("&", " y ").replace("$", "s")


def _palabras(t):
    return re.findall(r"[a-z0-9]+", _norm(t))


def _titulo_base(t):
    """'Cancion (feat. X) - Remastered 2011' -> 'cancion' (lo que identifica la cancion)."""
    t = _norm(t)
    t = re.sub(r"[\(\[][^\)\]]*(feat|ft\.|with|con |prod)[^\)\]]*[\)\]]", " ", t)
    t = re.sub(r"\s(feat\.?|ft\.?)\s.*$", " ", t)
    t = re.sub(r"[\(\[][^\)\]]*(remaster|version|versi[o]n|edit|mono|stereo|radio|album|single|bonus|explicit)[^\)\]]*[\)\]]", " ", t)
    t = re.sub(r"\s-\s.*(remaster|version|edit|mix|live|en vivo|from|de la pelicula|soundtrack|bonus).*$", " ", t)
    return " ".join(_palabras(t))


def _marcas_version(t):
    n = " " + " ".join(_palabras(t)) + " "
    return {v for v in _VERSIONES if f" {v} " in n}


def _artistas(t):
    partes = re.split(r",|&| y | x | feat\.? | ft\.? | with | con |;|/", _norm(t))
    return [" ".join(_palabras(p)) for p in partes if _palabras(p)]


def _parecido_titulo(a, b):
    pa, pb = set(_titulo_base(a).split()), set(_titulo_base(b).split())
    if not pa or not pb:
        return 0.0
    comun = len(pa & pb)
    return min(comun / len(pa), comun / len(pb))


def _mismo_artista(origen, candidato):
    ao, ac = _artistas(origen), _artistas(candidato)
    if not ao:
        return None   # no se sabe (lista sin artista)
    for x in ao:
        for y in ac:
            if x == y or (len(x) > 3 and (x in y or y in x)):
                return True
    comunes = {"the", "los", "las", "band", "grupo", "orquesta", "banda", "and", "official", "oficial", "music", "musica", "topic", "tema", "vevo"}
    po = {p for x in ao for p in x.split() if len(p) > 2 and p not in comunes}
    pc = {p for y in ac for p in y.split() if len(p) > 2 and p not in comunes}
    return bool(po & pc)


def puntuar(origen, cand):
    """Devuelve (estado, puntos, motivo) para un candidato de YouTube Music (o un video de YouTube)."""
    if cand.get("es_video"):   # titulo de video: "Artista - Cancion (Video Oficial)": basta que traiga el nombre completo
        po, pc = set(_titulo_base(origen["titulo"]).split()), set(_palabras(cand["titulo"]))
        tit = len(po & pc) / len(po) if po else 0.0
        if tit >= 0.8 and _mismo_artista(origen["artista"], cand["titulo"]):
            cand = dict(cand, artistas=(cand.get("artistas") or "") + ", " + origen["artista"])
    else:
        tit = _parecido_titulo(origen["titulo"], cand["titulo"])
    art = _mismo_artista(origen["artista"], cand.get("artistas") or cand.get("canal") or "")
    d_o, d_c = origen.get("duracion") or 0, cand.get("duracion") or 0
    dif = abs(d_o - d_c) if d_o and d_c else None
    mv_o, mv_c = _marcas_version(origen["titulo"]), _marcas_version(cand["titulo"])
    otra_version = (mv_o ^ mv_c) - {"remaster", "version", "edit"}
    puntos = tit * 50 + (30 if art else 0 if art is None else -40) + (20 - min(dif, 20) if dif is not None else 5) - (15 if otra_version else 0)
    if tit >= 0.8 and art and dif is not None and dif <= 3 and not otra_version:
        return "segura", puntos, ""
    if tit >= 0.8 and art and dif is None and not otra_version and not origen.get("duracion"):
        return "dudosa", puntos, "no se sabe cuánto dura la original"
    if tit >= 0.5 and (art or art is None or (dif is not None and dif <= 2)):
        motivo = ("otra versión (" + ", ".join(sorted(otra_version)) + ")") if otra_version else \
                 (f"dura {dif} s distinto" if dif is not None and dif > 3 else
                  "no se sabe el artista" if art is None else "otro artista" if not art else "nombre algo distinto")
        return "dudosa", puntos, motivo
    return "no", puntos, ""


def emparejar(origen, buscar, buscar_videos=None):
    """buscar(q) -> lista de canciones de YouTube Music ({id, titulo, artistas, duracion, miniatura})."""
    if origen.get("id_yt"):   # de YouTube: es exactamente ese video
        return {"estado": "segura", "elegida": {"id": origen["id_yt"], "titulo": origen["titulo"], "canal": origen["artista"],
                                                "duracion": origen["duracion"], "miniatura": origen.get("miniatura", "")},
                "opciones": [], "motivo": ""}
    artista1 = _artistas(origen["artista"])[:1]
    consultas = []
    if origen.get("isrc"):
        consultas.append(origen["isrc"])
    consultas.append(f"{origen['titulo']} {artista1[0] if artista1 else ''}".strip())
    if artista1:
        consultas.append(_titulo_base(origen["titulo"]))   # por si el artista sale con otro nombre
    if buscar_videos:
        consultas.append(("videos", f"{artista1[0] if artista1 else ''} {origen['titulo']}".strip()))   # lo que no esta en YouTube Music
    vistos, evaluados = set(), []
    for q in consultas:
        try:
            if isinstance(q, tuple):
                lista = [dict(v, artistas=v.get("canal") or "", es_video=True) for v in buscar_videos(q[1])[:6]]
            else:
                lista = buscar(q)[:8]
        except Exception:
            continue
        for c in lista:
            if c["id"] in vistos:
                continue
            vistos.add(c["id"])
            estado, pts, motivo = puntuar(origen, c)
            evaluados.append((estado, pts, motivo, c))
        if any(e[0] == "segura" for e in evaluados):
            break
    rango = {"segura": 2, "dudosa": 1, "no": 0}
    evaluados.sort(key=lambda e: (rango[e[0]], e[1]), reverse=True)
    fila = lambda c: {"id": c["id"], "titulo": c["titulo"], "canal": c.get("artistas") or "", "canal_id": c.get("artista_id") or "",
                      "duracion": c.get("duracion") or 0, "miniatura": c.get("miniatura") or ""}
    if evaluados and evaluados[0][0] == "segura":
        return {"estado": "segura", "elegida": fila(evaluados[0][3]), "opciones": [], "motivo": ""}
    dudosas = [e for e in evaluados if e[0] == "dudosa"][:3]
    if dudosas:
        return {"estado": "dudosa", "elegida": None, "opciones": [dict(fila(e[3]), motivo=e[2]) for e in dudosas], "motivo": dudosas[0][2]}
    return {"estado": "no", "elegida": None, "opciones": [fila(e[3]) for e in evaluados[:2] if e[1] > 20], "motivo": ""}
