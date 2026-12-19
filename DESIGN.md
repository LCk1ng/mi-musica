---
name: MusicaFV
description: "Página de descargas: un disco de luz de plata con brillo de difracción, visto por su cara de datos."
colors:
  laca: "#0b0b12"
  laca-2: "#12121c"
  laca-3: "#1a1a27"
  surco: "rgba(201, 204, 214, 0.14)"
  plata: "#c9ccd6"
  plata-clara: "#eceef3"
  plata-oscura: "#8a8f9c"
  texto: "#eceef3"
  texto-2: "#b4b8c4"
  texto-3: "#8d919d"
  morado: "#8b5cf6"
  celeste: "#22d3ee"
  rosa: "#ec4899"
typography:
  display:
    fontFamily: "Unbounded, Manrope, sans-serif"
    fontSize: "clamp(2.3rem, 4.6vw, 4.25rem)"
    fontWeight: 700
    lineHeight: 1.02
    letterSpacing: "-0.035em"
  headline:
    fontFamily: "Unbounded, Manrope, sans-serif"
    fontSize: "clamp(1.75rem, 3.4vw, 2.75rem)"
    fontWeight: 600
    lineHeight: 1.1
    letterSpacing: "-0.02em"
  title:
    fontFamily: "Unbounded, Manrope, sans-serif"
    fontSize: "clamp(1.2rem, 2vw, 1.5rem)"
    fontWeight: 600
    lineHeight: 1.1
    letterSpacing: "-0.01em"
  title-sm:
    fontFamily: "Unbounded, Manrope, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 600
    lineHeight: 1.1
    letterSpacing: "-0.01em"
  body:
    fontFamily: "Manrope, system-ui, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 400
    lineHeight: 1.6
  label:
    fontFamily: "Manrope, system-ui, sans-serif"
    fontSize: "0.98rem"
    fontWeight: 700
    lineHeight: 1
  button-label:
    fontFamily: "Unbounded, Manrope, sans-serif"
    fontSize: "1.08rem"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "-0.01em"
rounded:
  sm: "6px"
  md: "14px"
  lg: "20px"
  pill: "999px"
spacing:
  xs: "0.6rem"
  sm: "1rem"
  md: "1.25rem"
  lg: "1.75rem"
  xl: "2.5rem"
  section: "clamp(3.5rem, 7vw, 6rem)"
components:
  button-luz:
    textColor: "{colors.laca}"
    typography: "{typography.button-label}"
    rounded: "{rounded.pill}"
    padding: "0.95rem 1.5rem 0.95rem 1.25rem"
  button-plata:
    backgroundColor: "{colors.plata-clara}"
    textColor: "{colors.laca}"
    rounded: "{rounded.pill}"
    padding: "0.75rem 1.25rem"
  selector-tab:
    textColor: "{colors.texto-2}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    padding: "0.75rem 1.25rem"
  selector-tab-selected:
    backgroundColor: "{colors.plata-clara}"
    textColor: "{colors.laca}"
    rounded: "{rounded.pill}"
    padding: "0.75rem 1.25rem"
  chip-tu-aparato:
    backgroundColor: "{colors.celeste}"
    textColor: "{colors.laca}"
    rounded: "{rounded.pill}"
    padding: "0.3rem 0.6rem"
  badge-pronto:
    textColor: "{colors.texto-2}"
    rounded: "{rounded.pill}"
    padding: "0.7rem 1.2rem"
  card-ultima:
    backgroundColor: "{colors.laca}"
    rounded: "{rounded.lg}"
    padding: "clamp(1.5rem, 3vw, 2.5rem)"
---

# Design System: MusicaFV

## Overview

**Creative North Star: "El Disco de Luz"**

The download page is one silver record seen from its data side. The floor is near-black lacquer; the only object is a mirror-silver disc with fine concentric grooves, its diffraction shine in the three logo hues (purple, cyan, pink) turning toward the pointer, or drifting slowly on its own. Everything below the fold reads as the same record pressed flat: each operating system is a groove-separated track, steps are numbered on grooved discs, and the latest release sits on the one lacquer card.

Density is calm and generous: one idea per section, wide hairline-ruled lists instead of boxes, and silver for everything that is not the single shine. The shine is rationed so the detected device feels chosen: the rainbow rim belongs to the primary button and the visitor's own track, while every other track stays silver and tracks that are not yet available are left plain and unpressed.

Scope: this system covers the public download page (`docs/`). The app's own UI (`static/index.html`) is a separate surface and does not inherit it.

**Key Characteristics:**
- Near-black lacquer ground with three tonal steps; no light theme.
- Mirror silver as the default material for buttons, icons and rules.
- One conic "arcoiris" shine in the logo hues, driven by the `--ang` angle.
- Separation by fine grooves (1px hairlines), not by cards.
- Wide, rounded Unbounded for headings and button labels; Manrope for reading.
- Pills for every control; circles for every ornament.

## Colors

A lacquer-and-silver neutral world with the logo's three neon hues held back for one shine and a few functional signals.

### Primary
- **Celeste Señal** (celeste): the functional accent. Focus ring, text caret, the "Tu aparato" chip, and the active ring on the disc that marks the detected device.

### Secondary
- **Morado Logo** (morado): text selection, and the faint left-to-right wash (10% alpha) behind the visitor's own track. Also a stop in the shine.

### Tertiary
- **Rosa Logo** (rosa): appears only as a stop inside the arcoiris shine. Never a standalone fill.

### Neutral
- **Laca** (laca): page ground, the latest-release card, the selector track, scrollbar track.
- **Laca Media** (laca-2): alternating section bands ("Cómo instalar", "Novedades"), always with groove rules above and below.
- **Laca Alta** (laca-3): inline code and the face of the step numerals; the disabled primary button.
- **Surco** (surco): every hairline divider, list rule and the code border.
- **Plata** (plata): stroked icons, disc label text, the light half of the hero headline, FAQ chevrons, bullet rings.
- **Plata Clara** (plata-clara): the selected tab, top of silver gradients, skip link.
- **Plata Oscura** (plata-oscura): shadow stop of the disc, scrollbar thumb hover, rest stop of the shine.
- **Texto** (texto): primary text and hover target for secondary links.
- **Texto Secundario** (texto-2): intros, descriptions, nav at rest, unselected tabs.
- **Texto Tenue** (texto-3): captions, footer fine print, descriptions of "Muy pronto" tracks.

### Named Rules
**The One Shine Rule.** The arcoiris conic gradient appears only on the disc, the primary button's 3px rim, and the detected track's ring. Everything else is silver. A second shine anywhere else breaks the "chosen for you" signal.

**The Logo Hues Only Rule.** No chromatic color exists outside purple, cyan and pink from the logo. Cyan does the functional work; purple tints; pink lives only inside the shine.

## Typography

**Display Font:** Unbounded (with Manrope, sans-serif)
**Body Font:** Manrope (with system-ui, sans-serif)

**Character:** Unbounded's wide, rounded geometry is the record label: confident and futuristic, used tight and short. Manrope reads plainly in everyday Peruvian Spanish for people who are not technical.

### Hierarchy
- **Display** (700, clamp 2.3–4.25rem, 1.02): the hero headline only; its second clause drops to weight 300 in Plata on its own line.
- **Headline** (600, clamp 1.75–2.75rem, 1.1): section titles.
- **Title** (600, clamp 1.2–1.5rem, 1.1): track names in the download list and the release card title (up to 1.75rem).
- **Title Small** (600, 1.125rem, 1.1): step titles and minor headings.
- **Body** (400, 1.0625rem, 1.6): running text; measures capped between 36ch (steps) and 75ch (notes), 60ch for intros.
- **Label** (700, 0.98rem, 1): tabs, silver buttons, "Muy pronto" badges, FAQ questions (1.08rem).
- **Button Label** (Unbounded 700, 1.08rem): the primary button's main line, with a Manrope 600 0.85rem version-and-size line beneath it.

### Named Rules
**The Wide Voice Rule.** Unbounded is for headings, the wordmark, the primary button label, step numerals and the disc's circular text. Never for paragraphs or secondary controls.

**The Honest Numbers Rule.** Versions, sizes and dates always set in tabular numerals.

## Layout

A centred column of `min(1120px, 100% - 2.5rem)`; FAQ narrows to 760px. Sections breathe on clamp-based vertical padding (about 3.5–8rem) and alternate between Laca and Laca Media bands, each band edge drawn as a groove.

The hero is a two-column grid (1.05fr disc scene, 1fr text) at full viewport height; the disc is sized `min(88vh, 62vw, 860px)` and is allowed to run off the edge. The download list is a four-column row (ring, icon, info, action). Install steps sit in three equal columns joined by fading hairlines. The screenshot section is 0.85fr text to 1.15fr images, with the phone capture overlapping the desktop capture.

At 860px and below: the header nav is removed, the disc becomes a half-sun rising from the top (`min(112vw, 600px)`, clipped), the primary button goes full width, track rings drop out, steps stack with the numeral at the left, and the screenshot grid stacks.

## Elevation & Depth

Depth is physical, not interface-like. Objects that would exist in the world (the disc, silver buttons, screenshots, the phone) cast deep, tight drops with negative spread in near-opaque black; flat surfaces (sections, lists, the release card) use only tonal steps of lacquer and groove hairlines, with no shadow.

### Shadow Vocabulary
- **Disc drop** (`box-shadow: 0 40px 90px -30px rgba(0,0,0,0.9), 0 0 0 1px rgba(236,238,243,0.18) inset`): the record only.
- **Primary button** (`box-shadow: 0 16px 30px -14px rgba(0,0,0,0.9), 0 2px 0 rgba(255,255,255,0.6) inset`): a lit top edge plus drop; deepens to 22px/36px on hover.
- **Silver button** (`box-shadow: 0 10px 22px -12px rgba(0,0,0,0.9)`).
- **Screenshot** (`box-shadow: 0 30px 70px -25px rgba(0,0,0,0.9)`), phone (`0 24px 50px -10px rgba(0,0,0,0.85)`).

### Named Rules
**The Pressed Vinyl Rule.** Only physical objects cast shadows. Surfaces stay flat and are separated by tone and grooves.

## Shapes

Every control is a pill (999px); every ornament is a circle: the disc, track rings, step numerals, bullet rings. Rectangles appear only where content is rectangular: screenshots (14px), the release card (20px), inline code (6px). Grooves are drawn literally with `repeating-radial-gradient` on the disc, the track rings and the step numerals. A dashed pill outline marks things that are not yet pressed ("Muy pronto").

## Components

### Buttons
- **Shape:** full pill (999px).
- **Primary "luz":** silver gradient face (#f8f9fb to plata) inside a 3px arcoiris rim, Laca text, leading device icon, two-line label (Unbounded name; version and size beneath), trailing download icon. One per page, in the hero.
- **Secondary "plata":** silver gradient face (plata-clara to #b9bdc8), 1px white-50% border, Laca text with a download icon; one per available track.
- **Hover / Active:** lifts 1–2px with a deeper shadow on the `cubic-bezier(0.16, 1, 0.3, 1)` ease over 0.35s; presses to `scale(0.98)`.
- **Disabled:** the primary falls to Laca Alta with a groove border and no shadow.
- **Text link "Otros sistemas":** Texto Secundario at rest, Texto on hover, its arrow drops 3px.

### Chips
- **"Tu aparato":** Celeste pill, Laca text, Manrope 700 0.72rem, appended to the detected track's title.
- **"Muy pronto":** transparent pill with a 1px dashed silver border (30%), Texto Secundario.

### Cards / Containers
- **Release card:** Laca on a Laca Media band, 20px corners, 1px silver-22% border, no shadow, clamp 1.5–2.5rem padding. The only card in the system.

### Navigation
- **Header:** absolute over the hero; wordmark (34px symbol + Unbounded 700) left, Manrope 600 0.95rem links in Texto Secundario that brighten to Texto on hover. Hidden at 860px and below.
- **Selector (tabs):** a Laca pill track with a groove border holding pill tabs; the selected tab turns Plata Clara with Laca text.

### Download Track (signature)
A groove-ruled row: grooved ring, stroked silver icon, Unbounded title with description, action at the right. The detected device gains the arcoiris ring, a 10% purple wash and the "Tu aparato" chip. Unavailable tracks have a plain, ungrooved ring, dimmed icon and text, and a "Muy pronto" badge. On first view the list "records" in once: a left-to-right `clip-path` reveal, 0.9s, staggered 90ms per row.

### Disc (signature)
Stacked circular layers: radial silver base, arcoiris layer in `hard-light` at 78% masked to the playing area, a groove overlay, five track rings (one per system, the detected one 3px Celeste), and a dark label with the logo and circular Unbounded text turning once every 38s. The shine angle follows the pointer with eased lag and drifts on its own when idle.

### Install Steps
Three columns; each step is headed by a 3rem grooved Laca Alta disc carrying an Unbounded numeral, joined to the next by a fading hairline.

## Do's and Don'ts

### Do:
- **Do** keep the arcoiris shine to the disc, the primary button rim and the detected track (The One Shine Rule).
- **Do** separate content with 1px Surco grooves; alternate Laca and Laca Media bands with a groove at each edge.
- **Do** make every control a 999px pill and every ornament a circle.
- **Do** use Celeste for focus (2px outline, 3px offset) and for "this is yours" signals.
- **Do** set versions, sizes and dates in tabular numerals.
- **Do** give motion the `cubic-bezier(0.16, 1, 0.3, 1)` ease, and drop the rotation, record-in reveal and pointer shine under `prefers-reduced-motion`.

### Don't:
- **Don't** introduce a chromatic color outside the logo's purple, cyan and pink.
- **Don't** put shadows on flat surfaces (sections, lists, cards); shadows belong to physical objects.
- **Don't** set paragraphs or secondary controls in Unbounded.
- **Don't** give an unavailable platform a grooved ring or a button; it stays a plain "Muy pronto" track.
- **Don't** add motion beyond the disc's single rotation, the pointer shine and the one-time record-in.
