/* Música de fondo de MusicaFV: compuesta en vivo por el navegador (Web Audio).
   No usa canciones de nadie: son acordes, arpegios y bajo generados aquí mismo. */
(() => {
  "use strict";
  const raiz = document.documentElement;
  const play = document.getElementById("play");
  const playTexto = document.getElementById("playTexto");
  const control = document.getElementById("controlSonido");
  const controlTexto = document.getElementById("controlTexto");
  const AC = window.AudioContext || window.webkitAudioContext;
  if (!play || !AC) { if (play) play.hidden = true; return; }

  const BPM = 98;
  const NEGRA = 60 / BPM;
  const midi = (n) => 440 * Math.pow(2, (n - 69) / 12);
  // La menor 7 → Fa maj7 → Do maj7 → Sol 6: cálido y un poco nostálgico
  const ACORDES = [
    { bajo: 45, notas: [57, 60, 64, 67] },
    { bajo: 41, notas: [57, 60, 64, 65] },
    { bajo: 48, notas: [55, 60, 64, 71] },
    { bajo: 43, notas: [55, 59, 62, 64] },
  ];
  const ARPEGIO = [0, 1, 2, 3, 2, 1, 3, 2];

  const golpes = [];
  let efectos;
  let ctx, salida, analizador, datos, envio, sonando = false, reloj = null, siguiente = 0, paso = 0, nivel = 0;

  function montar() {
    ctx = new AC();
    salida = ctx.createGain();
    salida.gain.value = 0;
    const comp = ctx.createDynamicsCompressor();
    comp.threshold.value = -18; comp.ratio.value = 3;
    analizador = ctx.createAnalyser();
    analizador.fftSize = 256;
    analizador.smoothingTimeConstant = 0.82;
    datos = new Uint8Array(analizador.frequencyBinCount);
    salida.connect(comp).connect(analizador).connect(ctx.destination);
    efectos = ctx.createGain(); efectos.gain.value = 0.85; efectos.connect(comp);

    // Sala: eco largo hecho con ruido que se apaga
    const sala = ctx.createConvolver();
    const largo = ctx.sampleRate * 3.2;
    const imp = ctx.createBuffer(2, largo, ctx.sampleRate);
    for (let c = 0; c < 2; c++) {
      const d = imp.getChannelData(c);
      for (let i = 0; i < largo; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / largo, 2.6);
    }
    sala.buffer = imp;
    const salaVol = ctx.createGain(); salaVol.gain.value = 0.42;
    sala.connect(salaVol).connect(salida);

    // Eco rítmico (tresillo de corchea)
    const eco = ctx.createDelay(1);
    eco.delayTime.value = NEGRA * 0.75;
    const ecoVuelta = ctx.createGain(); ecoVuelta.gain.value = 0.38;
    const ecoFiltro = ctx.createBiquadFilter(); ecoFiltro.type = "lowpass"; ecoFiltro.frequency.value = 2600;
    eco.connect(ecoFiltro).connect(ecoVuelta).connect(eco);
    ecoFiltro.connect(salida); ecoFiltro.connect(sala);

    envio = { sala, eco };
    efectos.connect(sala);
  }

  /* Efecto épico de la mascota: subida (riser) y caída (drop). Solo suena por un clic. */
  async function efectoEpico() {
    if (!ctx) montar();
    await ctx.resume();
    const t = ctx.currentTime + 0.02, caida = t + 0.62;
    // Subida: ruido filtrado que sube + tono que sube
    const n = ctx.createBufferSource();
    const buf = ctx.createBuffer(1, ctx.sampleRate * 0.7, ctx.sampleRate), d = buf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    n.buffer = buf;
    const bp = ctx.createBiquadFilter(); bp.type = "bandpass"; bp.Q.value = 2.5;
    bp.frequency.setValueAtTime(400, t); bp.frequency.exponentialRampToValueAtTime(7000, caida);
    const nv = ctx.createGain(); nv.gain.setValueAtTime(0.0001, t); nv.gain.exponentialRampToValueAtTime(0.32, caida - 0.03); nv.gain.linearRampToValueAtTime(0, caida);
    n.connect(bp).connect(nv).connect(efectos); n.start(t); n.stop(caida + 0.05);
    const s1 = ctx.createOscillator(); s1.type = "sawtooth";
    s1.frequency.setValueAtTime(110, t); s1.frequency.exponentialRampToValueAtTime(880, caida);
    const lp = ctx.createBiquadFilter(); lp.type = "lowpass"; lp.frequency.value = 2400;
    const sv = ctx.createGain(); sv.gain.setValueAtTime(0.0001, t); sv.gain.exponentialRampToValueAtTime(0.06, caida - 0.03); sv.gain.linearRampToValueAtTime(0, caida);
    s1.connect(lp).connect(sv).connect(efectos); s1.start(t); s1.stop(caida + 0.05);
    // Caída: golpe grave + acorde brillante
    const sub = ctx.createOscillator(); sub.type = "sine";
    sub.frequency.setValueAtTime(140, caida); sub.frequency.exponentialRampToValueAtTime(42, caida + 0.35);
    const subv = ctx.createGain(); subv.gain.setValueAtTime(0.75, caida); subv.gain.exponentialRampToValueAtTime(0.001, caida + 1.4);
    sub.connect(subv).connect(efectos); sub.start(caida); sub.stop(caida + 1.5);
    const filtro = ctx.createBiquadFilter(); filtro.type = "lowpass";
    filtro.frequency.setValueAtTime(5000, caida); filtro.frequency.exponentialRampToValueAtTime(600, caida + 1.2);
    const av = ctx.createGain(); av.gain.setValueAtTime(0.1, caida); av.gain.exponentialRampToValueAtTime(0.001, caida + 1.6);
    filtro.connect(av).connect(efectos);
    [57, 64, 69, 71, 76].forEach((m, i) => {
      [-9, 9].forEach((c) => {
        const o = ctx.createOscillator(); o.type = "sawtooth"; o.frequency.value = midi(m); o.detune.value = c + i;
        o.connect(filtro); o.start(caida); o.stop(caida + 1.7);
      });
    });
    // Si la música está sonando, se agacha un momento para dejar pasar el golpe
    if (sonando) {
      salida.gain.cancelScheduledValues(t);
      salida.gain.setValueAtTime(salida.gain.value, t);
      salida.gain.linearRampToValueAtTime(0.25, caida);
      salida.gain.linearRampToValueAtTime(0.9, caida + 1.6);
    }
  }
  window.MusicaFVEfecto = efectoEpico;

  function colchon(acorde, t, dur) {
    const filtro = ctx.createBiquadFilter();
    filtro.type = "lowpass"; filtro.Q.value = 0.7;
    filtro.frequency.setValueAtTime(500, t);
    filtro.frequency.linearRampToValueAtTime(1400, t + dur * 0.5);
    filtro.frequency.linearRampToValueAtTime(600, t + dur);
    const vol = ctx.createGain();
    vol.gain.setValueAtTime(0, t);
    vol.gain.linearRampToValueAtTime(0.05, t + 1.2);
    vol.gain.setValueAtTime(0.05, t + dur - 0.8);
    vol.gain.linearRampToValueAtTime(0, t + dur + 0.6);
    filtro.connect(vol); vol.connect(salida); vol.connect(envio.sala);
    acorde.notas.forEach((n) => {
      [-7, 7].forEach((cents) => {
        const o = ctx.createOscillator();
        o.type = "sawtooth"; o.frequency.value = midi(n); o.detune.value = cents;
        o.connect(filtro); o.start(t); o.stop(t + dur + 0.7);
      });
    });
  }

  function gota(n, t, fuerza) {
    const o = ctx.createOscillator();
    o.type = "triangle"; o.frequency.value = midi(n + 12);
    const o2 = ctx.createOscillator();
    o2.type = "sine"; o2.frequency.value = midi(n + 24);
    const vol = ctx.createGain();
    vol.gain.setValueAtTime(0, t);
    vol.gain.linearRampToValueAtTime(0.07 * fuerza, t + 0.008);
    vol.gain.exponentialRampToValueAtTime(0.0008, t + 0.55);
    const v2 = ctx.createGain(); v2.gain.value = 0.35;
    o.connect(vol); o2.connect(v2).connect(vol);
    vol.connect(salida); vol.connect(envio.eco); vol.connect(envio.sala);
    o.start(t); o2.start(t); o.stop(t + 0.6); o2.stop(t + 0.6);
  }

  function bajo(n, t, fuerza = 1) {
    golpes.push([t, fuerza]);
    const o = ctx.createOscillator();
    o.type = "sine";
    o.frequency.setValueAtTime(midi(n) * 2, t);
    o.frequency.exponentialRampToValueAtTime(midi(n), t + 0.05);
    const vol = ctx.createGain();
    vol.gain.setValueAtTime(0, t);
    vol.gain.linearRampToValueAtTime(0.22, t + 0.01);
    vol.gain.exponentialRampToValueAtTime(0.001, t + NEGRA * 1.6);
    o.connect(vol).connect(salida);
    o.start(t); o.stop(t + NEGRA * 1.7);
  }

  let ruido;
  function brillo(t, fuerte) {
    if (!ruido) {
      ruido = ctx.createBuffer(1, ctx.sampleRate * 0.2, ctx.sampleRate);
      const d = ruido.getChannelData(0);
      for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    }
    const s = ctx.createBufferSource(); s.buffer = ruido;
    const f = ctx.createBiquadFilter(); f.type = "highpass"; f.frequency.value = 7500;
    const vol = ctx.createGain();
    vol.gain.setValueAtTime(fuerte ? 0.05 : 0.025, t);
    vol.gain.exponentialRampToValueAtTime(0.0005, t + 0.07);
    s.connect(f).connect(vol).connect(salida);
    s.start(t); s.stop(t + 0.1);
  }

  // Cada paso es una corchea; un acorde dura 2 compases (16 corcheas)
  function programar() {
    while (siguiente < ctx.currentTime + 0.15) {
      const corchea = paso % 16;
      const acorde = ACORDES[Math.floor(paso / 16) % ACORDES.length];
      const vuelta = Math.floor(paso / 64);
      if (corchea === 0) colchon(acorde, siguiente, NEGRA * 8);
      if (corchea % 4 === 0) bajo(acorde.bajo, siguiente);
      if (corchea % 8 === 6) bajo(acorde.bajo + 12, siguiente, 0.55);
      if (vuelta > 0 || paso >= 16) {
        const nota = acorde.notas[ARPEGIO[corchea % 8]];
        if (!(corchea === 7 || corchea === 15) || vuelta % 2) gota(nota, siguiente, corchea % 2 ? 0.7 : 1);
      }
      if (paso >= 32) brillo(siguiente, corchea % 2 === 1);
      siguiente += NEGRA / 2;
      paso++;
    }
  }

  function mirar() {
    if (!analizador) return;
    analizador.getByteFrequencyData(datos);
    // El pulso sigue a los golpes del bajo: sube de golpe y se apaga suave
    const ahora = ctx.currentTime;
    while (golpes.length > 1 && golpes[1][0] <= ahora) golpes.shift();
    let objetivo = 0;
    if (sonando && golpes.length && golpes[0][0] <= ahora) objetivo = golpes[0][1] * Math.exp(-(ahora - golpes[0][0]) * 5);
    nivel += (objetivo - nivel) * (objetivo > nivel ? 0.6 : 0.2);
    raiz.style.setProperty("--nivel", nivel.toFixed(3));
    const barras = control.querySelectorAll(".ecualizador i");
    barras.forEach((b, i) => {
      const v = sonando ? Math.pow(datos[2 + i * 9] / 255, 2.2) : 0;
      b.style.setProperty("--alto", (0.18 + v * 0.82).toFixed(3));
    });
    if (sonando || nivel > 0.01) requestAnimationFrame(mirar);
  }

  async function encender() {
    if (!ctx) montar();
    await ctx.resume();
    sonando = true;
    golpes.length = 0;
    siguiente = ctx.currentTime + 0.08;
    paso = 0;
    reloj = setInterval(programar, 25);
    programar();
    salida.gain.cancelScheduledValues(ctx.currentTime);
    salida.gain.setValueAtTime(salida.gain.value, ctx.currentTime);
    salida.gain.linearRampToValueAtTime(0.9, ctx.currentTime + 2);
    pintar();
    requestAnimationFrame(mirar);
  }

  function apagar() {
    sonando = false;
    clearInterval(reloj);
    const t = ctx.currentTime;
    salida.gain.cancelScheduledValues(t);
    salida.gain.setValueAtTime(salida.gain.value, t);
    salida.gain.linearRampToValueAtTime(0, t + 0.8);
    setTimeout(() => { if (!sonando) ctx.suspend(); }, 1600);
    pintar();
  }

  function pintar() {
    raiz.classList.toggle("sonando", sonando);
    play.setAttribute("aria-pressed", sonando);
    play.setAttribute("aria-label", sonando ? "Pausar la música" : "Escuchar música");
    playTexto.textContent = sonando ? "Pausar" : "Escuchar";
    control.hidden = false;
    control.setAttribute("aria-pressed", sonando);
    controlTexto.textContent = sonando ? "Silenciar" : "Escuchar";
  }

  const alternar = () => (sonando ? apagar() : encender());
  play.setAttribute("aria-label", "Escuchar música");
  play.addEventListener("click", alternar);
  control.addEventListener("click", alternar);
  document.addEventListener("visibilitychange", () => { if (document.hidden && sonando) apagar(); });
})();
