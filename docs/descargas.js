(() => {
  "use strict";
  const REPO = "LCk1ng/mi-musica";
  const BASE = `https://github.com/${REPO}/releases`;
  const ARCHIVO = {
    android: "MusicaFV-Android.apk",
    android32: "MusicaFV-Android-32bits.apk",
    windows: "MusicaFV-Windows-Instalador.exe",
  };
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const quieto = matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- ¿Qué aparato tiene el visitante? ---------- */
  function detectar() {
    const ua = navigator.userAgent || "";
    const plat = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || "";
    if (/android/i.test(ua)) return "android";
    if (/iphone|ipad|ipod/i.test(ua) || (/mac/i.test(plat) && navigator.maxTouchPoints > 1)) return "iphone";
    if (/win/i.test(plat) || /windows/i.test(ua)) return "windows";
    if (/mac/i.test(plat)) return "mac";
    if (/linux|x11|cros/i.test(ua + plat)) return "linux";
    return "android";
  }
  const pedido = new URLSearchParams(location.search).get("aparato");
  const aparato = ["android", "windows", "mac", "linux", "iphone"].includes(pedido) ? pedido : detectar();
  const NOMBRE = { android: "Android", windows: "Windows", mac: "Mac", linux: "Linux", iphone: "iPhone" };
  const ICONO = { android: "#i-android", windows: "#i-windows", mac: "#i-apple", linux: "#i-linux", iphone: "#i-apple" };

  const mb = (bytes) => `${Math.max(1, Math.round(bytes / 1048576))} MB`;
  const limpiaVersion = (tag) => (tag || "").replace(/^v/i, "").replace(/-.*$/, "");
  const fecha = (iso) => new Date(iso).toLocaleDateString("es-PE", { day: "numeric", month: "long", year: "numeric" });

  const estado = {
    version: "1.13.2",
    android: { url: `${BASE}/download/v1.13.2-beta/${ARCHIVO.android}`, tam: 51085618 },
    android32: { url: `${BASE}/download/v1.13.2-beta/${ARCHIVO.android32}`, tam: 41365612 },
    windows: { url: `${BASE}/latest/download/${ARCHIVO.windows}`, tam: 13071991 },
  };

  /* ---------- Pintar botones y datos ---------- */
  function pintar() {
    $$("[data-enlace]").forEach((a) => { const d = estado[a.dataset.enlace]; if (d) a.href = d.url; });
    $$('[data-dato="android"]').forEach((s) => (s.textContent = `Versión ${estado.version} · ${mb(estado.android.tam)}`));
    $$('[data-dato="android32"]').forEach((s) => (s.textContent = `(${mb(estado.android32.tam)})`));
    $$('[data-dato="windows"]').forEach((s) => (s.textContent = `Instalador de ${mb(estado.windows.tam)}`));

    const boton = $("#botonPrincipal");
    const texto = $("#botonPrincipalTexto");
    const dato = $("#botonPrincipalDato");
    const aviso = $("#avisoPortada");
    $("use", boton).setAttribute("href", ICONO[aparato]);
    if (aparato === "android" || aparato === "windows") {
      boton.href = estado[aparato].url;
      boton.removeAttribute("aria-disabled");
      texto.textContent = `Descargar para ${NOMBRE[aparato]}`;
      dato.textContent = aparato === "android"
        ? `Versión ${estado.version} · ${mb(estado.android.tam)}`
        : `Instalador de ${mb(estado.windows.tam)} · se pone al día solo al abrirlo`;
      aviso.hidden = true;
    } else {
      boton.removeAttribute("href");
      boton.setAttribute("aria-disabled", "true");
      texto.textContent = `${NOMBRE[aparato]}: muy pronto`;
      dato.textContent = "Aún no está lista para tu aparato";
      aviso.textContent = "Por ahora MusicaFV está para Android y Windows. Si tienes uno de esos, elige abajo.";
      aviso.hidden = false;
    }
  }

  function marcarTuya() {
    const fila = $(`.pista[data-pista="${aparato}"]`);
    if (fila && !fila.classList.contains("pista--pronto")) fila.classList.add("es-tuya");
    encenderAnillo(aparato);
  }
  function encenderAnillo(cual) {
    $$("#anillos i").forEach((i) => i.classList.toggle("activo", i.dataset.anillo === cual));
  }
  $$(".pista").forEach((fila) => {
    const on = () => encenderAnillo(fila.dataset.pista);
    fila.addEventListener("pointerenter", on);
    fila.addEventListener("focusin", on);
    fila.addEventListener("pointerleave", () => encenderAnillo(aparato));
  });

  /* ---------- Novedades (texto de GitHub, con formato sencillo) ---------- */
  const esc = (t) => t.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  function notasHTML(md) {
    const lineas = esc(md || "").replace(/\r/g, "").split("\n");
    let html = "", lista = false;
    const enLinea = (t) => t.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/`(.+?)`/g, "<code>$1</code>");
    for (const l of lineas) {
      const t = l.trim().replace(/^([-*] )?\p{Extended_Pictographic}\uFE0F?\s*/u, "$1");
      if (/^[-*] /.test(t)) { if (!lista) { html += "<ul>"; lista = true; } html += `<li>${enLinea(t.slice(2))}</li>`; continue; }
      if (lista) { html += "</ul>"; lista = false; }
      if (!t) continue;
      if (/^#{1,6} /.test(t)) html += `<h4>${enLinea(t.replace(/^#+ /, ""))}</h4>`;
      else html += `<p>${enLinea(t)}</p>`;
    }
    if (lista) html += "</ul>";
    return html;
  }

  function usarReleases(lista) {
    const publicadas = lista.filter((r) => !r.draft);
    const conArchivo = (nombre) => publicadas.find((r) => r.assets.some((a) => a.name === nombre));
    for (const clave of Object.keys(ARCHIVO)) {
      const r = conArchivo(ARCHIVO[clave]);
      if (!r) continue;
      const a = r.assets.find((x) => x.name === ARCHIVO[clave]);
      estado[clave] = { url: a.browser_download_url, tam: a.size, version: limpiaVersion(r.tag_name) };
    }
    const ultima = publicadas[0];
    // La versión que se muestra es la del APK que de verdad se descarga
    if (estado.android.version) estado.version = estado.android.version;
    if (ultima) {
      const v = limpiaVersion(ultima.tag_name);
      $("#ultimaTitulo").textContent = `Versión ${v}${ultima.prerelease ? " (beta)" : ""}`;
      $("#ultimaFecha").textContent = fecha(ultima.published_at);
      const notas = notasHTML(ultima.body);
      if (notas) $("#ultimaNotas").innerHTML = notas;
    }
    const ul = $("#anteriores");
    ul.innerHTML = "";
    publicadas.slice(1, 7).forEach((r) => {
      const li = document.createElement("li");
      li.innerHTML = `<a href="${esc(r.html_url)}"><b></b><span></span></a>`;
      $("b", li).textContent = r.name || r.tag_name;
      $("span", li).textContent = fecha(r.published_at);
      ul.append(li);
    });
    const todas = document.createElement("li");
    todas.innerHTML = `<a href="${BASE}"><b>Ver todas las versiones en GitHub</b></a>`;
    ul.append(todas);
  }

  async function cargar() {
    try {
      const r = await fetch(`https://api.github.com/repos/${REPO}/releases?per_page=12`, { headers: { Accept: "application/vnd.github+json" } });
      if (!r.ok) throw new Error(r.status);
      usarReleases(await r.json());
    } catch {
      // Sin la API (límite de GitHub): la etiqueta de Android sale de version.json, que no tiene límite.
      try {
        const v = await (await fetch(`https://raw.githubusercontent.com/${REPO}/main/version.json`, { cache: "no-store" })).json();
        if (v.version) estado.version = v.version;
        if (v.android) {
          estado.android.url = `${BASE}/download/${v.android}/${ARCHIVO.android}`;
          estado.android32.url = `${BASE}/download/${v.android}/${ARCHIVO.android32}`;
        }
        if (v.notas) { $("#ultimaTitulo").textContent = `Versión ${v.version}`; $("#ultimaFecha").textContent = ""; $("#ultimaNotas").innerHTML = `<p>${esc(v.notas)}</p>`; }
      } catch { /* se quedan los enlaces fijos de la página */ }
    }
    pintar();
  }

  /* ---------- Pestañas de instalación ---------- */
  const tabs = $$('.selector [role="tab"]');
  function elegirTab(tab, enfocar) {
    tabs.forEach((t) => {
      const si = t === tab;
      t.setAttribute("aria-selected", si);
      t.tabIndex = si ? 0 : -1;
      $("#" + t.getAttribute("aria-controls")).hidden = !si;
    });
    if (enfocar) tab.focus();
  }
  tabs.forEach((t, i) => {
    t.addEventListener("click", () => elegirTab(t));
    t.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
        e.preventDefault();
        elegirTab(tabs[(i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length], true);
      }
    });
  });
  if (aparato === "windows") elegirTab($("#tab-windows"));

  /* ---------- El brillo del disco sigue al puntero ---------- */
  const disco = $("#disco");
  if (disco && !quieto) {
    let meta = 200, actual = 200, ultimoMov = 0;
    addEventListener("pointermove", (e) => {
      const r = disco.getBoundingClientRect();
      const dx = e.clientX - (r.left + r.width / 2), dy = e.clientY - (r.top + r.height / 2);
      meta = (Math.atan2(dy, dx) * 180) / Math.PI + 90;
      ultimoMov = performance.now();
    }, { passive: true });
    const paso = (t) => {
      const musica = document.documentElement.classList.contains("sonando");
      if (document.documentElement.classList.contains("epico")) meta += 9; // tras tocar la mascota: gira a toda velocidad
      else if (musica) meta += 0.5; // con música el brillo gira más rápido
      else if (t - ultimoMov > 2500) meta += 0.12; // sin puntero: gira solo, despacio
      let d = ((meta - actual + 540) % 360) - 180;
      actual += d * 0.06;
      document.documentElement.style.setProperty("--ang", `${actual}deg`);
      requestAnimationFrame(paso);
    };
    requestAnimationFrame(paso);
  }

  /* ---------- La lista se "graba" una vez al aparecer ---------- */
  if (!quieto && "IntersectionObserver" in window) {
    const filas = $$(".pista");
    const io = new IntersectionObserver((entradas) => {
      if (!entradas.some((e) => e.isIntersecting)) return;
      filas.forEach((f, i) => { f.style.animationDelay = `${i * 90}ms`; f.classList.add("grabando"); });
      io.disconnect();
    }, { threshold: 0.2 });
    io.observe($("#listaPistas"));
  }

  pintar();
  marcarTuya();
  cargar();
})();
