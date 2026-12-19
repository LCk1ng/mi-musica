/* Mascota de MusicaFV: mira al puntero, parpadea, baila con la música,
   se viste para las fiestas y hace una animación épica al tocarla. */
(() => {
  "use strict";
  const raiz = document.documentElement;
  const boton = document.getElementById("mascota");
  if (!boton) return;
  const iris = document.getElementById("iris");
  const adorno = document.getElementById("adorno");
  const rayos = document.getElementById("rayos");
  const globo = document.getElementById("globo");
  const lienzo = document.getElementById("chispas");
  const quieto = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const NS = "http://www.w3.org/2000/svg";

  /* ---------- Fiestas: mismas fechas que la app ---------- */
  function domingoN(anio, mes, n) { const d = new Date(anio, mes - 1, 1); return 1 + ((7 - d.getDay()) % 7) + (n - 1) * 7; }
  const NOMBRES = ["navidad", "anionuevo", "sanvalentin", "madre", "padre", "patrias", "halloween", "musica"];
  function fiestaDeHoy(hoy = new Date()) {
    const prueba = new URLSearchParams(location.search).get("fiesta");
    if (prueba) return NOMBRES.includes(prueba) ? prueba : null;
    const m = hoy.getMonth() + 1, d = hoy.getDate(), a = hoy.getFullYear();
    const cerca = (dia) => d >= dia - 2 && d <= dia;
    if ((m === 12 && d >= 31) || (m === 1 && d <= 2)) return "anionuevo";
    if (m === 12 || (m === 1 && d <= 6)) return "navidad";
    if (m === 2 && d >= 12 && d <= 15) return "sanvalentin";
    if (m === 5 && cerca(domingoN(a, 5, 2))) return "madre";
    if (m === 6 && cerca(domingoN(a, 6, 3))) return "padre";
    if (m === 7 && d >= 26 && d <= 29) return "patrias";
    if ((m === 10 && d >= 29) || (m === 11 && d === 1)) return "halloween";
    if (m === 11 && d === 22) return "musica";
    return null;
  }
  const fiesta = fiestaDeHoy();

  // Adornos dibujados sobre la mascota (coordenadas de la imagen de 1024 px)
  const corazon = (x, y, s, c) => `<path transform="translate(${x} ${y}) scale(${s})" d="M0 9C-3-1-17-2-17 9c0 9 13 15 17 20 4-5 17-11 17-20 0-11-14-10-17 0z" fill="${c}" stroke="#fff" stroke-width="2"/>`;
  const ADORNOS = {
    navidad: `<g transform="translate(70 64) scale(0.84) rotate(-10 520 150)">
        <path d="M378 158C392 76 470 24 562 26c84 2 146 38 184 98-24-6-46 0-60 14-8-26-26-42-48-46 18 22 30 44 34 72z" fill="url(#g-rojo)"/>
        <path d="M600 102c30 10 58 30 76 58" stroke="#7f1d1d" stroke-width="5" fill="none" opacity=".35"/>
        <rect x="352" y="138" width="346" height="50" rx="25" fill="url(#g-blanco)"/>
        <circle cx="752" cy="128" r="30" fill="url(#g-blanco)"/></g>`,
    anionuevo: `<g transform="translate(-120 -30) scale(1.3) rotate(-14 470 120)">
        <path d="M420 168 476 -4 540 168z" fill="#facc15"/>
        <path d="M447 86 505 86 522 132 432 132z" fill="#8b5cf6"/><path d="M462 40 490 40 498 64 455 64z" fill="#22d3ee"/>
        <circle cx="476" cy="-6" r="16" fill="#ec4899"/>
        <text x="480" y="160" text-anchor="middle" font-family="Unbounded,sans-serif" font-weight="700" font-size="30" fill="#0b0b12">2027</text></g>`,
    sanvalentin: corazon(330, 382, 2.2, "#f43f5e") + corazon(694, 382, 2.2, "#ec4899"),
    madre: `<g transform="translate(330 700)">${[0, 60, 120, 180, 240, 300].map((a) => `<ellipse rx="20" ry="34" cy="-26" fill="#f9a8d4" transform="rotate(${a})"/>`).join("")}<circle r="18" fill="#facc15"/></g>`,
    padre: `<g transform="translate(512 610)"><path d="M0 0-64-34v68zM0 0 64-34v68z" fill="#0ea5e9" stroke="#0b0b12" stroke-width="5" stroke-linejoin="round"/><rect x="-16" y="-18" width="32" height="36" rx="8" fill="#38bdf8" stroke="#0b0b12" stroke-width="5"/></g>`,
    patrias: `<g transform="translate(340 700)"><path d="M-14 20-34 96-14 84 0 104zM14 20 34 96 14 84 0 104z" fill="#dc2626"/><circle r="52" fill="#dc2626"/><circle r="36" fill="#fff"/><circle r="20" fill="#dc2626"/></g>`,
    halloween: `<g transform="translate(40 62) scale(0.92) rotate(-6 512 140)">
        <ellipse cx="512" cy="146" rx="250" ry="38" fill="#2e1065"/>
        <path d="M402 146C430 70 470 0 536-34c-6 40 10 80 40 104 18 16 30 46 36 76z" fill="#3b0764"/>
        <path d="M412 124c60 14 140 14 196 0l6 26c-66 14-142 14-208 0z" fill="#f97316"/></g>`,
    musica: "",
  };
  if (fiesta && ADORNOS[fiesta]) adorno.innerHTML = ADORNOS[fiesta];
  if (fiesta) raiz.dataset.fiesta = fiesta;

  /* ---------- Ojos que siguen al puntero ---------- */
  let px = null, py = null, ultimoMov = 0;
  let ox = 0, oy = 0, mx = 0, my = 0;
  const RX = 7, RY = 4; // cuánto se mueve el iris (px de la imagen)
  function mirarA(x, y) { px = x; py = y; ultimoMov = performance.now(); }
  addEventListener("pointermove", (e) => mirarA(e.clientX, e.clientY), { passive: true });
  addEventListener("pointerdown", (e) => mirarA(e.clientX, e.clientY), { passive: true });

  function calcularObjetivo(t) {
    const r = boton.getBoundingClientRect();
    if (!r.width) return;
    const cx = r.left + r.width * 0.5, cy = r.top + r.height * 0.37;
    let x = px, y = py;
    if (px === null || t - ultimoMov > 4000) {
      // Sin puntero: echa miradas de vez en cuando (a veces al botón de descarga)
      const fase = Math.floor(t / 2600) % 5;
      const destino = document.getElementById("botonPrincipal").getBoundingClientRect();
      const puntos = [[cx, cy], [destino.left + destino.width / 2, destino.top + destino.height / 2], [cx - 300, cy + 40], [cx, cy], [cx + 200, cy - 160]];
      [x, y] = puntos[fase];
    }
    const dx = x - cx, dy = y - cy, dist = Math.hypot(dx, dy) || 1;
    const fuerza = Math.min(1, dist / 260);
    mx = (dx / dist) * RX * fuerza;
    my = (dy / dist) * RY * fuerza;
  }

  /* ---------- Parpadeo ---------- */
  function parpadear() {
    if (!raiz.classList.contains("sonando") && !boton.classList.contains("epico")) {
      boton.classList.add("parpadea");
      setTimeout(() => boton.classList.remove("parpadea"), 130);
      if (Math.random() < 0.25) setTimeout(() => { boton.classList.add("parpadea"); setTimeout(() => boton.classList.remove("parpadea"), 110); }, 260);
    }
    setTimeout(parpadear, 2400 + Math.random() * 3800);
  }
  setTimeout(parpadear, 1800);

  /* ---------- Chispas (fiestas y explosión) en un lienzo ---------- */
  const c2 = lienzo.getContext("2d");
  let ancho = 0, alto = 0, dpr = 1;
  function medir() { dpr = Math.min(2, devicePixelRatio || 1); ancho = innerWidth; alto = innerHeight; lienzo.width = ancho * dpr; lienzo.height = alto * dpr; }
  medir(); addEventListener("resize", medir);
  const COLORES = ["#8b5cf6", "#22d3ee", "#ec4899", "#eceef3"];
  const TIPO = { navidad: "copo", anionuevo: "estrella", sanvalentin: "corazon", madre: "flor", padre: "estrella", patrias: "confeti", halloween: "murcielago", musica: "nota" };
  const COLOR_FIESTA = {
    navidad: ["#ffffff", "#e0f2fe", "#c7d2fe"], anionuevo: ["#facc15", "#f472b6", "#22d3ee", "#a78bfa"], sanvalentin: ["#f43f5e", "#ec4899", "#fda4af"],
    madre: ["#f9a8d4", "#fbcfe8", "#facc15"], padre: ["#38bdf8", "#facc15", "#ffffff"], patrias: ["#dc2626", "#ffffff"], halloween: ["#a78bfa", "#f97316", "#1f1b2e"], musica: COLORES,
  };
  const NOTA = new Path2D("M4 0v13.2A4.6 4.6 0 1 0 6.5 17V5.5L14 3.6v7.6a4.6 4.6 0 1 0 2.5 3.8V-2z");
  const CORAZON = new Path2D("M0 3C-1-1-6-1-6 3c0 3 4 5 6 7 2-2 6-4 6-7 0-4-5-4-6 0z");
  const MURCIELAGO = new Path2D("M0 2C-2-1-5-1-6 1-8-2-12-2-14 2c3 0 5 2 5 4 2-2 4-2 5 0 1-1 2-2 4-2 2 0 3 1 4 2 1-2 3-2 5 0 0-2 2-4 5-4-2-4-6-4-8-1-1-2-4-2-6 1z");
  function dibujar(p) {
    c2.save(); c2.translate(p.x, p.y); c2.rotate(p.giro); c2.globalAlpha = Math.max(0, Math.min(1, p.vida / 0.4)) * p.alfa;
    c2.fillStyle = p.color; c2.strokeStyle = p.color; const s = p.tam;
    switch (p.tipo) {
      case "nota": c2.scale(s / 14, s / 14); c2.translate(-8, -8); c2.fill(NOTA); break;
      case "corazon": c2.scale(s / 10, s / 10); c2.fill(CORAZON); break;
      case "murcielago": c2.scale(s / 14, s / 14); c2.fill(MURCIELAGO); break;
      case "copo": c2.lineWidth = Math.max(1, s / 7); c2.lineCap = "round";
        for (let i = 0; i < 3; i++) { c2.rotate(Math.PI / 3); c2.beginPath(); c2.moveTo(-s / 2, 0); c2.lineTo(s / 2, 0); c2.stroke(); } break;
      case "estrella": c2.beginPath(); for (let i = 0; i < 10; i++) { const r = i % 2 ? s * 0.22 : s * 0.55, a = (i * Math.PI) / 5; c2.lineTo(Math.cos(a) * r, Math.sin(a) * r); } c2.closePath(); c2.fill(); break;
      case "flor": for (let i = 0; i < 5; i++) { c2.rotate((Math.PI * 2) / 5); c2.beginPath(); c2.ellipse(0, -s * 0.3, s * 0.18, s * 0.3, 0, 0, Math.PI * 2); c2.fill(); } break;
      case "confeti": c2.fillRect(-s / 2, -s / 4, s, s / 2); break;
      default: c2.beginPath(); c2.arc(0, 0, s / 3, 0, Math.PI * 2); c2.fill();
    }
    c2.restore();
  }
  const particulas = [];
  let enPortada = true, animando = false;
  function ambiente() {
    if (!fiesta || quieto || !enPortada || document.hidden) return;
    const tipo = TIPO[fiesta], sube = ["sanvalentin", "halloween", "musica", "padre"].includes(fiesta);
    if (particulas.filter((p) => p.ambiente).length < (innerWidth < 700 ? 22 : 40)) {
      const col = COLOR_FIESTA[fiesta];
      particulas.push({ ambiente: true, tipo, x: Math.random() * ancho, y: sube ? alto + 20 : -20, vx: (Math.random() - 0.5) * 20, vy: (sube ? -1 : 1) * (25 + Math.random() * 40),
        g: 0, giro: Math.random() * 6, vg: (Math.random() - 0.5) * 1.2, tam: 8 + Math.random() * 12, vida: 30, alfa: 0.75, color: col[Math.floor(Math.random() * col.length)] });
    }
  }
  function explotar(x, y) {
    const tipo = fiesta ? TIPO[fiesta] : "nota";
    const col = fiesta ? COLOR_FIESTA[fiesta] : COLORES;
    const n = quieto ? 0 : innerWidth < 700 ? 60 : 110;
    for (let i = 0; i < n; i++) {
      const a = Math.random() * Math.PI * 2, v = 260 + Math.random() * 620;
      particulas.push({ tipo: i % 4 === 0 ? "nota" : tipo, x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 180, g: 520, giro: a, vg: (Math.random() - 0.5) * 8,
        tam: 10 + Math.random() * 18, vida: 1.4 + Math.random() * 1.1, alfa: 1, color: col[i % col.length] });
    }
    arrancar();
  }
  let antes = 0;
  function cuadro(t) {
    const dt = Math.min(0.05, (t - antes) / 1000 || 0); antes = t;
    if (Math.random() < 0.18) ambiente();
    c2.setTransform(dpr, 0, 0, dpr, 0, 0); c2.clearRect(0, 0, ancho, alto);
    for (let i = particulas.length - 1; i >= 0; i--) {
      const p = particulas[i];
      p.vy += p.g * dt; p.x += p.vx * dt; p.y += p.vy * dt; p.giro += p.vg * dt; p.vida -= dt;
      if (!p.ambiente) { p.vx *= 0.985; }
      else p.x += Math.sin(t / 900 + p.giro) * 0.3;
      if (p.vida <= 0 || p.y > alto + 40 || p.y < -60) { particulas.splice(i, 1); continue; }
      dibujar(p);
    }
    if (particulas.length || (fiesta && enPortada && !quieto && !document.hidden)) requestAnimationFrame(cuadro);
    else { animando = false; c2.clearRect(0, 0, ancho, alto); }
  }
  function arrancar() { if (!animando) { animando = true; antes = performance.now(); requestAnimationFrame(cuadro); } }
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(([e]) => { enPortada = e.isIntersecting; if (enPortada) arrancar(); }, { threshold: 0.05 }).observe(document.querySelector(".portada"));
  }
  document.addEventListener("visibilitychange", () => { if (!document.hidden) arrancar(); });
  arrancar();

  /* ---------- Rayos de velocidad detrás de la mascota ---------- */
  const lineas = [];
  for (let i = 0; i < 26; i++) {
    const a = (i / 26) * Math.PI * 2 + Math.random() * 0.1, r1 = 300 + Math.random() * 80, r2 = 520 + Math.random() * 160;
    lineas.push(`<line x1="${512 + Math.cos(a) * r1}" y1="${400 + Math.sin(a) * r1}" x2="${512 + Math.cos(a) * r2}" y2="${400 + Math.sin(a) * r2}" stroke="${COLORES[i % 3]}" stroke-width="${3 + (i % 3) * 3}" stroke-linecap="round"/>`);
  }
  rayos.innerHTML = lineas.join("");

  /* ---------- La animación épica ---------- */
  let ocupado = false;
  function epico() {
    if (ocupado) return;
    ocupado = true;
    globo.classList.add("visto");
    boton.classList.add("epico");
    raiz.classList.add("epico");
    if (window.MusicaFVEfecto) window.MusicaFVEfecto();
    // La explosión sale de la punta del dedo levantado (medida en el momento del golpe)
    setTimeout(() => { const q = boton.getBoundingClientRect(); explotar(q.left + q.width * 0.15, q.top + q.height * 0.02); }, quieto ? 0 : 620);
    setTimeout(() => { boton.classList.remove("epico"); raiz.classList.remove("epico"); }, quieto ? 1200 : 2300);
    setTimeout(() => { ocupado = false; }, quieto ? 1300 : 2600);
  }
  boton.addEventListener("click", epico);
  // Para probar sin tocar: ?probar=epico
  if (new URLSearchParams(location.search).get("probar") === "epico") setTimeout(epico, 400);

  /* ---------- Bucle: mirada suave ---------- */
  function vivir(t) {
    calcularObjetivo(t);
    ox += (mx - ox) * 0.14; oy += (my - oy) * 0.14;
    iris.setAttribute("transform", `translate(${ox.toFixed(2)} ${oy.toFixed(2)})`);
    requestAnimationFrame(vivir);
  }
  requestAnimationFrame(vivir);
})();
