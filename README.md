<p align="center">
  <img src="static/marca/simbolo.png" width="120" alt="Logo de MusicaFV">
</p>

<h1 align="center">MusicaFV</h1>

<p align="center">Música y videos de YouTube <b>sin anuncios</b>, en un programa propio.<br>
Letras sincronizadas, ecualizador, descargas y actualizaciones automáticas.</p>

<p align="center">
  <a href="https://github.com/LCk1ng/mi-musica/releases/latest"><b>⬇ Descargar la última versión</b></a>
</p>

---

## Capturas

![MusicaFV en la PC](docs/capturas/pc-principal.png)

![Ecualizador](docs/capturas/pc-ecualizador.png)

**Diseño de la app para Android (en desarrollo):**

![Diseño para Android](docs/capturas/android-diseno.png)

## Qué hace

- Busca y reproduce canciones y videos de YouTube sin anuncios.
- **Video** (el video completo) o **Solo audio**, que pone la versión de la canción sin intros ni escenas habladas.
- Empieza a sonar en alrededor de 1 segundo.
- **Letras sincronizadas** (de LRCLIB): la línea que se canta brilla y, si haces clic en una, salta a esa parte.
- **Ecualizador** de 10 bandas con estilos: Reggaetón, Más bajos, Voces, Pop, Rock…
- **Temporizador para dormir**: baja el volumen poco a poco y se apaga.
- **Descargas**: canciones en MP3 (con carátula) y videos en MP4. Lo descargado suena sin internet.
- Favoritos, cola de reproducción, aleatorio y repetir.
- **Se actualiza solo** cuando sale una versión nueva.

## Cómo instalar

| Sistema | Estado | Cómo |
|---|---|---|
| **Windows 10 / 11** | ✅ Listo | Instalador `.exe` |
| **Mac** (macOS 12 o más nuevo) | 🧪 Nuevo, sin probar en un Mac real | Un comando en la Terminal |
| **Linux** (Ubuntu, Mint, Fedora…) | 🧪 Nuevo, sin probar en Linux real | Un comando en la Terminal |
| **Android** (7 o más nuevo) | 🧪 Versión de prueba | Archivo `.apk` en [Releases](https://github.com/LCk1ng/mi-musica/releases) |
| **iPhone / iPad** | ❌ No disponible | Ver más abajo |

### Windows

1. Entra a [Releases](https://github.com/LCk1ng/mi-musica/releases/latest) y baja **`MusicaFV-Windows-Instalador.exe`**.
2. Ábrelo. Si Windows muestra *"Windows protegió tu PC"*, haz clic en **Más información → Ejecutar de todas formas**. Sale porque el programa no tiene una firma de pago, no porque sea peligroso.
3. Espera a que termine; necesita internet y tarda menos de un minuto. Se crea el acceso directo **MusicaFV**.

Para desinstalar: **Configuración → Aplicaciones → MusicaFV → Desinstalar**.

### Mac y Linux

Abre la **Terminal** y pega esto:

```sh
curl -LsSf https://github.com/LCk1ng/mi-musica/releases/latest/download/instalar-mac-linux.sh | sh
```

- **Mac:** queda en *Aplicaciones* de tu usuario y en Launchpad.
- **Linux:** queda en el menú de aplicaciones. En algunas distribuciones, si la ventana no abre, instala `libxcb-cursor0` (en Ubuntu: `sudo apt install libxcb-cursor0`).

Para desinstalar, borra estas carpetas:
- **Mac:** `~/Library/Application Support/MusicaFV` y `~/Applications/MusicaFV.app`
- **Linux:** `~/.local/share/MusicaFV` y `~/.local/share/applications/musicafv.desktop`

### iPhone / iPad

Apple solo permite instalar apps desde la App Store o con una cuenta de desarrollador de pago, y una app como esta no se acepta en la App Store. Por eso, por ahora, no hay versión para iPhone.

## Actualizaciones

Todas las versiones revisan este repositorio al abrir y cada 30 minutos. Si hay una versión nueva, aparece un aviso: **"Versión X lista → Reiniciar y actualizar"**. Tus favoritos, tu cola y tus descargas no se tocan.

El motor que lee YouTube (yt-dlp) también se actualiza solo, porque YouTube cambia seguido.

## Permisos que usa

### PC (Windows, Mac, Linux)

| Qué usa | Para qué |
|---|---|
| Internet | Buscar, reproducir, bajar letras y revisar actualizaciones |
| Tu carpeta de usuario | Se instala ahí. **No pide permisos de administrador.** |
| Carpetas **Música** y **Videos** (en Mac, **Películas**) | Guarda lo que descargas en una subcarpeta `MusicaFV` |
| Una conexión solo dentro de tu PC (`127.0.0.1`) | La ventana habla con el motor. No se abre a la red, así que el firewall no pregunta. |

### Android (APK, versión de prueba)

| Permiso | Para qué | ¿Te lo pregunta? |
|---|---|---|
| `INTERNET` | Buscar y reproducir | No (es automático) |
| `FOREGROUND_SERVICE` y `FOREGROUND_SERVICE_MEDIA_PLAYBACK` | Seguir sonando con la pantalla apagada o en otra app | No |
| `WAKE_LOCK` | Que la música no se corte cuando el celular se duerme | No |
| `POST_NOTIFICATIONS` | Aviso de que la música está sonando (con botón *Cerrar*) | Sí (Android 13 o más nuevo) |
| `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` | Que el ahorro de batería (Honor, Xiaomi, Samsung…) no corte la música | Sí, desde la guía de la app |
| `REQUEST_INSTALL_PACKAGES` | Instalar las actualizaciones de la app (bajadas de este GitHub) | Sí: la primera vez activas *Permitir de esta fuente* y Android pide confirmar cada actualización |
| `WRITE_EXTERNAL_STORAGE` | Guardar descargas en *Música* y *Películas* | Solo en Android 7 a 10 |

**No pide:** cámara, micrófono, contactos, ubicación ni acceso a tus fotos. En Android 11 o más nuevo las descargas se guardan en *Música* y *Películas* sin pedir permiso de almacenamiento.

**Actualizaciones:** al abrirse, la app revisa este GitHub. Si hay una versión nueva aparece una barra arriba: tocas **Actualizar** y luego **Instalar**. Android solo acepta la actualización si está firmada con la misma clave que la app instalada.

## Privacidad

- No hay cuentas ni registro, y no se recoge ningún dato tuyo.
- Tus favoritos, tu cola y tus descargas se quedan en tu equipo.
- Solo se conecta a YouTube, a LRCLIB (letras), a SponsorBlock (partes sin música; solo se envía un pedazo del código del video) y a GitHub (actualizaciones).

## Licencia

Código bajo licencia **MIT**: ver [LICENSE](LICENSE), que también lista las piezas de terceros que usa.

MusicaFV es un proyecto personal sin fines de lucro. **No está afiliado a YouTube ni a Google.** La música y los videos pertenecen a sus autores. Úsalo de forma personal y según las condiciones de YouTube y las leyes de tu país.
