// @ts-check
"use strict";
{
  const $ = (/** @type {string} */ id) => /** @type {any} */ (document.getElementById(id));
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const num = (v, d = 2) => (v == null ? "sin dato" : v.toLocaleString("es-AR", { minimumFractionDigits: d, maximumFractionDigits: d }));
  const signo = (v, d) => (v > 0 ? "+" : "") + num(v, d);
  const cm = (v) => (v == null ? "" : `${signo(Math.round(v * 100), 0)} cm`);
  const TZ = "America/Argentina/Buenos_Aires";
  const hora = (s) => (s ? new Date(s).toLocaleString("es-AR", { timeZone: TZ, day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false }).replace(",", "") : "sin hora");
  const aLas = (s) => hora(s).replace(" ", " a las ");
  const dia = (s) => `${+s.slice(8, 10)}/${+s.slice(5, 7)}`;
  const horas = (s) => (Date.now() - +new Date(s)) / 36e5;
  const hace = (s) => { const h = horas(s); return h < 1 ? "hace menos de 1 h" : h < 48 ? `hace ${Math.round(h)} h` : `hace ${Math.round(h / 24)} días`; };
  const KIND = { api: "Medido", modelo: "Satélite y modelos", mixto: "Medido; lluvia por satélite", parte_oficial: "Dicho por el INA", noticia: "Dicho por la prensa", estimacion: "Cálculo nuestro", muestra: "Muestra", sin_dato: "Sin dato" };
  const ESTADO = { normal: "Normal", alerta: "En alerta", evacuacion: "Sobre la marca de evacuación", record: "Récord histórico", sin_umbral: "Sin nivel de alerta definido", sin_dato: "Sin dato" };
  const DREN = { normal: "Desagües: normal", atencion: "Desagües: atención", reflujo: "Puede salir agua por las alcantarillas", reflujo_con_lluvia: "Puede salir agua por las alcantarillas, más si llueve", sin_dato: "Desagües: sin dato" };
  const TEND = { sube: "▲", baja: "▼", estable: "＝" };
  const QUIEN = { noaa: "Dicho por la NOAA", municipio: "Dicho por el Municipio", prefectura: "Dicho por Prefectura" };
  const badge = (k, fuente = "") => `<span class="b ${esc(k)}">${esc(QUIEN[fuente] || KIND[k] || k)}</span>`;
  // Se vuelve a mirar en el navegador: una página abierta puede quedar vieja
  const viejo = (n) => n.stale || horas(n.provenance[0]?.observed_at) > E.headline.ttl_h;
  const esViejo = (n) => (viejo(n) && n.provenance[0] ? `Dato viejo (${hora(n.provenance[0].observed_at).slice(0, 5)})` : viejo(n) ? "Dato viejo" : "");
  const hoyAR = () => new Date().toLocaleDateString("en-CA", { timeZone: TZ });
  /** Cuándo se midió. La hora solo se dice si la fuente la da: la prensa y Paraguay dan solo el día. */
  const medido = (p) => { const d = p.observed_at, h = `${+d.slice(11, 13)}${d.slice(14, 16) === "00" ? "" : d.slice(13, 16)}`;
    return `${p.mode === "noticia" ? `Dato de la prensa del ${dia(d)}` : `Medido el ${dia(d)}${p.source_name.startsWith("DMH") ? "" : ` a las ${h}\u00a0h`}`}; ahora puede estar distinto.`; };
  const grave = (n) => n.status === "evacuacion" || n.status === "record";

  const T = (s) => Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10)) / 864e5;
  // Números de la vista corta. Son los de "vista" en REGLAS.md; una prueba revisa que sean los mismos.
  const DIAS_PROMEDIO = 3, DIAS_CURVA = 21, LLUVIA_ALGO = 15, LLUVIA_MUCHA = 50;
  // Celular parado, acostado y tableta parada. Se detecta solo y se reacomoda al girar.
  const cel = matchMedia("(max-width:600px),(max-width:1000px) and (pointer:coarse)");

  /** @type {any} */ let E = null;
  /** @type {string|null} */ let sel = null;
  let tab = "facil", volver = "", copia = "", quieto = false, ciudad = "corrientes";
  const C = () => E.cities.find((c) => c.id === ciudad) || E.cities[0];
  const nodo = (id) => E.nodes.find((n) => n.id === id);

  // ------------------------------------------------------------ mapa
  // Une los tramos en recorridos completos, de la naciente a Corrientes. El ancho se guarda punto a punto.
  const enPuntos = (/** @type {number[]} */ ids) => ids.map((i) => TRAMOS[i]);
  /** @type {any[]} */ let flotilla = [];
  function recorridos() {
    const main = TRAMOS.map((t, i) => (t.node && t.node !== "iguazu" ? i : -1)).filter((i) => i >= 0);
    const juntos = main.filter((i) => TRAMOS[i].node === "corrientes");
    const py = main.filter((i) => ["asuncion", "clorinda", "formosa"].includes(TRAMOS[i].node));
    const pr = main.filter((i) => !py.includes(i) && !juntos.includes(i));
    const solos = TRAMOS.map((t, i) => (!t.node || t.node === "iguazu" ? [i] : null)).filter(Boolean);
    return [[...pr, ...juntos], py, ...solos].map(enPuntos);
  }
  const FLECHA = "M27 0L5 -12L9 -4.6C-8 -3.6 -22 -2 -38 0C-22 2 -8 3.6 9 4.6L5 12Z";

  function mapa() {
    const N = Object.fromEntries(E.nodes.map((n) => [n.id, n])), svg = $("mapa");
    const foco = document.activeElement?.closest?.(".nodo")?.getAttribute("data-id");
    const capa = (cls, w, f = () => true) => TRAMOS.filter(f).map((t) => `<path class="agua ${cls}" d="${t.d}" stroke-width="${w(t).toFixed(1)}"/>`).join("");
    const sale = (t) => t.node && t.node !== "iguazu" && N[t.node] && grave(N[t.node]);
    const rios = TRAMOS.filter((t) => t.name).map((t) => `<text class="rio${t.main ? " p" : ""}" x="${t.tx}" y="${t.ty}" text-anchor="${t.a}">${esc(t.name)}</text>`).join("");
    const nodos = E.nodes.filter((n) => PUNTOS[n.id]).map((n) => {
      const p = PUNTOS[n.id], m = n.main, dam = n.type === "dam", rojo = grave(n), R = n.id === "corrientes" ? 13 : 9;
      const v = m.level_m != null ? `${num(m.level_m)} m` : m.flow_m3s != null ? `${num(m.flow_m3s, 0)} m³/s` : "";
      const d = m.delta_24h_m != null ? cm(m.delta_24h_m) : m.delta_24h_m3s != null ? signo(m.delta_24h_m3s, 0) : "";
      const vert = n.technical.find((f) => f.key === "q_spill")?.value;
      const extra = n.id === "confluencia" ? "Se juntan los dos ríos" : dam ? (vert ? "Vertedero abierto" : "Vertedero: sin dato") : n.status === "evacuacion" ? "Sobre evacuación" : rojo ? ESTADO[n.status] : ""; // corto: el texto entero pisa el dibujo
      const L = (cls, t, dy) => (t ? `<tspan class="${cls}" x="${p.tx}" dy="${dy}">${t}</tspan>` : "");
      const flecha = n.trend && n.trend !== "estable" ? `<tspan class="${n.trend}">${TEND[n.trend]}</tspan>` : TEND[n.trend] || "";
      const forma = dam ? `<rect class="pdam" x="${p.x - 45}" y="${p.y - 29}" width="90" height="66" rx="8"/>`
        : rojo ? `<circle class="aro" cx="${p.x}" cy="${p.y}" r="${R * 1.75}"/><circle class="pt rojo" cx="${p.x}" cy="${p.y}" r="${R}"/>`
        : `<circle class="pt" cx="${p.x}" cy="${p.y}" r="${R}"/>`;
      return `<g class="nodo${sel === n.id ? " sel" : ""}" role="button" tabindex="0" data-id="${n.id}" aria-label="${esc(`${n.name}. ${v} ${d}. ${ESTADO[n.status]}. ${esViejo(n)} Ver detalle`)}">
        <circle cx="${p.x}" cy="${p.y}" r="38" fill="transparent"/>${forma}
        <text class="lab" x="${p.tx}" y="${p.ty}" text-anchor="${p.a}">${L("n", esc(n.name.split(" (")[0].replace(" Paraná-Paraguay", "")), 0)}${L("v", v && `${v} ${flecha} <tspan class="d${dam ? " dd" : ""}">${d && `(${d})`}</tspan>`, "1.25em")}${L("m", esc(extra), "1.25em")}${L("m vj", esc(esViejo(n)), "1.25em")}</text></g>`;
    }).join("");
    const presas = E.nodes.filter((n) => n.type === "dam" && PUNTOS[n.id]).map((n) => `<use href="#presa" x="${PUNTOS[n.id].x}" y="${PUNTOS[n.id].y}"/>`).join("");
    const chorros = [-24, -8, 8, 24].map((x) => `<path d="M${x - 5.5} -6C${x - 5.5} 6 ${x - 7} 14 ${x - 7} 25H${x + 7}C${x + 7} 14 ${x + 5.5} 6 ${x + 5.5} -6Z" fill="url(#gchorro)"/>`).join("");
    const pilares = [-32, -16, 0, 16, 32].map((x) => `<path d="M${x - 3.5} -19H${x + 3.5}L${x + 4.5} 17H${x - 4.5}Z" fill="url(#gpilar)" stroke="#5d6f80" stroke-width="1"/>`).join("");
    const pc = PUNTOS[ciudad], ancho = 84;
    const tuya = pc ? `<circle class="anillo" cx="${pc.x}" cy="${pc.y}" r="${ciudad === "corrientes" ? 31 : 24}"/><g class="tuya"><rect x="${pc.a === "end" ? pc.tx - ancho : pc.tx}" y="${pc.ty - 38}" width="${ancho}" height="21" rx="10"/><text x="${(pc.a === "end" ? pc.tx - ancho : pc.tx) + ancho / 2}" y="${pc.ty - 23}" text-anchor="middle">Tu ciudad</text></g>` : "";
    $("base").innerHTML = `<defs>
      <linearGradient id="gfle" gradientUnits="userSpaceOnUse" x1="-38" x2="22"><stop offset="0" stop-color="#e8f7ff" stop-opacity="0"/><stop offset=".6" stop-color="#e8f7ff" stop-opacity=".85"/><stop offset="1" stop-color="#fff"/></linearGradient>
      <linearGradient id="gchorro" x2="0" y2="1"><stop offset="0" stop-color="#4f9fc9"/><stop offset="1" stop-color="#e9f7fd"/></linearGradient>
      <linearGradient id="gpilar"><stop offset="0" stop-color="#f7f9fb"/><stop offset="1" stop-color="#a9b6c2"/></linearGradient>
      <linearGradient id="gy" x2="0" y2="1"><stop offset="0" stop-color="#000"/><stop offset=".075" stop-color="#fff"/><stop offset=".95" stop-color="#fff"/><stop offset="1" stop-color="#333"/></linearGradient>
      <linearGradient id="gx"><stop offset="0" stop-color="#000"/><stop offset=".07" stop-color="#000" stop-opacity="0"/><stop offset=".93" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000"/></linearGradient>
      <mask id="bordes" maskUnits="userSpaceOnUse" x="0" y="0" width="760" height="960"><rect width="760" height="960" fill="url(#gy)"/><rect width="760" height="960" fill="url(#gx)"/></mask>
      <filter id="suave" x="-20%" y="-5%" width="140%" height="110%"><feGaussianBlur stdDeviation="3.2"/></filter><filter id="muysuave" x="-20%" y="-5%" width="140%" height="110%"><feGaussianBlur stdDeviation="7"/></filter>
      <g id="presa"><ellipse cy="26" rx="41" ry="7" fill="#fff" opacity=".85"/>${chorros}${pilares}<path d="M-39 -25H39L42 -17H-42Z" fill="#eef2f5" stroke="#5d6f80"/><path d="M-42 -17H42V-12H-42Z" fill="#8fa0af" stroke="#5d6f80" stroke-width=".8"/></g>
    </defs><g mask="url(#bordes)"><g filter="url(#muysuave)">${capa("desborde", (t) => t.w + 40, sale)}</g>${capa("orilla", (t) => t.w + 4)}${capa("cauce", (t) => t.w)}
      <g filter="url(#suave)">${capa("luz", (t) => t.w * 0.45)}</g></g>${presas}`;
    svg.innerHTML = `${rios}${tuya}${nodos}<text class="rio p" x="272" y="938">Sigue hacia Goya, Santa Fe y Rosario</text>`;

    if (foco) /** @type {any} */ (svg.querySelector(`[data-id="${foco}"]`))?.focus({ preventScroll: true });
  }

  // ------------------------------------------------------------ agua
  // Cada recorrido guarda sus puntos en orden, de aguas arriba a aguas abajo. Todo lo que se mueve
  // avanza sobre ese orden, así que el agua no puede ir al revés.
  function prepararAgua() {
    const N = Object.fromEntries(E.nodes.map((n) => [n.id, n])), azar = (a, b) => a + Math.random() * (b - a);
    flotilla = recorridos().map((ts) => {
      const tab = [];
      for (const t of ts) {
        const p = /** @type {SVGPathElement} */ (document.createElementNS("http://www.w3.org/2000/svg", "path")); p.setAttribute("d", t.d);
        const L = p.getTotalLength(), r = N[t.flowNode || t.node]?.flow_ratio ?? 1, fuera = !!(t.node && t.node !== "iguazu" && N[t.node] && grave(N[t.node]));
        for (let s = 0; s < L; s += 3) {
          const a = p.getPointAtLength(Math.max(0, s - 3)), c = p.getPointAtLength(Math.min(L, s + 3)), q = p.getPointAtLength(s), g = Math.atan2(c.y - a.y, c.x - a.x);
          // más caudal que lo habitual = agua más rápida
          tab.push({ x: q.x, y: q.y, g, cos: Math.cos(g), sin: Math.sin(g), w: t.w, fuera, v: 46 * Math.min(2, Math.max(0.8, Math.sqrt(r))) });
        }
      }
      const largo = tab.length * 3, medio = tab.reduce((x, p) => x + p.w, 0) / tab.length;
      const hilos = Array.from({ length: Math.round((largo * medio) / 95) }, () => ({ s: azar(0, largo), u: azar(-0.88, 0.88), k: azar(0.8, 1.35), l: azar(9, 30), a: azar(0.35, 0.95), z: azar(0.9, 2.3), f: azar(0, 6) }));
      const derrame = tab.some((p) => p.fuera) ? Array.from({ length: Math.round(largo / 7) }, () => ({ s: azar(0, largo), u: (Math.random() < 0.5 ? -1 : 1) * azar(3, 22), k: azar(0.18, 0.4), l: azar(6, 15), a: azar(0.3, 0.7), f: azar(0, 6) })) : [];
      const n = Math.max(1, Math.round(largo / 105)), flechas = Array.from({ length: n }, (_, i) => ({ s: (largo * (i + 0.5)) / n }));
      return { tab, largo, hilos, derrame, flechas, onda: 0 };
    });
    pintarAgua(0);
  }
  const cv = $("agua"), cx = cv.getContext("2d"), punta = new Path2D(FLECHA);
  let reloj = 0;
  function pintarAgua(dt) {
    const W = cv.clientWidth, dpr = liviano ? 1 : Math.min(2, devicePixelRatio || 1);
    if (!W || !E) return;
    const w = Math.round(W * dpr), h = Math.round(cv.clientHeight * dpr);
    if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
    const e = w / 760;
    cx.setTransform(e, 0, 0, e, 0, 0); cx.clearRect(0, 0, 760, 960); cx.lineCap = "round";
    for (const r of flotilla) {
      const P = (s) => r.tab[Math.min(r.tab.length - 1, Math.max(0, (s / 3) | 0))];
      const borde = (s) => Math.min(1, s / 40, (r.largo - s) / 30);
      const xy = (s, d) => { const p = P(s); return [p.x - p.sin * d, p.y + p.cos * d]; };
      // agua que se sale del cauce: lenta, por fuera de las orillas
      cx.strokeStyle = "#3f93c6"; cx.lineWidth = 1.7;
      for (const f of r.derrame) {
        f.s = (f.s + P(f.s).v * f.k * dt) % r.largo;
        const p = P(f.s);
        if (!p.fuera) continue;
        const d = (s) => Math.sign(f.u) * (p.w / 2 + Math.abs(f.u)) + Math.sin(s / 15 + f.f) * 2.5;
        cx.globalAlpha = f.a * Math.max(0, borde(f.s)); cx.beginPath(); cx.moveTo(...xy(f.s, d(f.s))); cx.lineTo(...xy(f.s - f.l, d(f.s - f.l))); cx.stroke();
      }
      // olas suaves que cruzan el río
      r.onda = (r.onda + 60 * dt) % 34;
      cx.strokeStyle = "#fff"; cx.lineWidth = 1.5;
      for (let s = r.onda; s < r.largo; s += 34) {
        const a = P(s).w * 0.4; cx.globalAlpha = 0.34 * Math.max(0, borde(s));
        cx.beginPath(); cx.moveTo(...xy(s - 9, -a)); cx.quadraticCurveTo(...xy(s + 7, 0), ...xy(s - 9, a)); cx.stroke();
      }
      // hilos de corriente: más rápidos en el centro, como en un río real
      for (const f of r.hilos) {
        const p = P(f.s); f.s = (f.s + p.v * f.k * (1.25 - 0.7 * f.u * f.u) * dt) % r.largo;
        const d = (s) => (f.u + 0.07 * Math.sin(s / 24 + f.f)) * P(s).w * 0.46;
        cx.globalAlpha = f.a * Math.max(0, borde(f.s)); cx.lineWidth = f.z;
        cx.beginPath(); cx.moveTo(...xy(f.s, d(f.s))); cx.quadraticCurveTo(...xy(f.s - f.l / 2, d(f.s - f.l / 2)), ...xy(f.s - f.l, d(f.s - f.l))); cx.stroke();
      }
      for (const f of r.flechas) {
        f.s = (f.s + P(f.s).v * 0.95 * dt) % r.largo;
        const p = P(f.s), k = 0.36 + p.w / 50;
        cx.save(); cx.translate(p.x, p.y); cx.rotate(p.g); cx.scale(k, k); cx.globalAlpha = Math.max(0, borde(f.s));
        const gr = cx.createLinearGradient(-38, 0, 14, 0); gr.addColorStop(0, "rgba(255,255,255,0)"); gr.addColorStop(1, "#fff");
        cx.fillStyle = gr; cx.fill(punta); cx.lineWidth = 1; cx.strokeStyle = "#2f749f"; cx.globalAlpha *= 0.35; cx.stroke(punta); cx.restore();
      }
    }
    reloj += dt;
    for (const n of E.nodes) {
      const p = PUNTOS[n.id];
      if (!p) continue;
      if (grave(n)) { // punto con problema: resplandor que late
        const k = calmo ? 0.5 : 0.5 - 0.5 * Math.cos(reloj * 2.9), R = (n.id === "corrientes" ? 40 : 28) * (0.85 + 0.45 * k), g = cx.createRadialGradient(p.x, p.y, 0, p.x, p.y, R);
        g.addColorStop(0, "rgba(255,45,45,.9)"); g.addColorStop(0.5, "rgba(246,80,80,.45)"); g.addColorStop(1, "rgba(255,120,120,0)");
        cx.globalAlpha = 0.45 + 0.55 * k; cx.fillStyle = g; cx.beginPath(); cx.arc(p.x, p.y, R, 0, 7); cx.fill();
      } else if (n.type === "dam") { // agua que cae por las compuertas
        cx.strokeStyle = "#fff"; cx.lineWidth = 2;
        for (const x of [-24, -8, 8, 24]) for (let j = 0; j < 3; j++) {
          const y = ((reloj * 42 + j * 10 + (x + 24) * 3) % 30) - 5;
          cx.globalAlpha = 0.9; cx.beginPath(); cx.moveTo(p.x + x - 3 + j * 3, p.y + y); cx.lineTo(p.x + x - 3 + j * 3, p.y + Math.min(26, y + 7)); cx.stroke();
        }
        cx.fillStyle = "#fff";
        for (let j = 0; j < 7; j++) { cx.globalAlpha = 0.75; cx.beginPath(); cx.arc(p.x - 30 + j * 10, p.y + 27 + 2 * Math.sin(reloj * 5 + j * 2), 3 + 2 * Math.abs(Math.sin(reloj * 3 + j)), 0, 7); cx.fill(); }
      }
    }
    cx.globalAlpha = 1;
  }
  let t0 = 0, lento = 0, liviano = false, visible = true;
  function cuadro(t) {
    const real = (t - t0) / 1000; t0 = t;
    if (!quieto && visible && !(sel && innerWidth <= 600) && flotilla.length) {
      // En equipos lentos se dibuja menos agua, pero avanza a la misma velocidad
      lento = lento * 0.9 + real * 0.1;
      if (!liviano && lento > 0.05 && reloj > 2) { liviano = true; for (const r of flotilla) { r.hilos = r.hilos.filter((_, i) => i % 2 === 0); r.derrame = r.derrame.filter((_, i) => i % 2 === 0); } }
      pintarAgua(Math.min(0.2, real));
    }
    requestAnimationFrame(cuadro);
  }
  new IntersectionObserver((e) => { visible = e[0].isIntersecting; }).observe(cv);

  // ------------------------------------------------------------ paneles
  /** Cuánto cambió entre las dos últimas lecturas, siempre con sus fechas. */
  const tendencia = (obs) => {
    const u = obs[obs.length - 1], a = obs.filter((p) => p.date < u?.date).pop();
    if (!a) return "";
    const d = Math.round((u.level_m - a.level_m) * 100);
    return `${d ? `${d > 0 ? "▲ Subió" : "▼ Bajó"} ${num(Math.abs(d), 0)} cm` : "＝ No cambió"}, del ${a.date.slice(0, 7) === u.date.slice(0, 7) ? +a.date.slice(8) : dia(a.date)} al ${dia(u.date)}`;
  };
  function avisoRecord(c, n) {
    const rec = c.record, [r0, r1] = rec.own_estimate_range || [];
    const cruce = !r0 ? "en los próximos días" : r1 && r1 !== r0 ? `entre el ${dia(r0)} y el ${dia(r1)}` : r1 ? "en los próximos días" : `desde el ${dia(r0)}, aunque también puede no llegar`;
    const t = rec.already ? `<strong>Ya superó el máximo de 1983 (${num(rec.level_m)} m).</strong>`
      : rec.own_estimate_date ? `<strong>El río podría pasar el récord de 1983 (${num(rec.level_m)} m) ${cruce}.</strong> Es una estimación, no una alerta oficial: seguí a Defensa Civil.` : "";
    return t && `<span class="avisorec" style="display:block">${t}</span>`;
  }
  /** De dónde sale la altura de esta ciudad: lo dice su propia serie, no la página. */
  const origen = (n) => { const p = n.provenance.find((x) => x.data[0] === "h"), org = p?.source_name.split(",")[0];
    return !p ? "Sin dato" : p.mode === "api" ? `Medido (${org})` : p.mode === "noticia" ? `Dicho por la prensa${p.url ? ` (${org})` : ""}` : p.mode === "parte_oficial" ? `Dicho por ${org}` : KIND[p.mode]; };
  const senal = () => (copia === "buscando" ? `Buscando datos nuevos. Mientras tanto, estos son los guardados, del ${aLas(E.generated_at)}.` : copia ? `No pudimos actualizar. Revisá la señal. Estos datos son del ${aLas(E.generated_at)}.` : E.fetch_warning || (E.mode === "respaldo" ? "No pudimos actualizar. Mostramos los últimos datos guardados." : ""));
  function cabecera() {
    const em = C().emergency; // qué teléfono: REGLAS.md
    if (em) $("avisa").textContent = em.who;
    if (em) $("tel").innerHTML = `En ${esc(em.country)}: <a href="tel:${esc(em.phone)}">${esc(em.phone)}</a>.`;
    const c = C(), n = nodo(c.id), p = n.provenance[0], est = grave(n) ? "rojo" : n.status === "alerta" ? "ambar" : "";
    const modo = senal(), deHoy = p?.observed_at.slice(0, 10) === hoyAR();
    document.title = `${c.name} · Nivel de los Ríos NEA`;
    $("titulo").textContent = `Cómo viene el río en ${c.name}`;
    $("thoy").textContent = deHoy ? `${c.name} hoy` : `${c.name}: última altura medida`; $("tviene").textContent = "Lo que viene de río arriba"; $("tlluvia").textContent = cel.matches ? "Lluvia prevista, próximos 3 días" : `Lluvias que llegan a ${c.name}`; $("tcur").textContent = `Qué pasará en ${c.name}`;
    $("ciudades").innerHTML = E.cities.map((x) => `<button type="button" id="c-${x.id}" data-ciudad="${x.id}" aria-pressed="${x.id === c.id}">${esc(x.name)}</button>`).join("");
    $("chips").innerHTML = `<span class="chip ${est}">${n.status === "sin_umbral" ? `${num(n.main.level_m)} m` : `${esc(ESTADO[n.status])} (${num(n.main.level_m)} m)`}</span>
      ${tendencia(c.observed) ? `<span class="chip">${tendencia(c.observed)}</span>` : ""}<span class="chip ${viejo(n) ? "ambar" : ""}">Última lectura ${esc(p ? hace(p.observed_at) : "sin dato")}</span>${modo ? `<span class="chip ambar">${esc(modo)}</span>` : ""}${copia === "fallo" ? REINTENTAR : ""}`;
    const dr = n.drainage?.status;
    $("hoy").innerHTML = `<div class="hoy"><div class="gran">${num(n.main.level_m)} m</div><div class="chips"><span class="chip ${est}">Río: ${esc(ESTADO[n.status].toLowerCase())}</span>${dr ? `<span class="chip ${/reflujo/.test(dr) ? "rojo" : dr === "atencion" ? "ambar" : ""}">${esc(DREN[dr])}</span>` : ""}</div></div>${p ? `<p><strong>${medido(p)}</strong> <span class="mu">Página actualizada el ${aLas(E.generated_at)}.</span></p>` : ""}${avisoRecord(c, n).replace("display:block", "display:block;margin:10px 0 0")}
      ${n.easy.slice(0, 2).map((x) => `<p>${esc(x.text)}</p>`).join("")}<p><button type="button" class="mas" data-ver="${n.id}">Ver qué puede pasar y qué hacer</button></p><p class="nota">${badge(n.main.source)} ${dr ? "El río y los desagües se miran por separado: puede salir agua por una alcantarilla sin que el río desborde." : "No tenemos la altura a la que empiezan a fallar los desagües de esta ciudad."}</p>`;
    const V = { sube: ["▲", "tr"], baja: ["▼", "tv"], estable: ["＝", ""] };
    // Siempre con el plazo. "Ayer" solo si la lectura es de hoy.
    const cambio = (x, agua, t) => { const p = x.provenance.find((y) => y.data[0] === (agua ? "q" : "h")), ant = p?.observed_at.slice(0, 10) === hoyAR() ? "ayer" : "el día anterior", v = x.type === "dam" ? "suelta" : "trae";
      if (!t) return "";
      if (agua) return t === "estable" ? `${v} casi lo mismo que ${ant}` : `${v} ${t === "sube" ? "más" : "menos"} agua que ${ant}`;
      return t === "estable" ? "casi igual en un día" : `${t === "sube" ? "subió" : "bajó"} ${num(Math.abs(x.main.delta_24h_m) * 100, 0)} cm en un día`; };
    $("viene").innerHTML = `<p>${esc(c.intro)}</p><div class="viene">` + c.upstream.map((u) => {
      const x = nodo(u.node), m = x.main, igu = u.node === "iguazu" && m.flow_m3s != null, agua = x.type === "dam" || igu, t = igu ? m.flow_trend : x.trend, [f, k] = V[t] || ["", ""];
      const v = agua ? `${num(m.flow_m3s, 0)} m³/s${igu ? " en Andresito" : ""}` : m.level_m == null ? "sin dato" : `${num(m.level_m)} m`;
      return `<button type="button" data-ver="${u.node}"><strong>${["clorinda", "asuncion"].includes(u.node) ? "Río Paraguay, en " : ""}${esc(x.name.split(" (")[0])}</strong><span>${v} <b class="${k}">${f}</b> <span class="mu">${cambio(x, agua, t)}</span>${viejo(x) ? ` <span class="b viejo">${esViejo(x)}</span>` : ""}</span><span>llega ${ventana(u.lag_h)}${u.basis === "supuesto" ? ' <span class="mu">(aprox.)</span>' : ""}</span></button>`;
    }).join("") + "</div>" + (c.upstream.some((u) => nodo(u.node).type === "gauge" && !(u.node === "iguazu" && nodo(u.node).main.flow_m3s != null)) ? `<p class="nota">Cada ciudad mide desde su propio cero: los metros de una no se comparan con los de otra.</p>` : "") + caja(c.why.upstream);
  }

  const nube = (p) => `<svg class="ic" viewBox="0 0 24 22" aria-hidden="true">${p < 50 ? '<circle cx="8" cy="8" r="5" fill="#f5b52e"/>' : ""}<path d="M7 15a4 4 0 0 1 .4-8 5.5 5.5 0 0 1 10.4 1.4A3.4 3.4 0 0 1 17.6 15Z" fill="${p < 50 ? "#c3d0dc" : "#8ba0b4"}"/>${p >= 30 ? '<path d="M8.5 17l-1 3M12.5 17l-1 3M16.5 17l-1 3" stroke="#2f86c1" stroke-width="1.7" stroke-linecap="round"/>' : ""}</svg>`;
  const ventana = ([a, b]) => (b <= 6 ? "enseguida (0 a 3 h)" : a === 0 ? `en 0 a ${b / 24} días` : `en ~${a / 24} a ${b / 24} días`);
  function lluvias() {
    const c = C(), filas = E.rain_matrix.filter((r) => r.lag_by_city[c.id]), cor = c.id === "corrientes";
    $("lluvia").innerHTML = `<thead><tr><th>Cuenca o región</th><th>Lluvia últimos 5 días</th><th>Probabilidad de lluvia hoy, y mm en 3 días</th><th>Cómo sigue la lluvia</th><th>Tiempo llegada a ${esc(c.name)}</th><th>Cuánto subiría en ${esc(c.name)}</th></tr></thead><tbody>` +
      filas.map((r) => `<tr><td><strong>${esc(r.name)}</strong><br>${badge(r.kind)}</td><td>${r.last5_mm == null ? "sin dato" : `${num(r.last5_mm, 0)} mm`}</td>
        <td>${r.prob_today == null ? "sin dato" : `Hoy: ${num(r.prob_today, 0)}% ${nube(r.prob_today)}`}${r.next3_mm == null ? "" : `<br><span class="mu">En 3 días: ${num(r.next3_mm, 0)} mm</span>`}</td><td>${esc(r.trend ? r.trend[0].toUpperCase() + r.trend.slice(1) : "sin dato")}</td>
        <td>${ventana(r.lag_by_city[c.id]).replace(/^en /, "")}</td><td>${!cor && !r.local ? `<span class="mu">No lo podemos calcular: nos falta saber cuánta agua pasa por ${esc(c.name)} con cada altura del río</span>` : `${r.impact_cm ? `<strong>+${r.impact_cm[0]} a +${r.impact_cm[1]} cm</strong><br>` : ""}<span class="mu">${esc(r.impact_note || "sin dato")}</span>`}</td></tr>`).join("") + "</tbody>";
    $("pqlluvia").innerHTML = caja(c.why.rain);
    const muestra = filas.some((r) => r.kind === "muestra");
    $("notalluvia").textContent = (muestra ? "Los milímetros y las probabilidades son de muestra. " : "")
      + "El tiempo de llegada es una ventana orientativa, no una hora exacta. " + (cor ? "Los cm salen de pasar la lluvia a caudal y usar solo la curva de Corrientes; no se suman entre filas, porque parte de esa agua ya está en el río." : "");
  }

  /** Las dos barras punteadas. 1: el primer día que la curva pinta como bajada. 2: lo más pronto que podría haber un metro menos.
   *  Salen de `fall`. Si una fecha no existe o no entra en la curva, esa barra no se dibuja (REGLAS.md, sección 3). */
  function barras(f, fin) {
    const k = f.fall && !f.fall.stable ? f.fall : null, u = f.observed[f.observed.length - 1];
    if (!k || !u) return [];
    const baja = k.peak.falls?.[0], menos = k.minus_1m?.early;
    return [k.peak.falling ? { date: u.date, t: "Ya está bajando" } : baja && { date: baja, t: `Bajaría desde el ${dia(baja)}`, corto: `Bajaría: ${dia(baja)}` },
      menos && menos > u.date && { date: menos, t: `1 metro menos: como pronto ${dia(menos)}`, corto: `1 m menos: como pronto ${dia(menos)}`, menos: true }].filter((x) => x && T(x.date) <= fin);
  }
  /** La gráfica del río. todo: con los rombos del INA, todas las líneas de referencia y todos los días medidos. */
  function curva(svg = $("curva"), tip = $("cinfo"), todo = !cel.matches) {
    const f = C(), W = svg.clientWidth || 600;
    tip.hidden = true; // un cartelito abierto quedaría con los números de antes
    const obs = todo ? f.observed : f.observed.slice(-DIAS_CURVA), own = f.own.points, inaTodo = f.ina?.points || [], ina = todo ? inaTodo : [];
    const refs = todo ? f.references : f.references.filter((r) => /^(Evacuación|Máximo)/.test(r.label));
    const ba = barras(f, Math.max(0, ...own.map((p) => T(p.date)))), alto = 16 + 21 * ba.length, H = 304 + alto, m = { l: 40, r: 14, t: alto, b: 30 };
    svg.style.height = `${H}px`;
    const fechas = [...obs, ...own, ...ina].map((p) => T(p.date));
    if (!obs.length) { svg.style.height = "60px"; $("hitos").innerHTML = $("leycurva").innerHTML = ""; svg.innerHTML = `<text x="20" y="40">Sin lecturas</text>`; return; }
    const t0 = Math.min(...fechas), t1 = Math.max(...fechas) + 0.5, vals = [...obs, ...own, ...ina].flatMap((p) => [p.level_m, p.low_m ?? p.level_m, p.high_m ?? p.level_m]).concat(refs.map((r) => r.level_m));
    const lo = Math.floor(Math.min(...vals) - 0.3), hi = Math.max(...vals) + 0.6, salto = hi - lo > 9 ? 2 : 1;
    const X = (s) => m.l + ((T(s) - t0) / (t1 - t0)) * (W - m.l - m.r), Y = (v) => m.t + ((hi - v) / (hi - lo)) * (H - m.t - m.b);
    const COL = { subida: "#c62f2f", meseta: "#d98a00", bajada: "#1b7f47" }, u = obs[obs.length - 1];
    const linea = (a) => a.map((p, i) => `${i ? "L" : "M"}${X(p.date).toFixed(1)} ${Y(p.level_m).toFixed(1)}`).join("");
    let s = "";
    for (let v = lo; v <= hi; v += salto) s += `<path d="M${m.l} ${Y(v)}H${W - m.r}" stroke="#e3eaf1"/><text x="${m.l - 6}" y="${Y(v) + 4}" text-anchor="end">${v} m</text>`;
    for (const r of refs) s += `<path d="M${m.l} ${Y(r.level_m)}H${W - m.r}" stroke="${r.label === "Evacuación" ? "#c62f2f" : "#6b7f93"}" stroke-dasharray="5 4"/><text class="ref" data-y="${Y(r.level_m)}" x="${m.l + 6}" y="${Y(r.level_m) - 5}">${r.label === "Evacuación" ? "Marca de evacuación" : esc(r.label)}: ${num(r.level_m)} m</text>`;
    const paso = Math.ceil((t1 - t0) / (W / 58));
    for (let t = t0; t <= t1; t += paso) { const d = new Date(t * 864e5).toISOString(); s += `<text x="${X(d)}" y="${H - 8}" text-anchor="middle">${dia(d)}</text>`; }
    if (own.length) {
      const b = [{ date: u.date, low_m: u.level_m, high_m: u.level_m }, ...own];
      s += `<path d="${b.map((p, i) => `${i ? "L" : "M"}${X(p.date)} ${Y(p.high_m)}`).join("")}${b.slice().reverse().map((p) => `L${X(p.date)} ${Y(p.low_m)}`).join("")}Z" fill="#7f93a8" opacity=".2"/>`;
    }
    s = `<defs><linearGradient id="ga" x2="0" y2="1"><stop offset="0" stop-color="#5b9fd0" stop-opacity=".5"/><stop offset="1" stop-color="#5b9fd0" stop-opacity=".08"/></linearGradient></defs>` + s
      + `<path d="${linea(obs)}L${X(u.date)} ${Y(lo)}L${X(obs[0].date)} ${Y(lo)}Z" fill="url(#ga)"/><path d="${linea(obs)}" fill="none" stroke="#22405f" stroke-width="2.5"/>`
      + obs.filter((_, i) => (obs.length - 1 - i) % 3 === 0 || obs.length < 8).map((p) => `<circle cx="${X(p.date)}" cy="${Y(p.level_m)}" r="3.2" fill="#22405f"/>`).join("");
    [u, ...own].forEach((p, i, a) => { if (i) s += `<path d="${linea([a[i - 1], p])}" stroke="${COL[p.phase]}" stroke-width="3.5" stroke-linecap="round"/>`; });
    for (const p of ina) s += `<path d="M${X(p.date)} ${Y(p.low_m)}V${Y(p.high_m)}" stroke="#22405f" stroke-width="2"/><rect x="-5" y="-5" width="10" height="10" fill="#fff" stroke="#22405f" stroke-width="2" transform="translate(${X(p.date)} ${Y(p.level_m)}) rotate(45)"/>`;
    const caida = f.fall && !f.fall.stable ? f.fall : null, sal = caida && (caida.below_evac || caida.minus_1m), evac = f.references.find((r) => r.label === "Evacuación");
    if (sal?.mid && sal.late) { // la fecha que todos quieren saber
      const x = X(sal.mid), y = Y(caida.below_evac ? evac.level_m : caida.peak.level_m - 1), q1 = X(sal.early), q3 = sal.late && T(sal.late) <= t1 ? X(sal.late) : W - m.r;
      s += `<path d="M${q1} ${y}H${q3}" stroke="#1b7f47" stroke-width="9" stroke-opacity=".28" stroke-linecap="round"/><path d="M${x} ${y}V${H - m.b}" stroke="#1b7f47" stroke-width="2" stroke-dasharray="3 3"/><circle cx="${x}" cy="${y}" r="6.5" fill="#1b7f47" stroke="#fff" stroke-width="2"/><text class="hito" x="${x}" y="${H - m.b - 10}" text-anchor="${x > W - 60 ? "end" : "start"}" dx="${x > W - 60 ? -7 : 7}">${dia(sal.mid)}</text>`;
    }
    // Cada barra lleva su cartel en la franja de arriba, uno por renglón: no pisan el dibujo ni se pisan entre ellos
    ba.forEach((b, i) => { const x = X(b.date), y = 14 + 21 * (ba.length - 1 - i);
      s += `<path class="barra${b.menos ? " dos" : ""}" d="M${x} ${b.menos ? y + 6 : y - 12}V${H - m.b}"/><text class="barrat${b.menos ? " dos" : ""}" x="${b.menos ? x : x - 7}" y="${y}" text-anchor="${b.menos ? "middle" : "end"}">${b.t}</text>`; });
    s += `<circle cx="${X(u.date)}" cy="${Y(u.level_m)}" r="5" fill="#22405f" stroke="#fff" stroke-width="2"/><text class="hoyt" x="${X(u.date) - 8}" y="${Y(u.level_m) - 12}" text-anchor="end">${num(u.level_m)} m${todo ? ` el ${dia(u.date)}` : ""}</text><path class="cruz" stroke="#22405f" stroke-opacity=".5" d=""/>`;
    svg.innerHTML = s;
    // El cartel de la segunda barra va encima de ella, corrido lo justo para que entre. El de la primera, a su izquierda; si no entra, se acorta
    for (const t of /** @type {any} */ (svg.querySelectorAll(".barrat"))) {
      if (t.classList.contains("dos")) { if (t.getBBox().width > W) t.textContent = ba.find((b) => b.menos).corto; const b = t.getBBox(); t.setAttribute("x", +t.getAttribute("x") + Math.max(0, -b.x) - Math.max(0, b.x + b.width - W)); }
      else if (t.getBBox().x < 0) { t.textContent = ba[0].corto || ba[0].t; const b = t.getBBox(); if (b.x < 0) t.setAttribute("x", +t.getAttribute("x") - b.x); }
    }
    const choca = (b, o) => b.x < o.x + o.width && o.x < b.x + b.width && b.y < o.y + o.height && o.y < b.y + b.height;
    // Los nombres de las líneas de referencia van donde menos cosas tapan: a la izquierda o a la derecha, arriba o abajo de su línea
    const trazo = [...obs, ...own].flatMap((p, i, a) => (i ? [0, .25, .5, .75].map((k) => ({ x: X(a[i - 1].date) + (X(p.date) - X(a[i - 1].date)) * k, y: Y(a[i - 1].level_m + (p.level_m - a[i - 1].level_m) * k), width: 1, height: 1 })) : []));
    const rayas = ba.map((b) => ({ x: X(b.date) - 1, y: 0, width: 2, height: H }));
    for (const t of /** @type {any} */ (svg.querySelectorAll(".ref"))) {
      const pon = ([a, dy]) => { t.setAttribute("text-anchor", a); t.setAttribute("x", a === "start" ? m.l + 6 : W - m.r); t.setAttribute("y", +t.dataset.y + dy); const b = t.getBBox(); return 2 * trazo.filter((o) => choca(b, o)).length + rayas.filter((o) => choca(b, o)).length + (a === "end" ? 5 : 0); };
      if (t.getBBox().width > W - m.l - m.r) t.textContent = t.textContent.replace("Marca de evacuación", "Evacuación").replace(" anterior", ""); // letra grande en pantalla angosta
      const sitios = [["start", -5], ["start", 15], ["end", -5], ["end", 15]]; pon(sitios.reduce((a, b) => (pon(b) < pon(a) ? b : a)));
      svg.append(t);
    }
    // El cartel de la última altura no se corta ni pisa a otro ni a la línea. Si no entra a la izquierda, se prueba a la derecha: arriba y después abajo
    const cartel = svg.querySelector(".hoyt"), otros = [...svg.querySelectorAll(".ref,.hito")].map((t) => /** @type {any} */ (t).getBBox());
    const puntos = [...own, ...ina].map((p) => ({ x: X(p.date), y: Y(p.level_m), width: 0, height: 0 }));
    const lugar = ([lado, dy]) => {
      cartel.setAttribute("text-anchor", lado); cartel.setAttribute("x", X(u.date) + (lado === "end" ? -8 : 8)); cartel.setAttribute("y", Y(u.level_m) + dy);
      const b = cartel.getBBox();
      return (b.x >= m.l && b.x + b.width <= W && b.y >= 0 && b.y + b.height <= H - m.b ? 0 : 100) + [...otros, ...puntos, ...rayas, ...trazo].filter((o) => choca(b, o)).length;
    };
    lugar([["end", -12], ...[-12, -20, -28, -36, -44, -52, 22, 40, 58].map((v) => ["start", v])].map((l) => ({ l, n: lugar(l) })).reduce((a, b) => (b.n < a.n ? b : a)).l);
    const medida = origen(nodo(f.id));
    const todos = [...obs.map((p) => ({ ...p, q: medida })), ...own.map((p) => ({ ...p, q: p.forecast ? `Cálculo nuestro, ${p.phase}` : "Lo que puede pasar" })), ...ina.map((p) => ({ ...p, q: "Pronóstico del INA" }))];
    const medio = (v, borde) => (Math.round((v + .15 * borde) * 2) / 2).toLocaleString("es-AR");
    // Después del día 16 no se da una altura exacta: solo entre qué valores puede estar
    const txt = (p) => `${p.forecast === false ? `entre ${medio(p.low_m, -1)} y ${medio(p.high_m, 1)} m` : `${num(p.level_m)} m`}${p.forecast !== false && p.low_m != null ? ` (${num(p.low_m)} a ${num(p.high_m)})` : ""}${p.pct ? `, ${p.pct} % seguro` : ""}`;
    svg.onpointerdown = svg.onpointermove = (e) => {
      const caja = svg.getBoundingClientRect(), x = e.clientX - caja.left, c = todos.reduce((a, b) => (Math.abs(X(b.date) - x) < Math.abs(X(a.date) - x) ? b : a)), px = X(c.date);
      svg.querySelector(".cruz").setAttribute("d", `M${px} ${m.t}V${H - m.b}`);
      tip.hidden = false;
      tip.innerHTML = `<strong>${dia(c.date)}</strong><br>` + todos.filter((p) => p.date === c.date).map((p) => `${esc(p.q)}: ${txt(p)}`).join("<br>");
      const dedo = e.pointerType === "touch", y = e.clientY - caja.top, abajo = H - m.b - tip.offsetHeight - 8;
      tip.style.left = `${Math.min(Math.max(0, dedo ? px - tip.offsetWidth / 2 : px + 12), W - tip.offsetWidth)}px`;
      // con el dedo no tapa ni la yema ni la línea: va al pie de la gráfica; si ahí están el dedo o la línea, justo encima de la gráfica
      tip.style.top = `${!dedo ? H - m.b - tip.offsetHeight - 60 : Math.max(y, Y(c.level_m)) < abajo - 24 ? abajo : Math.max(-tip.offsetHeight - 4, 4 - caja.top)}px`;
    };
    svg.onpointercancel = () => { tip.hidden = true; svg.querySelector(".cruz").setAttribute("d", ""); }; // el dedo está moviendo la página
    svg.onpointerleave = (e) => { if (e.pointerType === "touch") return; // al levantar el dedo, el valor queda
      tip.hidden = true; svg.querySelector(".cruz").setAttribute("d", ""); };
    const posible = own.find((p) => !p.forecast);
    const leyenda = `<li><i class="i"></i>${esc(medida)}</li>` + [["subida", "s"], ["meseta", "t"], ["bajada", "v"]].filter(([q]) => own.some((p) => p.phase === q)).map(([q, k]) => `<li><i class="i ${k}"></i>${q[0].toUpperCase()}${q.slice(1)}</li>`).join("") + (ina.length ? `<li><i class="i d"></i>Rombo: lo que calcula el INA (publicado el ${dia(f.ina.issued_at)}); la raya, entre qué alturas</li>` : "") + (sal?.late ? `<li><i class="i g"></i>Rango de fechas</li>` : "") + (own.length ? `<li class="mu">Zona gris: el río puede andar por ahí${posible ? `. Desde el ${dia(posible.date)}, no es un pronóstico: es lo que puede pasar` : ""}</li>` : "");
    if (svg !== $("curva")) return leyenda; // la gráfica completa, en su ventana
    $("leycurva").innerHTML = leyenda;
    $("lectura").innerHTML = avisoRecord(f, nodo(f.id))
      + (f.fall?.phrase ? `<strong>${esc(f.fall.phrase.text)}</strong> ${esc(f.fall.phrase.sure)} ${badge("estimacion")}<br>` : "")
      + (f.outlook ? `${esc(f.outlook.text)} ${badge("parte_oficial")} <span class="mu">Reporte del ${dia(f.outlook.at.slice(0, 10))}</span>. <a href="${esc(E.sources[f.outlook.source].url)}" target="_blank" rel="noopener">Leer el reporte</a><br>` : "")
      + (caida?.peak.falls && caida.peak.falls[0] < caida.peak.falls[1] ? `Son dos cálculos distintos: en el nuestro, el río empezaría a bajar el ${dia(caida.peak.falls[0])}; en el del INA, hacia el ${dia(caida.peak.falls[1])}${caida.peak.official_city === f.id ? "" : ` en ${esc(nodo(caida.peak.official_city).name.split(" (")[0])}`}. Por eso nuestra línea baja antes.<br>` : "")
      + (f.fall?.lake ? `${esc(f.fall.lake.now)} ${esc(f.fall.lake.month)} ${badge("api")}` : "")
      + (f.own.notice ? `<span class="mu">${esc(f.own.notice)}</span>` : "")
      + (f.own.missing.length ? `No hay estimación propia: falta ${esc(f.own.missing.join(", "))}.` : "");
    const pronto = (k) => (k.early ? `como pronto, el ${dia(k.early)}` : "");
    const cuando = (k) => (k.when === "no" ? ["más de un mes", pronto(k)] : k.when === "quizas" ? ["quizás en 30 días", `${pronto(k)}; también puede tardar más`]
      : T(k.late) - T(k.early) > E.basin.wide_days ? [`${dia(k.early)} al ${dia(k.late)}`, ""] : [`hacia el ${dia(k.mid)}`, `entre el ${dia(k.early)} y el ${dia(k.late)}`]);
    const hito = (t, v, n, c) => `<div><span>${t}</span><strong>${v}</strong><span class="mu">${n}</span><b>${esc(una(c))}</b></div>`;
    const pk = caida?.peak, dicho = new Set(), una = (t) => { const k = t.split(". ")[0], ya = cel.matches && dicho.has(k); dicho.add(k); return ya && t.startsWith("sin %:") ? "sin %, por lo mismo" : t; }; // en celular la misma razón no se repite en cada fila
    $("hitos").innerHTML = !caida ? "" : hito("Punto más alto", pk.falling ? "ya está bajando" : pk.from === pk.to ? "en los próximos días" : `${dia(pk.from)} al ${dia(pk.to)}`, pk.falling ? "" : `unos ${num(pk.level_m)} m${pk.falls && pk.falls[0] < pk.falls[1] ? `; bajaría desde el ${dia(pk.falls[0])}, o desde el ${dia(pk.falls[1])} según el INA` : ""}`, pk.sure)
      + hito("Baja un metro", ...cuando(caida.minus_1m), caida.minus_1m.sure)
      + (caida.below_evac ? hito(`Baja de la marca de evacuación (${evac.level_m.toLocaleString("es-AR")} m)`, ...cuando(caida.below_evac), caida.below_evac.sure) : "");
    const [res, ...det] = f.why.curve;
    $("porque").innerHTML = res ? `<div class="pq"><strong>Por qué decimos esto</strong> ${badge(res.kind)}<p>${esc(res.text)}</p>${det.length ? `<details><summary>Ver la explicación completa</summary>${det.map((x) => `<p><strong>${esc(x.title)}.</strong> ${esc(x.text)} ${badge(x.kind)}</p>`).join("")}</details>` : ""}</div>` : "";
    // En orden de fecha. Los días que calcula el INA llevan también el nuestro, para poder compararlos.
    const tabla = todo ? todos : [...todos, ...inaTodo.map((p) => ({ ...p, q: "Pronóstico del INA" }))], delIna = new Set(inaTodo.map((p) => p.date)), filas = tabla.filter((p, i) => i >= obs.length - 7 && (i < obs.length + 7 || i >= obs.length + own.length || (i - obs.length) % 7 === 6 || delIna.has(p.date))).sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
    $("tcurva").innerHTML = `<thead><tr><th>Fecha</th><th>Altura</th><th>De dónde sale</th></tr></thead><tbody>${filas.map((p) => `<tr><td>${dia(p.date)}</td><td>${txt(p)}</td><td>${esc(p.q)}</td></tr>`).join("")}</tbody>`;
  }

  // ------------------------------------------------------------ por qué decimos esto
  const caja = (t, k = "estimacion") => (t ? `<div class="pq"><strong>Por qué decimos esto</strong> ${badge(k)}<p>${esc(t)}</p></div>` : "");
  const APORTE = { más: ["▲ Crece", "tr"], menos: ["▼ Afloja", "tv"], igual: ["＝ Igual", ""] };
  function afluentes() {
    const c = C(), b = E.basin, py = ["formosa", "clorinda", "asuncion"].includes(c.id), pr = ["posadas", "itati"].includes(c.id);
    const t = b.tributaries.filter((x) => x.reaches.includes(c.id));
    $("tafl").textContent = `Los afluentes que llegan a ${c.name}`;
    const lim = b.rain_compared; // los límites salen de REGLAS.md
    const veces = (r) => (r == null ? "" : r >= lim.mucha ? `<b>${num(r, 1)} veces lo normal</b>` : r <= lim.poca ? `<b>${num(r, 1)} veces lo normal</b>` : "normal");
    const mm = (x) => (x ? `${num(x.mm, 0)} mm<br><span class="mu">${veces(x.ratio)}</span>` : "sin dato");
    let rio = "";
    $("afl").innerHTML = `<thead><tr><th>Afluente</th><th>Lluvia en 30 días</th><th>Se espera en 7 días</th><th>Último caudal</th><th>Cómo viene</th></tr></thead><tbody>` + t.map((x) => {
      const corte = x.river !== rio ? `<tr class="corte"><th colspan="5">${(rio = x.river) === "parana" ? "Van al Paraná" : "Van al Paraguay"}</th></tr>` : "", [f, k] = APORTE[x.contribution] || ["sin dato", "mu"];
      return `${corte}<tr><td><strong>${esc(x.name)}</strong></td><td>${mm(x.last30)}</td><td>${mm(x.next7)}</td><td>${x.flow_m3s == null ? '<span class="mu">sin medición</span>' : `${num(x.flow_m3s, 0)} m³/s<br><span class="mu">en la represa ${esc(x.flow_place)}, el ${dia(x.flow_at)}</span>`}</td><td><b class="${k}">${f}</b></td></tr>`;
    }).join("") + "</tbody>";
    $("pqafl").innerHTML = caja(c.why.tributaries);
    $("notaafl").textContent = "La lluvia sale de satélites y modelos, no de pluviómetros. " + (pr ? "" : "Los afluentes del Paraguay no publican su caudal al día: ahí solo miramos la lluvia. ") + "“Cómo viene” compara el último caudal con el de una semana antes; si no está medido, compara la lluvia de estos días con la de antes."
      + (t.some((x) => x.id === "iguazu" && x.flow_m3s != null) ? " El Iguazú se mide en dos puntos: acá, en la represa Salto Caxias (Brasil); en “Lo que viene de río arriba”, en Andresito (Misiones), más cerca del Paraná. Por eso los números no son iguales." : "");
    const n = b.nino, d = py ? [n.days_1m.clorinda_con, n.days_1m.clorinda_sin] : [n.days_1m.corrientes_con, n.days_1m.corrientes_sin], mx = Math.max(d[0].median, d[1].median);
    $("nino").innerHTML = `<p>${esc(b.why_nino)}</p><h3>Días que tardó el río en bajar el primer metro</h3><div class="barras">${[["Con El Niño", d[0]], ["Sin El Niño", d[1]]].map(([q, x], i) => `<span>${q}</span><i class="${i ? "" : "n"}" style="width:${(100 * x.median) / mx}%"></i><strong>${x.median} días</strong>`).join("")}</div>
      <p class="nota">Valor del medio de ${d[0].n} crecidas con El Niño y ${d[1].n} sin El Niño desde 1970, medidas en ${py ? "Clorinda" : "Corrientes"}. ${badge("estimacion")}</p>${b.why_days[py ? "clorinda" : "corrientes"] ? `<p>${esc(b.why_days[py ? "clorinda" : "corrientes"])}</p>` : ""}`;
    const k = py ? "clorinda" : "corrientes", cp = b.compare[k], kp = py ? "paraguay_arriba" : "paraguay_medio", g = py ? "Clorinda" : "Corrientes";
    const fila = (q, o, x, cls = "") => `<tr class="${cls}"><td><strong>${q}</strong></td><td>${o == null ? "" : num(o, 1)}</td><td>${num(x.rain[kp], 0)} mm</td><td>${num(x.rain.parana_medio, 0)} mm</td><td>${num(x.level_m)} m</td><td>${x.d30_cm == null ? "?" : `${signo(x.d30_cm, 0)} cm`}</td><td>${x.days_over == null ? "?" : `${x.days_over} días`}</td></tr>`;
    $("comp").innerHTML = `<thead><tr><th>Año</th><th>Fuerza de El Niño</th><th>Lluvia, cuenca del Paraguay</th><th>Lluvia, cuenca del Paraná</th><th>Río en ${g} a esta fecha</th><th>30 días después</th><th>Días sobre evacuación en 6 meses</th></tr></thead><tbody>`
      + fila(`${cp.now.year} (ahora)`, cp.now.oni, cp.now, "ahora") + cp.strong.map((x) => fila(x.year, x.oni, x)).join("") + `<tr><td><strong>Años sin El Niño</strong><br><span class="mu">promedio de ${cp.without.years}</span></td><td></td><td>${num(cp.without.rain[kp], 0)} mm</td><td>${num(cp.without.rain.parana_medio, 0)} mm</td><td>${num(cp.without.level_m)} m</td><td></td><td>${cp.without.days_over} días</td></tr></tbody>`;
    $("pqcomp").innerHTML = caja(b.why_compare[k]);
    $("cnoti").hidden = !b.news.length;
    $("noti").innerHTML = b.news.map((x) => `<li><a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.title)}</a><br><span class="mu">${esc(x.site)}, ${dia(x.date)}</span></li>`).join("");
  }

  function represas() {
    const K = ["q_in", "q_turb", "q_spill", "q_out", "dv"], T = ["Entra", "Turbinado", "Vertido", "Sale", "Queda en el lago"];
    $("trep").innerHTML = `<thead><tr><th>m³/s</th>${T.map((t) => `<th>${t}</th>`).join("")}<th>Lectura</th></tr></thead><tbody>` + E.nodes.filter((n) => n.type === "dam").map((n) => {
      const f = Object.fromEntries(n.technical.map((x) => [x.key, x]));
      return `<tr><td><strong>${esc(n.name)}</strong></td>${K.map((k) => `<td>${f[k]?.value == null ? '<span class="mu">sin dato</span>' : `${k === "dv" ? signo(f[k].value, 0) : num(f[k].value, 0)}<br>${badge(f[k].kind)}`}</td>`).join("")}<td>${hora(f.q_out?.at)}</td></tr>`;
    }).join("") + "</tbody>";
    $("pqrep").innerHTML = caja(E.basin.why_dams);
    const fallas = E.fetch_log.filter((r) => !r.ok);
    $("tfue").innerHTML = Object.entries(E.sources).map(([k, s]) => `<div class="dato"><div><span>${s.url ? `<a href="${esc(s.url)}">${esc(s.name)}</a>` : esc(s.name)}</span>${badge(s.kind, k)}</div><p class="nota">Confianza ${esc(s.confidence)}</p></div>`).join("")
      + (fallas.length ? `<div class="dato"><strong>Fuentes que fallaron en la última actualización</strong><p class="nota">${fallas.map((r) => `${esc(r.what || r.name)} (${esc(r.org || "")})${r.last ? `: se usa el último dato válido, del ${dia(r.last)}` : ""}`).join("<br>")}</p></div>` : "");
  }

  // ------------------------------------------------------------ vista corta: el dato a la vista, el texto en ventanas (README, sección 5)
  /** Cuánto sube o baja por día, promedio de los últimos días medidos. */
  function ritmo(obs) {
    const u = obs[obs.length - 1], a = u && obs.filter((p) => T(p.date) <= T(u.date) - DIAS_PROMEDIO).pop(), n = a ? T(u.date) - T(a.date) : 0;
    return !a || n > 2 * DIAS_PROMEDIO ? null : { cm: Math.round(((u.level_m - a.level_m) * 100) / n), n, desde: a.date, hasta: u.date };
  }
  /** [signo, color, palabra] según suba, baje o quede quieto. */
  const rumbo = (v) => (v == null ? ["", "mu", "sin dato"] : v > 0 ? ["▲", "tr", "sube"] : v < 0 ? ["▼", "tv", "baja"] : ["＝", "", "casi quieto"]);
  const porDia = (r) => (r.cm ? `${rumbo(r.cm)[2]} ${Math.abs(r.cm)} cm por día` : "casi quieto");
  const deTexto = (t) => rumbo(t === "sube" ? 1 : t === "baja" ? -1 : t ? 0 : null);
  const marca = (c) => c.references.find((r) => r.label === "Evacuación");
  const sobre = (c, v) => { const e = marca(c); return !e || v == null ? "" : `<strong>${num(Math.abs(v - e.level_m))} m por ${v >= e.level_m ? "encima" : "debajo"}</strong> de la marca de evacuación <span class="nw">(${e.level_m.toLocaleString("es-AR")} m)</span>`; };
  const abre = (k, t, mas = "") => `<button type="button" class="ab${mas}" data-hoja="${k}">${t}</button>`;
  const cuantaLluvia = (v) => (v >= LLUVIA_MUCHA ? "mucha" : v >= LLUVIA_ALGO ? "algo" : "poca");

  function vista() {
    const c = C(), n = nodo(c.id), p = n.provenance[0], r = ritmo(c.observed), [f] = rumbo(r?.cm), modo = senal(), em = c.emergency, dr = n.drainage?.status;
    $("senal").innerHTML = modo ? `<p>${esc(modo)}</p>${copia === "fallo" ? REINTENTAR : ""}` : ""; $("senal").hidden = !modo;
    $("cciu").innerHTML = E.cities.map((x) => `<option value="${x.id}"${x.id === c.id ? " selected" : ""}>${esc(x.name)}</option>`).join("");
    const rec = avisoRecord(c, n).replace(/<strong>Ya superó/, "<strong>Récord: ya superó").replace(/ Es una estimación.*?Defensa Civil\./, " Es una estimación.").replace(/ class="avisorec" style="display:block"/, "");
    $("alto").className = `nuevo alto ${grave(n) ? "rojo" : n.status === "alerta" ? "ambar" : ""}`;
    $("alto").innerHTML = `<div class="fila"><div><span>Altura del río</span><strong class="gran">${n.main.level_m == null ? "sin dato" : `${num(n.main.level_m)}<small> m</small>`}</strong></div>
        <div class="fle">${r ? `<b aria-hidden="true">${f}</b><strong>${porDia(r)}</strong><small>promedio de ${r.n} días</small>` : "<small>No hay lecturas para decir cuánto cambia por día</small>"}</div></div>
      ${sobre(c, n.main.level_m) ? `<p>${sobre(c, n.main.level_m)}</p>` : n.status === "sin_umbral" ? "<p>Esta ciudad no tiene una marca de evacuación cargada</p>" : ""}${rec ? `<p>${rec}</p>` : ""}${/reflujo/.test(dr) ? `<p>${esc(DREN[dr])}</p>` : ""}
      <p class="cuando">${tendencia(c.observed) ? `${tendencia(c.observed).replace(/^\S+ /, "")}. ` : ""}${p ? medido(p) : "Sin lecturas."}${viejo(n) ? ' <span class="b viejo">Dato viejo</span>' : ""}</p>`;
    $("peligro").innerHTML = `<p><strong>Si ${esc(em.who)} te avisa o ves que el agua se acerca, salí.</strong> Esta página no ordena evacuar.</p><div class="bt"><a class="ab" href="tel:${esc(em.phone)}">Llamar al ${esc(em.phone)}</a>${abre("hacer", "Qué hacer", " lleno")}</div>`;
    const fr = c.fall?.phrase;
    $("frase").innerHTML = fr ? `<strong>${esc(fr.text)}</strong> <span class="mu">${esc(fr.sure)}</span>${c.fall.stable ? " La altura la maneja la represa: por eso no se marca una fecha de bajada." : ""}` : c.own.missing.length ? `No hay estimación propia: falta ${esc(c.own.missing.join(", "))}.` : "";
    $("btcurva").innerHTML = !c.observed.length ? "" : abre("porque", "Ver por qué") + (c.outlook ? abre("ina", "Qué dice el INA") : "") + abre("numeros", "Ver los números");
    // Lo que manda cada río de arriba
    const rios = c.upstream.map((u) => {
      const x = nodo(u.node), igu = u.node === "iguazu" && x.main.flow_m3s != null, agua = x.type === "dam" || igu, t = igu ? x.main.flow_trend : x.trend, [a, k] = deTexto(t), d = x.main.delta_24h_m;
      const que = !t ? "sin dato" : agua ? (t === "sube" ? "manda más agua" : t === "baja" ? "manda menos agua" : "manda lo mismo") : t === "estable" ? "está quieto" : `${t === "sube" ? "subió" : "bajó"} ${num(Math.abs(d) * 100, 0)} cm`;
      return `<button type="button" data-mini="${u.node}"><span><strong>${["clorinda", "asuncion"].includes(u.node) ? `Río Paraguay, en ${esc(x.name)}` : esc(x.name.split(" (")[0])}</strong><small>llega ${ventana(u.lag_h)}</small></span><span><b class="${k}">${a} ${que}</b>${viejo(x) ? `<small class="vj">${esViejo(x)}</small>` : ""}</span></button>`;
    }).join("");
    const af = E.basin.tributaries.filter((x) => x.reaches.includes(c.id)), Q = [["más", "▲", "tr", "Más agua"], ["menos", "▼", "tv", "Menos agua"], ["igual", "＝", "", "Igual"]];
    const van = [["parana", "Paraná"], ["paraguay", "Paraguay"]].map(([k, t]) => { const xs = af.filter((x) => x.river === k); if (!xs.length) return "";
      const con = xs.filter((x) => x.flow_m3s != null).length;
      return `<h4>Ríos que van al ${t} (${xs.length})</h4><ul class="van">${Q.map(([q, a, cl, w]) => { const y = xs.filter((x) => x.contribution === q); return y.length ? `<li><b class="${cl}">${a} ${w}: ${y.length}</b><span>${y.map((x) => esc(x.name.split(" (")[0])).join(" · ")}</span></li>` : ""; }).join("")}</ul><p class="nota">${con === xs.length ? "Caudal medido, contra una semana antes." : con ? `${con} con caudal medido; el resto, según la lluvia.` : "Según la lluvia: su caudal no se publica al día."}</p>`; }).join("");
    $("agua1").innerHTML = (rios ? `<p class="mu">Comparado con el día anterior</p><div class="rios">${rios}</div>` : "") + van + (af.length ? `<div class="bt">${abre("afluentes", `Ver los ${af.length} ríos`)}${abre("viene", "Ver por qué")}${abre("represas", "Ver las represas")}</div>` : "");
    // Lluvia prevista
    const LL = E.rain_matrix.filter((x) => x.next3_mm != null), tope = Math.max(LLUVIA_MUCHA, ...LL.map((x) => x.next3_mm)), NOM3 = { alto_parana: "Alto Paraná", iguazu: "Río Iguazú", paraguay: "Río Paraguay", local: "Corrientes" };
    const suya = (x) => x.local && !!x.lag_by_city[c.id], fila = (x) => `<li class="${suya(x) ? "yo" : ""}"><span>${esc(NOM3[x.id] || x.name.replace("Local ", ""))}</span><i><u style="width:${Math.max(2, (x.next3_mm / tope) * 100)}%"></u></i><b>${num(x.next3_mm, 0)} mm</b><em>${cuantaLluvia(x.next3_mm)}</em></li>`;
    const lista = (t, xs) => (xs.length ? `<h4>${t}</h4><ul class="llu">${xs.sort((a, b) => Number(suya(b)) - Number(suya(a)) || b.next3_mm - a.next3_mm).map(fila).join("")}</ul>` : "");
    $("notabarras").textContent = barras(c, Infinity).length ? "Las barras verdes son fechas estimadas: abajo está cuánto puede tardar cada una." : "";
    $("lluvia1").innerHTML = (LL.length ? lista("En las ciudades del NEA", LL.filter((x) => x.local)) + lista("Río arriba", LL.filter((x) => !x.local)) : "<p>Sin dato de lluvia.</p>") + `<p class="nota">Mucha: ${LLUVIA_MUCHA} mm o más en 3 días. Algo: desde ${LLUVIA_ALGO} mm. Satélite y modelos, no pluviómetros; no medimos cuánto acierta en cada lugar.</p><div class="bt">${abre("lluvias", "Cuánto subiría el río")}</div>`;
    $("mas1").innerHTML = abre("elnino", "El Niño y otras crecidas") + (E.basin.news.length ? abre("noticias", "Noticias") : "") + abre("fuentes", "De dónde sale cada dato");
    $("pagina").textContent = `Página actualizada el ${aLas(E.generated_at)}. No reemplaza los partes ni las alertas oficiales de Prefectura Naval, INA, EBY o Defensa Civil.`;
  }

  // Ventanas. Suman un paso al historial, como el panel: el botón Atrás las cierra. El texto es el mismo cuadro de la computadora, prestado: nada está dos veces.
  const HOJAS = { hacer: ["Qué puede pasar y qué hacer"], porque: ["Por qué decimos esto", "lectura", "porque"], ina: ["Qué dice el INA"], viene: ["Lo que viene de río arriba", "viene"], numeros: ["Los números de la curva", "gnumeros"], afluentes: ["Los afluentes, uno por uno", "gafl"], represas: ["Represas y caudales", "grep"],
    lluvias: ["Lluvias que llegan", "glluvia"], elnino: ["El Niño y las crecidas pasadas", "gnino"], noticias: ["En las noticias", "gnoti"], fuentes: ["De dónde sale cada dato", "tfue"] };
  let devolver = [], despues = null;
  const abierta = () => $("hoja").open || $("mini").open;
  function mostrar(d) { $("tip").hidden = true; history.pushState({ panel: 1 }, ""); document.documentElement.classList.add("con-panel"); d.showModal(); d.scrollTop = 0; }
  function hoja(k) {
    const c = C(), n = nodo(c.id), cu = $("hcuerpo"), [t, ...ids] = HOJAS[k];
    $("htit").textContent = t; cu.innerHTML = ""; $("hoja").classList.toggle("ancha", !!cu && ["afluentes", "represas", "lluvias", "elnino"].includes(k));
    if (k === "hacer") cu.innerHTML = `<div class="facil">${facil(n)}</div><p class="nota">${n.drainage?.status ? "El río y los desagües se miran por separado: puede salir agua por una alcantarilla sin que el río desborde." : "No tenemos la altura a la que empiezan a fallar los desagües de esta ciudad."}</p>`;
    else if (k === "ina") cu.innerHTML = `<p>${esc(c.outlook.text)}</p><p class="nota">Reporte del ${dia(c.outlook.at.slice(0, 10))}. <a href="${esc(E.sources[c.outlook.source].url)}" target="_blank" rel="noopener">Leer el reporte</a></p>${c.ina ? `<p>Las alturas que calcula el INA, publicadas el ${dia(c.ina.issued_at)}, están en “Ver los números”.</p>` : ""}`;
    if (k === "numeros") cu.innerHTML = `<h3>La curva completa</h3><div class="curva"><svg id="curva2" role="img" aria-label="Altura del río: medida, estimada y pronóstico del INA"></svg><div id="cinfo2" class="tip" hidden></div></div><ul class="ley" id="ley2"></ul>`;
    for (const id of ids) { const el = $(id), hueco = document.createComment(id); el.replaceWith(hueco); cu.append(el); devolver.push(() => hueco.replaceWith(el)); }
    cu.querySelectorAll("details").forEach((x) => { x.open = true; });
    mostrar($("hoja"));
    if (k === "numeros") $("ley2").innerHTML = curva($("curva2"), $("cinfo2"), true) || "";
  }
  /** Ventanita del mapa: lo justo, sin tapar la pantalla. */
  function mini(id) {
    const n = nodo(id), c = E.cities.find((x) => x.id === id), m = n.main, r = c && ritmo(c.observed), [a, k] = r ? rumbo(r.cm) : deTexto(n.trend), p = n.provenance[0], dam = n.type === "dam";
    const v = m.level_m != null ? `${num(m.level_m)} m` : m.flow_m3s != null ? `${num(m.flow_m3s, 0)} m³/s` : "", que = r ? porDia(r) : !n.trend ? "" : dam ? (n.trend === "sube" ? "suelta más agua que el día anterior" : n.trend === "baja" ? "suelta menos agua que el día anterior" : "suelta lo mismo que el día anterior") : m.delta_24h_m != null ? `${cm(m.delta_24h_m)} en un día` : "";
    $("mtit").textContent = n.name.split(" (")[0];
    $("mcuerpo").innerHTML = `${v ? `<p class="mv"><strong>${v}</strong>${que ? `<b class="${k}">${a} ${que}</b>` : ""}</p>` : `<p>${id === "confluencia" ? "Acá se juntan el Paraná y el Paraguay." : "Sin dato."}</p>`}${c && sobre(c, m.level_m) ? `<p>${sobre(c, m.level_m)}</p>` : n.status === "record" ? `<p><strong>${ESTADO.record}</strong></p>` : ""}
      ${p ? `<p class="nota">Medido el ${dia(p.observed_at)}${r ? ` · promedio de ${r.n} días` : ""}${viejo(n) ? ' <span class="b viejo">Dato viejo</span>' : ""}</p>` : ""}<div class="bt">${c && id !== ciudad ? `<button type="button" class="ab lleno" data-ciudad="${id}">Ver esta ciudad</button>` : ""}<button type="button" class="ab" data-ver="${id}">Ver detalle</button></div>`;
    mostrar($("mini"));
  }
  /** Cierra la ventana y, si hace falta, sigue con otra cosa cuando el historial ya volvió atrás. */
  const cerrarVentana = (luego = null) => { despues = luego; ($("hoja").open ? $("hoja") : $("mini")).close(); };
  for (const id of ["hoja", "mini"]) {
    $(id).addEventListener("close", () => {
      devolver.forEach((f) => f()); devolver = []; document.documentElement.classList.remove("con-panel");
      if (id === "hoja") $("hcuerpo").innerHTML = "";
      pintar(); // por si llegaron datos nuevos o se giró el teléfono con la ventana abierta
      if (volverA) /** @type {any} */ (document.querySelector(volverA))?.focus({ preventScroll: true });
      if (history.state?.panel) history.back(); else { despues?.(); despues = null; }
    });
    $(id).addEventListener("click", (e) => { const t = /** @type {any} */ (e.target), d = t.closest("[data-ciudad],[data-ver]")?.dataset;
      if (t === $(id) || t.closest(".xx")) cerrarVentana();
      else if (d?.ciudad) cerrarVentana(() => { history.replaceState(null, "", `#${d.ciudad}`); elegir(d.ciudad); setTimeout(() => { $("cciu").focus({ preventScroll: true }); scrollTo({ top: 0, behavior: "instant" }); }, 60); }); // después de que el navegador vuelve a su lugar
      else if (d?.ver) cerrarVentana(() => abrir(d.ver, "ruta")); });
  }
  let volverA = "";
  document.querySelector("main").addEventListener("click", (e) => { const d = /** @type {any} */ (e.target).closest("[data-hoja],[data-mini]")?.dataset;
    if (d?.hoja) { volverA = `[data-hoja="${d.hoja}"]`; hoja(d.hoja); } else if (d?.mini) { volverA = `[data-mini="${d.mini}"]`; mini(d.mini); } });
  $("cciu").addEventListener("change", (e) => { const id = /** @type {any} */ (e.target).value; history.replaceState(null, "", `#${id}`); elegir(id); });
  /** En el teléfono cada fila de una tabla ancha se lee como una ficha: el nombre de la columna va al lado del dato. */
  const fichas = () => document.querySelectorAll("#afl,#lluvia,#trep,#comp").forEach((t) => { const h = [...t.querySelectorAll("thead th")].map((x) => x.textContent); t.querySelectorAll("tbody tr").forEach((f) => [...f.querySelectorAll("td")].forEach((x, i) => { x.dataset.t = i ? h[i] : ""; })); });

  // ------------------------------------------------------------ detalle
  const TABS = [["facil", "Resumen de situación"], ["tecnico", "Técnico"], ["fuentes", "Fuentes"]];
  function detalle() {
    const n = E.nodes.find((x) => x.id === sel);
    if (!n) return;
    $("ptit").textContent = n.name;
    $("psub").textContent = n.type === "gauge" ? ESTADO[n.status] : n.type === "dam" ? "Represa" : "Unión de los dos ríos";
    const tabs = document.querySelector(".tabs");
    tabs.innerHTML = TABS.map(([k, t]) => `<button type="button" role="tab" id="t-${k}" data-tab="${k}" aria-selected="${k === tab}" tabindex="${k === tab ? 0 : -1}">${t}</button>`).join("");
    const c = $("pcuerpo"); c.setAttribute("aria-labelledby", `t-${tab}`);
    c.className = tab;
    c.innerHTML = tab === "facil" ? facil(n) : tab === "tecnico" ? tecnico(n) : fuentes(n);
  }
  const facil = (n) => n.easy.map((x) => `<h3>${esc(x.title)}</h3><p>${esc(x.text)}${x.kind === "estimacion" ? ` ${badge(x.kind)}` : ""}</p>`).join("")
    + `<p class="nota">${n.provenance[0] ? `${badge(n.provenance[0].mode)} Lectura del ${hora(n.provenance[0].observed_at)}` : "Sin lecturas"}${viejo(n) ? ' <span class="b viejo">Dato viejo</span>' : ""}</p>`;
  const dato = (f) => `<div class="dato"><div><span>${esc(f.label)}</span><strong>${f.value == null ? "sin dato" : `${/^d(\d|v)/.test(f.key) ? signo(f.value, f.decimals) : num(f.value, f.decimals)} ${esc(f.unit)}`}</strong></div>
    <p class="nota">${f.value == null ? esc(f.note || "La fuente no lo publica.") : `${badge(f.kind, f.source)} ${hora(f.at)} · confianza ${esc(f.confidence)}${f.note ? ` · ${esc(f.note)}` : ""}`}</p></div>`;
  const aprende = (n) => E.cities.find((c) => c.id === n.id)?.why.learning;
  function tecnico(n) {
    const b = n.hydrology_balance;
    let s = n.technical.map(dato).join("");
    if (b.residual_m3s != null || (n.id === "corrientes" || n.id === "yacyreta")) {
      const lag = (h) => (h ? ` hace ${h} h` : "");
      s += `<h3>Balance por residuo</h3><p class="form">R = salida − suma de entradas, cada una corrida por su tiempo de viaje<br>${b.residual_m3s == null ? `Falta: ${esc(b.missing_sensors.join(", "))}` : `R = ${num(b.out_m3s, 0)} − (${b.inputs_used.map((i) => num(i.value_m3s, 0)).join(" + ")}) = <strong>${signo(b.residual_m3s, 0)} m³/s</strong>`}</p>`
        + b.inputs_used.map((i) => `<p class="nota">${esc(i.name)}${lag(i.lag_h)}: ${num(i.value_m3s, 0)} m³/s</p>`).join("")
        + (b.uncertainty_m3s ? `<p>Margen: ±${num(b.uncertainty_m3s, 0)} m³/s, que en Corrientes equivale a ±${b.uncertainty_cm_range[1]} cm. ${badge("estimacion")}</p>` : "") + `<p>${esc(b.meaning)}</p>`;
    } else if (b.missing_sensors.length) s += `<h3>Balance</h3><p>No se calcula: falta ${esc(b.missing_sensors.join(", "))}.</p>`;
    if (n.id === "corrientes") {
      s += `<h3>Curva altura-caudal e histéresis</h3><p>Se usa la curva única que publica el INA. En una crecida real, a la misma altura pasa más agua cuando el río sube que cuando baja (histéresis), y esa diferencia no está incluida.</p>
        <h3>Lluvia y tiempo de llegada</h3><p>El índice de humedad previa (API, por su nombre en inglés) estima cuánta lluvia todavía guarda el suelo: suma la de los días anteriores, y la más vieja cuenta menos. Si es alto, más lluvia corre hacia el río.</p>` + E.rain_matrix.filter((r) => r.lag_by_city.corrientes).map((r) => `<div class="dato"><div><span>${esc(r.name)}</span><strong>${r.last5_mm == null ? "sin dato" : `${num(r.last5_mm, 0)} mm`}</strong></div>
        <p class="nota">${badge(r.kind)} Índice de humedad previa: ${num(r.api_mm, 0)} mm · llega ${ventana(r.lag_by_city.corrientes)}${r.runoff ? ` · escurre ${num(r.runoff[0] * 100, 0)} a ${num(r.runoff[1] * 100, 0)}% · ΔQ ${num(r.impact_dq_m3s[0], 0)} a ${num(r.impact_dq_m3s[1], 0)} m³/s` : ""}</p></div>`).join("");
    }
    const a = aprende(n);
    if (a) s += `<h3>La cuenta que aprende sola</h3><p>${esc(a.text)}</p><ol>${a.steps.map((x) => `<li>${esc(x)}</li>`).join("")}</ol>`;
    return s || "<p>Sin datos técnicos para este punto.</p>";
  }
  const NOM = { h: "Altura", q: "Caudal" };
  const fuentes = (n) => n.provenance.map((p) => `<div class="dato"><div><span>${NOM[p.data[0]]}: ${p.url ? `<a href="${esc(p.url)}">${esc(p.source_name)}</a>` : esc(p.source_name)}</span>${badge(p.mode)}</div>
    <p class="nota">Serie ${esc(p.data)} · medido ${hora(p.observed_at)} · capturado ${hora(p.captured_at)} · demora ${num(p.publication_lag_h, 1)} h · confianza ${esc(p.confidence)}${p.stale ? ' · <span class="b viejo">Dato viejo</span>' : ""}</p>${p.notes ? `<p class="nota">${esc(p.notes)}</p>` : ""}</div>`).join("")
    + (n.drainage ? `<div class="dato"><div><span>Cota de reflujo de ${esc(n.drainage.place)}: ${esc(E.sources.municipio.name)}</span>${badge("noticia", "municipio")}</div><p class="nota">Confianza ${esc(E.sources.municipio.confidence)}</p></div>` : "")
    + (aprende(n) ? `<h3>De dónde sale el pronóstico</h3><ul>${aprende(n).sources.map(([q, k]) => `<li>${esc(q)}: ${E.sources[k] ? `<a href="${esc(E.sources[k].url)}">${esc(E.sources[k].name)}</a>` : "hoy no se pudo usar"}</li>`).join("")}</ul>` : "")
    + `<p class="nota">Para auditar: <a href="data/estado_parana.json">estado_parana.json</a> tiene todos los valores de esta pantalla.</p>`;

  // El panel suma un paso al historial: el botón Atrás del teléfono lo cierra en vez de salir de la página
  function abrir(id, desde) {
    volver = `#${desde} [data-ver="${id}"],#${desde} [data-id="${id}"]`; sel = id; tab = "facil"; $("tip").hidden = true;
    history.pushState({ panel: 1 }, "");
    document.documentElement.classList.add("con-panel");
    $("fondo").hidden = $("panel").hidden = false; mapa(); detalle(); $("panel").scrollTop = 0; $("panel").focus({ preventScroll: true });
  }
  function ocultar() {
    if (!sel) return false;
    sel = null; $("fondo").hidden = $("panel").hidden = true; document.documentElement.classList.remove("con-panel"); mapa();
    /** @type {any} */ (document.querySelector(volver))?.focus({ preventScroll: true }); // al botón de donde se abrió, sin mover la página
    return true;
  }
  const cerrar = () => { if (ocultar() && history.state?.panel) history.back(); };
  addEventListener("popstate", () => {
    if (abierta()) cerrarVentana(); // Atrás del teléfono
    else { const f = despues; despues = null; ocultar(); f?.(); }
  });

  const M = $("mapa"), de = (e) => e.target.closest?.(".nodo")?.getAttribute("data-id");
  M.addEventListener("click", (e) => { const id = de(e); if (!id) return; if (cel.matches) { volverA = `#mapa [data-id="${id}"]`; mini(id); } else abrir(id, "mapa"); });
  M.addEventListener("keydown", (e) => { const id = de(e); if (id && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); abrir(id, "mapa"); } });
  M.addEventListener("pointermove", (e) => {
    const n = e.pointerType !== "touch" && E?.nodes.find((x) => x.id === de(e)), t = $("tip");
    t.hidden = !n; if (!n) return;
    const m = n.main, v = m.level_m != null ? `${num(m.level_m)} m` : m.flow_m3s != null ? `${num(m.flow_m3s, 0)} m³/s` : "";
    const d = m.delta_24h_m != null ? `${cm(m.delta_24h_m)} en 24 h` : m.delta_24h_m3s != null ? `${signo(m.delta_24h_m3s, 0)} m³/s en 24 h` : "";
    t.innerHTML = `<strong>${esc(n.name)}</strong><br>${[v, d].filter(Boolean).join(" · ")} ${badge(m.source)}`;
    t.style.left = `${Math.min(e.clientX + 14, innerWidth - 260)}px`; t.style.top = `${Math.min(e.clientY + 14, innerHeight - 90)}px`;
  });
  M.addEventListener("pointerleave", () => { $("tip").hidden = true; });
  for (const x of ["viene", "hoy"]) $(x).addEventListener("click", (e) => { if (abierta()) return; const id = e.target.closest("[data-ver]")?.dataset.ver; if (id) abrir(id, x); });
  function elegir(id, foco) {
    if (!E?.cities.some((c) => c.id === id)) return;
    ciudad = id; try { localStorage.setItem("ciudad", id); } catch {}
    pintar(); if (foco) $(`c-${id}`)?.focus({ preventScroll: true });
  }
  $("ciudades").addEventListener("click", (e) => { const id = e.target.dataset.ciudad; if (id) { history.replaceState(null, "", `#${id}`); elegir(id, true); } });
  // El menú lleva a la sección sin borrar la ciudad de la dirección
  document.querySelector("nav").addEventListener("click", (e) => {
    const s = $(/** @type {any} */ (e.target).hash?.slice(1));
    if (!s || e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault(); history.replaceState(history.state, "", `#${ciudad}`);
    s.tabIndex = -1; s.focus({ preventScroll: true }); s.scrollIntoView();
  });
  // En celular, "Hoy" y "Qué pasará" van primero (README, sección 5). Se mueven de verdad, no con CSS,
  // para que el lector de pantalla y el teclado sigan el mismo orden que se ve.
  const [izq, der] = document.querySelectorAll("main>.col");
  const ordenar = () => {
    const enlace = (h) => /** @type {any} */ (document.querySelector(`nav a[href="#${h}"]`));
    document.body.classList.toggle("movil", cel.matches);
    if (cel.matches) { izq.prepend($("ahora"), $("pronostico"), $("cviene"), $("clluvias")); enlace("ruta").before(enlace("pronostico")); }
    else { der.prepend($("ahora"), $("cviene"), $("clluvias")); $("elnino").before($("pronostico")); enlace("ruta").after(enlace("pronostico")); }
  };
  cel.onchange = () => { ordenar(); if (E && !abierta()) pintar(); }; ordenar(); // al girar el teléfono no se recarga: sigue la misma ciudad y la ventana abierta
  // Las tablas anchas avisan que siguen al costado, solo cuando no entran
  const avisar = new ResizeObserver((es) => es.forEach(({ target: t }) => { const c = t.closest(".scroll"); c.previousElementSibling.hidden = c.scrollWidth <= c.clientWidth + 1; }));
  document.querySelectorAll(".scroll").forEach((c) => { avisar.observe(c); avisar.observe(c.firstElementChild); });
  // Un link terminado en #formosa abre directo esa ciudad
  addEventListener("hashchange", () => elegir(location.hash.slice(1)));
  $("fondo").addEventListener("click", cerrar); $("cerrar").addEventListener("click", cerrar);
  document.querySelector(".tabs").addEventListener("click", (e) => { const t = /** @type {any} */ (e.target).dataset.tab; if (t) { tab = t; detalle(); $("panel").scrollTop = 0; $(`t-${t}`).focus(); } });
  document.addEventListener("keydown", (e) => {
    if (!sel) return;
    if (e.key === "Escape") return cerrar();
    const el = /** @type {any} */ (document.activeElement);
    if (el?.dataset?.tab && /^Arrow(Left|Right)$/.test(e.key)) { const i = TABS.findIndex(([k]) => k === tab); tab = TABS[(i + (e.key === "ArrowRight" ? 1 : 2)) % 3][0]; detalle(); $(`t-${tab}`).focus(); }
    if (e.key === "Tab") { // el foco no sale del panel abierto
      const f = [...$("panel").querySelectorAll('button:not([tabindex="-1"]),a,[tabindex="0"]')];
      if (e.shiftKey && (el === f[0] || el === $("panel"))) { e.preventDefault(); f[f.length - 1].focus(); } else if (!e.shiftKey && el === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
    }
  });

  // Si el sistema pide menos movimiento, el agua corre igual (es la información) pero los halos no laten. El botón pausa todo.
  const calmo = matchMedia("(prefers-reduced-motion:reduce)").matches;
  try { const g = localStorage.getItem("pausa"); if (g) quieto = g === "1"; } catch {}
  const pintarPausa = () => { document.body.classList.toggle("quieto", quieto); $("pausa").textContent = quieto ? "▶ Ver animación" : "Pausar animación"; $("pausa").setAttribute("aria-pressed", String(quieto)); };
  $("pausa").addEventListener("click", () => { quieto = !quieto; pintarPausa(); try { localStorage.setItem("pausa", quieto ? "1" : "0"); } catch {} });
  pintarPausa();
  requestAnimationFrame(cuadro);

  function pintar() { cabecera(); mapa(); lluvias(); curva(); afluentes(); represas(); fichas(); if (!abierta()) vista(); if (sel) detalle(); }
  let primera = true;
  function recibir(j) {
    const cambio = j.generated_at !== E?.generated_at;
    E = j; document.body.classList.remove("sin-datos"); document.body.classList.add("listo");
    if (primera) { primera = false; let g = location.hash.slice(1); try { if (!E.cities.some((c) => c.id === g)) g = localStorage.getItem("ciudad") || ""; } catch {} if (E.cities.some((c) => c.id === g)) ciudad = g; }
    const foco = document.activeElement?.id;
    pintar(); if (cambio) prepararAgua();
    if (foco && document.activeElement?.id !== foco) $(foco)?.focus({ preventScroll: true });
  }
  const ESPERA_MS = 20000, REINTENTAR = `<button type="button" class="mas" id="reintentar">Reintentar</button>`;
  let pidiendo = false;
  async function cargar() {
    if (pidiendo) return;
    pidiendo = true;
    const corte = new AbortController(), fin = setTimeout(() => corte.abort(), ESPERA_MS);
    let j = null;
    for (const url of ["data/estado_parana.json", "../data/estado_parana.json"]) {
      try { const r = await fetch(url, { cache: "no-cache", signal: corte.signal }); if (r.ok) { j = await r.json(); break; } } catch {}
    }
    clearTimeout(fin); pidiendo = false;
    if (j) { try { localStorage.setItem("estado14", JSON.stringify(j)); } catch {} copia = ""; return recibir(j); }
    copia = "fallo";
    if (E) { cabecera(); if (!abierta()) vista(); return; }
    document.body.classList.add("sin-datos");
    $("chips").innerHTML = `<div class="avisorec"><strong>No pudimos cargar los datos. Revisá la señal.</strong><br>Si hay peligro, llamá a emergencias. ${$("tel").innerHTML}</div>${REINTENTAR}`;
  }
  for (const x of ["chips", "senal"]) $(x).addEventListener("click", (e) => { if (e.target.id === "reintentar") { e.target.textContent = "Buscando…"; cargar(); } });
  addEventListener("online", cargar);
  // Mientras llega lo nuevo se muestra enseguida la última copia guardada en el teléfono, con su fecha
  try { const j = JSON.parse(localStorage.getItem("estado14") || "null"); if (j) { copia = "buscando"; recibir(j); } } catch { E = null; copia = ""; }
  new ResizeObserver(() => E && curva()).observe($("curva"));
  document.fonts?.addEventListener?.("loadingdone", () => E && curva()); // la letra puede llegar después: cambia el ancho de los carteles
  new ResizeObserver(() => pintarAgua(0)).observe(cv);
  setInterval(cargar, 10 * 60 * 1000);
  cargar();
}
