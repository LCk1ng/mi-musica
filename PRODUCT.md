# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Static HTML/CSS/JS with no build step (inferred: hosting is undecided, GitHub Pages from `docs/` is the likely target, and the app's own UI is plain HTML). The download page reads GitHub Releases at runtime.

## Users

Anyone who finds or is sent the link, often on a phone through WhatsApp. Many have never used GitHub and get lost on its Releases page. Their job is to get the right file for their device and install it without help.

## Product Purpose

MusicaFV is a free music and video player for YouTube with no ads, for Windows and Android. It plays the song or the full video, downloads MP3/MP4, shows synced lyrics, and has an equalizer and a sleep timer. The download page exists so that people who don't know GitHub can install it in one tap.

## Positioning

- Video **and** music: the full video, or just the song without its intros and spoken scenes (it finds the official "song" version on YouTube Music automatically).
- Synced, karaoke-style lyrics that find themselves (LRCLIB), a 10-band equalizer, and a sleep timer that fades out.
- Video up to 8K, with quality you can choose, plus a full-screen mode with YouTube-style controls.
- It updates itself: Windows installs once and then stays current, and the Android app shows an "update" bar.

## Operating Context

- Windows: `MusicaFV-Windows-Instalador.exe` (~13 MB, no admin needed). The installer on Releases is v1.7.2, but the app updates itself to the latest version (1.13.2) when opened.
- Android: `MusicaFV-Android.apk` (~51 MB, for almost every phone) and `MusicaFV-Android-32bits.apk` (~41 MB, very old phones). Released as a beta pre-release (v1.13.2-beta). Installing it asks to "allow installs from this source".
- Stable download links: `releases/latest/download/<file>` works for Windows. The APK lives in a pre-release, so its tag is read from `version.json` → `android` (raw.githubusercontent, which has no API rate limit).
- Repo: https://github.com/LCk1ng/mi-musica (public, MIT).

## Capabilities and Constraints

- Available now: Windows and Android.
- "Muy pronto" (user decision, 2026-12-18): Mac, Linux and iPhone. An untested Mac/Linux script exists, but it is not offered.
- Spanish only (Peruvian Spanish, everyday register).
- Must not imply it is affiliated with YouTube.
- Personal and educational use. Downloading from YouTube may go against YouTube's terms, so it carries a disclaimer like Mornye's.

## Brand Commitments

- Name: **MusicaFV**.
- Logo assets (neon): `static/marca/simbolo.png` (symbol), `intro-texto.png` / `intro-dibujo.png` (wordmark/drawing), `icono-app.png`.
- Logo colours: purple #8b5cf6, cyan #22d3ee, pink #ec4899.
- The user asked for a page that is "futurista, elegante y muy distinta a las demás". Reference for content (not look): mornye.com/downloads (latest release with changelog, direct GitHub links, previous releases, and a footer disclaimer).

## Evidence on Hand

- Real screenshots: `docs/capturas/` (pc-principal, pc-reproduciendo, pc-letra, pc-ecualizador, pc-ajustes; cel-inicio, cel-reproduciendo, cel-letra, cel-ecualizador, cel-pantalla-completa, cel-recomendados, cel-ajustes).
- Real release notes in Spanish on each GitHub release and in `version.json` `notas`.
- None of these exist, and they must not be invented: testimonials, download counts, ratings, press.

## Product Principles

- One tap to the right file: detect the device and lead with it.
- Say plainly what will happen (Android's "unknown source" warning, Windows SmartScreen).
- Honest status: show what is available and mark the rest "Muy pronto".
- No GitHub knowledge required. GitHub is the source, never the interface.
