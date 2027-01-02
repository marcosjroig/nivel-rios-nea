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
  const sinHora = (s) => s?.slice(11, 16) === "00:00"; // el INA pone 00:00 a toda lectura del día: se muestra solo donde está comprobada (HORA_COMPROBADA en scripts/fuentes.py)
  const momento = (s) => (sinHora(s) ? hora(s).slice(0, 5) : hora(s));
  const aLas = (s) => hora(s).replace(" ", " a las ");
  const dia = (s) => `${+s.slice(8, 10)}/${+s.slice(5, 7)}`;
  const fecha = (s) => `<span class="nw">${s.slice(8, 10)}-${s.slice(5, 7)}-${s.slice(0, 4)}</span>`;
  const horas = (s) => (Date.now() - +new Date(s)) / 36e5;
  const KIND = { api: "Medido", modelo: "Modelos de lluvia", mixto: "Medido; lluvia calculada por un modelo", parte_oficial: "Dicho por el INA", noticia: "Dicho por la prensa", estimacion: "Cálculo nuestro", muestra: "Muestra", sin_dato: "Sin dato" };
  const ESTADO = { normal: "Normal", alerta: "En alerta", evacuacion: "Sobre la marca de evacuación", record: "Récord histórico", sin_umbral: "Sin nivel de alerta definido", sin_dato: "Sin dato" };
  const DREN = { normal: "Desagües: normal", atencion: "Desagües: atención", reflujo: "Puede salir agua por las alcantarillas", reflujo_con_lluvia: "Puede salir agua por las alcantarillas, más si llueve", sin_dato: "Desagües: sin dato" };
  const TEND = { sube: "▲", baja: "▼", estable: "＝" };
  const QUIEN = { noaa: "Dicho por la NOAA", municipio: "Dicho por el Municipio", prefectura: "Dicho por Prefectura", eby: "Dicho por Yacyretá" };
  const badge = (k, fuente = "") => `<span class="b ${esc(k)}">${esc(QUIEN[fuente] || KIND[k] || k)}</span>`;
  // Se vuelve a mirar en el navegador: una página abierta puede quedar vieja
  const viejo = (n) => { const p = n.provenance[0]; return n.stale || horas(p?.observed_at) > (p?.data[0] === "q" ? E.headline.ttl_flow_h || 66 : E.headline.ttl_h); }; // un caudal sale un día después que una altura
  /** En el mapa: "Dato viejo" si falta uno que ya tendría que estar. Si es lo último que publican, solo la fecha. */
  const deQueDia = (n) => { const p = n.provenance[0], v = esViejo(n); return v ? (cel.matches ? v.replace("Dato viejo (", "Viejo (") : v) : p && horas(p.observed_at) > E.headline.ttl_h ? `del ${dia(p.observed_at)}` : ""; };
  const esViejo = (n) => (viejo(n) && n.provenance[0] ? `Dato viejo (${hora(n.provenance[0].observed_at).slice(0, 5)})` : viejo(n) ? "Dato viejo" : "");
  /** Cuándo se midió. La hora solo se dice si la fuente la da: la prensa, Paraguay y el INA dan solo el día. */
  const medido = (p) => { const d = p.observed_at, h = `${+d.slice(11, 13)}${d.slice(14, 16) === "00" ? "" : d.slice(13, 16)}`;
    return `${p.mode === "noticia" ? `Dato de la prensa del ${dia(d)}` : `Medido el ${dia(d)}${sinHora(d) && !E.live?.series?.[p.data.slice(2)]?.hour_ok ? "" : ` a las ${h}\u00a0h`}`}; ahora puede estar distinto.`; };
  const grave = (n) => n.status === "evacuacion" || n.status === "record";

  const T = (s) => Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10)) / 864e5;
  // Números de la vista corta. Son los de "vista" en REGLAS.md; una prueba revisa que sean los mismos.
  const DIAS_PROMEDIO = 3, DIAS_CURVA = 21, LLUVIA_ALGO = 15, LLUVIA_MUCHA = 50, CAMBIO_CAUDAL = 0.1, ATRASO_H = 6, REPORTE_H = 96;
  // Celular parado, acostado y tableta parada. Se detecta solo y se reacomoda al girar.
  const cel = matchMedia("(max-width:600px),(max-width:1000px) and (pointer:coarse)");

  /** @type {any} */ let E = null;
  /** @type {string|null} */ let sel = null;
  let tab = "facil", volver = "", copia = "", quieto = false, ciudad = "corrientes";
  const C = () => E.cities.find((c) => c.id === ciudad) || E.cities[0];
  const nodo = (id) => E.nodes.find((n) => n.id === id);

  // ------------------------------------------------------------ la altura de hoy, pedida al INA desde acá (REGLAS.md, "La altura de hoy no espera a GitHub")
  // E.live dice qué series pedir y con qué límites: sale de scripts/fuentes.py. Sin eso, o si el INA falla, queda lo que ya había.
  /** El día y la hora de Argentina, escritos como en los datos. */
  const local = (/** @type {number} */ ms) => `${new Date(ms - 3 * 36e5).toISOString().slice(0, 16)}-03:00`;
  const hoy = () => local(Date.now()).slice(0, 10), masDias = (s, n) => new Date((T(s) + n) * 864e5).toISOString().slice(0, 10);
  const calculado = () => local(+new Date(E.generated_at)).slice(0, 10), pasoElDia = () => calculado() < hoy();
  /** @type {{at:number, ok:boolean, filas:any[]}} */ let vivo = { at: 0, ok: false, filas: [] };
  let pidiendoVivo = false;
  try { const v = JSON.parse(localStorage.getItem("vivo1") || "null"); if (Array.isArray(v?.filas) && v.at <= Date.now()) vivo = { at: +v.at || 0, ok: true, filas: v.filas }; } catch {}
  /** Lecturas creíbles y más nuevas que la última que ya teníamos: serie correcta, dentro de los límites, no del futuro y sin saltos imposibles. */
  function lecturas(s, u, desde) {
    const ts = new Map();
    for (const o of vivo.filas) {
      const t = Date.parse(o?.timestart), v = o?.valor == null || o.valor === "" ? NaN : Math.round(Number(o.valor) * 100) / 100;
      if (o?.series_id === s.id && t > desde && t <= Date.now() && v >= s.min && v <= s.max) ts.set(t, v);
    }
    const out = []; let [t0, v0] = [desde, u.level_m];
    for (const [t, v] of [...ts].sort((a, b) => a[0] - b[0])) {
      if (Math.abs(v - v0) > s.jump_m * Math.min(3, Math.max(1, (t - t0) / 864e5))) continue;
      out.push({ date: local(t).slice(0, 10), level_m: v, at: local(t) }); [t0, v0] = [t, v];
    }
    return out;
  }
  const medidas = (c) => (c.nuevas?.length ? [...c.observed, ...c.nuevas] : c.observed);
  const ultimaNueva = (c) => c.nuevas?.[c.nuevas.length - 1];
  /** Pone la altura nueva en todo lo que dice cómo está el río: cuadro, mapa, ventanitas y tabla. La curva y las fechas no: son de la última cuenta, y se dice. */
  function ponerVivo() {
    const sueltos = (E.sueltos ??= {});
    for (const id in E.live?.series || {}) { // las ciudades y Puerto Iguazú, que está solo en el mapa
      const s = E.live.series[id], n = nodo(id), p = n?.provenance[0], c = E.cities.find((x) => x.id === id) || (sueltos[id] ??= { id, record: {}, observed: n ? [{ date: p?.observed_at.slice(0, 10), level_m: n.main.level_m }] : [] }), u = c.observed[c.observed.length - 1];
      if (!p || u?.level_m == null || p.data !== "h_" + c.id || !p.source_name.startsWith("INA")) continue;
      c.desde ??= p.observed_at;
      const nuevas = lecturas(s, u, +new Date(c.desde));
      if (!nuevas.length) continue;
      c.nuevas = nuevas;
      const todas = medidas(c), v = nuevas[nuevas.length - 1], antes = (k) => { const a = todas.filter((x) => T(x.date) === T(v.date) - k).pop(); return a ? Math.round((v.level_m - a.level_m) * 100) / 100 : null; }, d = antes(1);
      const tec = (k) => n.technical.find((f) => f.key === k), ev = tec("evac")?.value, al = tec("alert")?.value, rec = c.record.level_m, dr = n.drainage;
      Object.assign(n.main, { level_m: v.level_m, delta_24h_m: d });
      n.trend = d == null ? null : d >= 0.02 ? "sube" : d <= -0.02 ? "baja" : "estable";
      n.stale = false; Object.assign(p, { observed_at: v.at, captured_at: local(vivo.at), publication_lag_h: (vivo.at - +new Date(v.at)) / 36e5, stale: false, notes: null });
      for (const [k, x] of /** @type {any[]} */ ([["level", v.level_m], ["d24", d], ["d72", antes(3)]])) if (tec(k)) Object.assign(tec(k), { value: x, at: v.at });
      n.status = rec != null && v.level_m > rec ? "record" : ev == null || al == null ? "sin_umbral" : v.level_m >= ev ? "evacuacion" : v.level_m >= al ? "alerta" : "normal";
      if (rec != null) c.record.already = v.level_m >= rec;
      if (dr) dr.status = v.level_m >= dr.reflux_level_m ? (/^reflujo/.test(dr.status) ? dr.status : "reflujo") : v.level_m >= dr.reflux_level_m - 0.3 ? "atencion" : "normal";
    }
  }
  /** Un solo pedido por todas las ciudades. No insiste: espera entre uno y otro, no pide con la pestaña tapada ni si ya están todas las de hoy. */
  async function pedirVivo() {
    const L = E?.live, ids = Object.values(L?.series || {}).map((s) => s.id);
    if (!ids.length || pidiendoVivo || document.hidden || Date.now() - vivo.at < (vivo.ok ? L.every_min : L.retry_min) * 6e4) return;
    if (E.cities.every((c) => !L.series[c.id] || medidas(c).slice(-1)[0]?.date === hoy())) return;
    pidiendoVivo = true;
    const corte = new AbortController(), fin = setTimeout(() => corte.abort(), L.wait_s * 1000);
    let filas = null;
    try {
      const r = await fetch(`${L.url}?series_id=${ids.join(",")}&timestart=${masDias(hoy(), -7)}&timeend=${masDias(hoy(), 2)}&format=json`, { signal: corte.signal, credentials: "omit", referrerPolicy: "no-referrer" });
      const j = r.ok ? await r.json() : null;
      if (Array.isArray(j)) filas = j.filter((o) => ids.includes(o?.series_id)).map((o) => ({ series_id: o.series_id, timestart: o.timestart, valor: o.valor }));
    } catch {}
    clearTimeout(fin); pidiendoVivo = false;
    vivo = filas?.length ? { at: Date.now(), ok: true, filas } : { ...vivo, at: Date.now(), ok: false };
    if (!vivo.ok) return;
    try { localStorage.setItem("vivo1", JSON.stringify({ at: vivo.at, filas })); } catch {}
    recibir(E);
  }
  /** Los textos los escribió la última cuenta. Si ya hay una altura más nueva, o ya es otro día, «hoy» y «ahora» se cambian por la fecha que tenían. */
  function fechar() {
    const gen = dia(calculado());
    const texto = (s, d) => s.split(/(?<=[.:;]) /).map((f) => { const r = /mm\b|lluv|llov/i.test(f) ? gen : d;
      return f.replace(/\bque hoy\b/g, `que el ${d}`).replace(/\bcomo hoy\b/g, `como el ${d}`).replace(/\bHoy tiene\b/g, `El ${d} tenía`).replace(/\bA(hora) (sube|baja)\b/g, (_, __, v) => `Al ${d} ${v === "sube" ? "subía" : "bajaba"}`).replace(/\bmenos que ahora\b/g, `menos que el ${d}`)
        .replace(/\bEstá llegando ahora\b/g, `Al ${d} estaba llegando`).replace(/\bComo ahora suelta\b/g, `Como el ${d} soltaba`).replace(/\b([Ll]os )?próximos (\d+) días\b/g, (_, l, n) => `${l || ""}${n} días que siguen al ${r}`); }).join(" ");
    const andar = (o, d) => { for (const k in o) if (typeof o[k] === "string") o[k] = texto(o[k], d); else if (o[k] && typeof o[k] === "object") andar(o[k], d); };
    for (const c of E.cities) if (c.nuevas?.length || pasoElDia()) for (const x of [c.fall, c.why, nodo(c.id)?.easy]) if (x) andar(x, dia(c.observed[c.observed.length - 1]?.date || calculado()));
    if (pasoElDia()) for (const n of E.nodes) if (!E.cities.some((c) => c.id === n.id)) andar(n.easy, dia(n.provenance[0]?.observed_at || calculado()));
  }
  /** De cuándo es la cuenta, si la altura que se ve es más nueva o si ya pasó el día. */
  function deCuando(c) {
    const v = ultimaNueva(c), u = c.observed[c.observed.length - 1], q = v && c.own.points.find((p) => p.date === v.date), fuera = q && q.low_m != null ? (v.level_m > q.high_m ? "más alto" : v.level_m < q.low_m ? "más bajo" : "") : "";
    return v ? `Cuenta hecha con la altura del ${dia(u.date)} (${num(u.level_m)} m). La del ${dia(v.date)} (${num(v.level_m)} m) todavía no entró.${fuera ? ` El río está ${fuera} de lo que esa cuenta esperaba.` : ""}`
      : pasoElDia() ? `Cuenta hecha el ${dia(calculado())}${u ? `, con la altura del ${dia(u.date)}` : ""}. Todavía no hay una más nueva.` : "";
  }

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
      const ci = E.cities.find((c) => c.id === n.id), rc = ci && ritmo(medidas(ci)), va = rc ? (rc.cm > 0 ? "sube" : rc.cm < 0 ? "baja" : "estable") : n.trend; // en las ciudades, el mismo promedio que el recuadro de la altura
      const p = PUNTOS[n.id], m = n.main, dam = n.type === "dam", rojo = grave(n), R = n.id === "corrientes" ? 13 : 9;
      const v = m.level_m != null ? `${num(m.level_m)} m` : m.flow_m3s != null ? `${num(m.flow_m3s, 0)} m³/s` : "";
      const d = rc ? `${signo(rc.cm, 0)} cm/día` : m.delta_24h_m != null ? cm(m.delta_24h_m) : m.delta_24h_m3s != null ? signo(m.delta_24h_m3s, 0) : "";
      const vert = n.technical.find((f) => f.key === "q_spill")?.value;
      const extra = n.id === "confluencia" ? "Se juntan los dos ríos" : dam ? (vert ? "Vertedero abierto" : "Vertedero: sin dato") : n.status === "evacuacion" ? "Sobre evacuación" : rojo ? ESTADO[n.status] : ""; // corto: el texto entero pisa el dibujo
      const L = (cls, t, dy) => (t ? `<tspan class="${cls}" x="${p.tx}" dy="${dy}">${t}</tspan>` : "");
      const flecha = va && va !== "estable" ? `<tspan class="${va}">${TEND[va]}</tspan>` : TEND[va] || "";
      const forma = dam ? `<rect class="pdam" x="${p.x - 45}" y="${p.y - 29}" width="90" height="66" rx="8"/>`
        : rojo ? `<circle class="aro" cx="${p.x}" cy="${p.y}" r="${R * 1.75}"/><circle class="pt rojo" cx="${p.x}" cy="${p.y}" r="${R}"/>`
        : `<circle class="pt" cx="${p.x}" cy="${p.y}" r="${R}"/>`;
      return `<g class="nodo${sel === n.id ? " sel" : ""}" role="button" tabindex="0" data-id="${n.id}" aria-label="${esc(`${n.name}. ${v} ${d}. ${ESTADO[n.status]}. ${esViejo(n)} Ver detalle`)}">
        <circle cx="${p.x}" cy="${p.y}" r="38" fill="transparent"/>${forma}
        <text class="lab" x="${p.tx}" y="${p.ty - (n.id === "iguazu" && cel.matches ? 10 : 0)}" text-anchor="${p.a}">${L("n", esc(n.name.split(" (")[0].replace(" Paraná-Paraguay", "")), 0)}${L("v", v && `${v} ${flecha} <tspan class="d${dam ? " dd" : ""}">${d && `(${d})`}</tspan>`, "1.25em")}${L("m", esc(extra), "1.25em")}${L("m vj", esc(deQueDia(n)), "1.25em")}</text></g>`;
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
  /** Con la altura de la curva poco confiable (number_ok falso) no se da el día: sale de esa misma curva. */
  function avisoRecord(c, n) {
    const rec = c.record, [r0, r1] = rec.own_estimate_range || [];
    const cruce = !r0 ? "en los próximos días" : r1 && r1 !== r0 ? `entre el ${dia(r0)} y el ${dia(r1)}` : r1 ? "en los próximos días" : `desde el ${dia(r0)}, aunque también puede no llegar`;
    const t = rec.already ? `<strong>Ya superó el máximo de 1983 (${num(rec.level_m)} m).</strong>`
      : rec.own_estimate_date ? `<strong>El río podría pasar el récord de 1983 (${num(rec.level_m)} m)${c.fall?.evidence?.number_ok === false ? ".</strong> No podemos decir qué día." : ` ${cruce}.</strong>`} Es una estimación, no una alerta oficial: seguí a Defensa Civil.` : "";
    return t && `<span class="avisorec" style="display:block">${t}</span>`;
  }
  /** De dónde sale la altura de esta ciudad: lo dice su propia serie, no la página. */
  const origen = (n) => { const p = n.provenance.find((x) => x.data[0] === "h"), org = p?.source_name.split(",")[0];
    return !p ? "Sin dato" : p.mode === "api" ? `Medido (${org})` : p.mode === "noticia" ? `Dicho por la prensa${p.url ? ` (${org})` : ""}` : p.mode === "parte_oficial" ? `Dicho por ${org}` : KIND[p.mode]; };
  const senal = () => (copia === "buscando" ? `Buscando datos nuevos. Mientras tanto, estos son los guardados, del ${aLas(E.generated_at)}.` : copia ? `No pudimos actualizar. Revisá la señal. Estos datos son del ${aLas(E.generated_at)}.` : [atrasada(), E.fetch_warning || (E.mode === "respaldo" ? "No pudimos actualizar. Mostramos los últimos datos guardados." : "")].filter(Boolean).join(" "));
  /** Una frase, arriba de todo, si la última actualización tiene más de ATRASO_H horas. */
  const atrasada = () => { const c = C(), p = nodo(c.id)?.provenance[0], alDia = E.live?.series?.[c.id] && p?.source_name.startsWith("INA") && vivo.ok && Date.now() - vivo.at < 2 * E.live.every_min * 6e4 && !viejo(nodo(c.id));
    return horas(E.generated_at) <= ATRASO_H ? "" : `Página atrasada: se actualizó el ${aLas(E.generated_at)}. ${alDia ? "La altura sí es la última del INA; el resto puede haber cambiado." : "El río y la lluvia pueden haber cambiado."}`; };
  function cabecera() {
    const em = C().emergency; // qué teléfono: REGLAS.md
    if (em) $("avisa").textContent = em.who;
    if (em) $("tel").innerHTML = `En ${esc(em.country)}: <a href="tel:${esc(em.phone)}">${esc(em.phone)}</a>.`;
    const c = C(), modo = senal();
    $("tcur").textContent = `Qué pasará en ${c.name}`;
    $("ciudades").innerHTML = E.cities.map((x) => `<button type="button" id="c-${x.id}" data-ciudad="${x.id}" aria-pressed="${x.id === c.id}">${esc(x.name)}</button>`).join("");
    $("chips").innerHTML = modo ? `<span class="chip ambar">${esc(modo)}</span>${copia === "fallo" ? REINTENTAR : ""}` : ""; // la altura, el cambio y la fecha están en el recuadro grande
    $("viene").innerHTML = `<p>${esc(c.intro)}</p>${caja(c.why.upstream)}`;
  }

  const nube = (p) => `<svg class="ic" viewBox="0 0 24 22" aria-hidden="true">${p < 50 ? '<circle cx="8" cy="8" r="5" fill="#f5b52e"/>' : ""}<path d="M7 15a4 4 0 0 1 .4-8 5.5 5.5 0 0 1 10.4 1.4A3.4 3.4 0 0 1 17.6 15Z" fill="${p < 50 ? "#c3d0dc" : "#8ba0b4"}"/>${p >= 30 ? '<path d="M8.5 17l-1 3M12.5 17l-1 3M16.5 17l-1 3" stroke="#2f86c1" stroke-width="1.7" stroke-linecap="round"/>' : ""}</svg>`;
  const ventana = ([a, b]) => (b <= 6 ? "enseguida (0 a 3 h)" : a === 0 ? `en 0 a ${b / 24} días` : `en ~${a / 24} a ${b / 24} días`);
  function lluvias() {
    const c = C(), filas = E.rain_matrix.filter((r) => r.lag_by_city[c.id]), cor = c.id === "corrientes";
    $("lluvia").innerHTML = `<thead><tr><th>Cuenca o región</th><th>Lluvia últimos 5 días</th><th>Probabilidad de lluvia ${pasoElDia() ? `el ${dia(calculado())}` : "hoy"}, y mm en 3 días</th><th>Cómo sigue la lluvia</th><th>Tiempo llegada a ${esc(c.name)}</th><th>Cuánto subiría en ${esc(c.name)}</th></tr></thead><tbody>` +
      filas.map((r) => `<tr><td><strong>${esc(r.name)}</strong><br>${badge(r.kind)}</td><td>${r.last5_mm == null ? "sin dato" : `${num(r.last5_mm, 0)} mm`}</td>
        <td>${r.prob_today == null ? "sin dato" : `${pasoElDia() ? `El ${dia(calculado())}` : "Hoy"}: ${num(r.prob_today, 0)}% ${nube(r.prob_today)}`}${r.next3_mm == null ? "" : `<br><span class="mu">En 3 días: ${num(r.next3_mm, 0)} mm</span>`}</td><td>${esc(r.trend ? r.trend[0].toUpperCase() + r.trend.slice(1) : "sin dato")}</td>
        <td>${ventana(r.lag_by_city[c.id]).replace(/^en /, "")}</td><td>${!cor && !r.local ? `<span class="mu">No lo podemos calcular: nos falta saber cuánta agua pasa por ${esc(c.name)} con cada altura del río</span>` : `${r.impact_cm ? `<strong>+${r.impact_cm[0]} a +${r.impact_cm[1]} cm</strong><br>` : ""}<span class="mu">${esc(r.impact_note || "sin dato")}</span>`}</td></tr>`).join("") + "</tbody>";
    $("pqlluvia").innerHTML = caja(c.why.rain);
    const muestra = filas.some((r) => r.kind === "muestra");
    $("notalluvia").textContent = (muestra ? "Los milímetros y las probabilidades son de muestra. " : "")
      + "El tiempo de llegada es una ventana orientativa, no una hora exacta. " + (cor ? "Los cm salen de pasar la lluvia a caudal y usar solo la curva de Corrientes; no se suman entre filas, porque parte de esa agua ya está en el río." : "");
  }

  const FLE = `<svg class="flecha" viewBox="0 0 44 20" role="img" aria-label="al"><path d="M3 10H34" stroke-width="4"/><path d="M27 3L37 10L27 17Z"/></svg>`;
  /** Las dos barras punteadas. 1: cuándo dejaría de subir (empieza el punto más alto). 2: el primer día que la curva pinta como bajada.
   *  Salen de `fall.peak`. Si una fecha no existe o no entra en la curva, esa barra no se dibuja (REGLAS.md, sección 3). */
  function barras(f, fin) {
    const k = f.fall && !f.fall.stable ? f.fall : null, u = f.observed[f.observed.length - 1];
    if (!k || !u || k.evidence?.number_ok === false) return []; // si la altura no es confiable, sus fechas tampoco
    if (superada(f)) return []; // el río ya desmintió ese punto más alto
    const tope = k.peak.from, baja = k.peak.falls?.[0];
    return [k.peak.falling ? { date: u.date, t: "Ya está bajando" } : tope && { date: tope, t: T(tope) <= T(u.date) ? "Casi no subiría más" : `Dejaría de subir: ${parteDelMes(tope).slice(2)}` },
      !k.peak.falling && baja && { date: baja, t: `Empezaría a bajar: ${parteDelMes(baja).slice(2)}`, dos: true }].filter((x) => x && T(x.date) <= fin);
  }
  /** La altura nueva ya contradice el punto más alto de la cuenta: lo pasó, o la cuenta decía que bajaba y subió. */
  const superada = (f) => { const v = ultimaNueva(f), k = f.fall?.peak, u = f.observed[f.observed.length - 1]; return !!(v && k && (v.level_m > Math.max(k.level_m, k.top8_m ?? k.level_m) || (k.falling && v.level_m > u.level_m))); };
  /** Sin un rango medido no se da el día exacto en que dejaría de subir o empezaría a bajar: se dice la parte del mes. */
  const parteDelMes = (s) => { const [, m, d] = s.slice(0, 10).split("-").map(Number); return `${d <= 10 ? "a principios" : d <= 20 ? "a mediados" : "a fines"} de ${MES[m - 1]}`; };
  const MES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
  // Los dibujitos de cada renglón de "por qué" (fall.evidence)
  const ICO = { baja: "▼", sube: "▲", lluvia: `<svg viewBox="0 0 24 24"><path d="M7 14a4 4 0 0 1 .4-8 5.5 5.5 0 0 1 10.4 1.4A3.4 3.4 0 0 1 17.6 14ZM8.5 17l-1 4M12.5 17l-1 4M16.5 17l-1 4"/></svg>`, ina: "◇", neutro: "＝" };
  const renglon = (dir, html, clase = "") => `<li class="${esc(dir)}${clase}"><span class="pqi" aria-hidden="true">${ICO[dir] || ICO.neutro}</span><p>${html}</p></li>`;
  const PRUEBAS = `<button type="button" class="ab" data-hoja="pruebas">Ver las pruebas</button>`;
  /** "Cómo llegamos a esta conclusión" (fall.evidence.reasons, scripts/razones.py). Cerrada: la conclusión y su probabilidad. Lo que no se midió no aparece. */
  function razones(c) {
    const r = c.fall?.evidence?.reasons, el = $("razones"), antes = razonesDe === c.id ? el.querySelector("details") : null, abierto = !!antes?.open, como = !!antes?.classList.contains("ver"); razonesDe = c.id; // un dato nuevo no cierra lo que se está leyendo
    const junto = (t) => esc(t).replace(/(\d) (m|mm|cm|días)\b/g, "$1\u00a0$2"); // el número no se separa de su unidad
    const fila = (x) => renglon(x.dir, `<span class="cq"><strong>${junto(x.text.replace(/\.$/, ""))}</strong>${x.pct == null && !x.tag ? "" : ` <b${x.pct == null ? ' class="med"' : ""}>${x.pct == null ? esc(x.tag) : `${x.pct} %`}</b>`}</span>${x.why ? `<span class="cpq">${junto(x.why)}</span>` : ""}${x.proof ? `<span class="cpq"><b>${x.pct == null ? "Cuántas veces pasó" : `Por qué ${x.pct}\u00a0%`}:</b> ${junto(x.proof)}</span>` : ""}`);
    const linea = (t, x) => (x ? `<p class="lin"><strong>${t}</strong> ${junto(x)}</p>` : ""), num1 = (t, ...x) => (x.some(Boolean) ? `<h4>${t}</h4>${x.filter(Boolean).map((y) => `<p>${esc(y)}</p>`).join("")}` : "");
    const h = !r ? "" : `<details><summary><strong>Cómo llegamos a esta conclusión</strong><span>${esc(r.claim)} <b class="nw">Probabilidad: ${r.pct} %</b>${r.total_warning ? ` <em class="avm">${esc(r.total_warning)}</em>` : ""}</span></summary>`
      + `<p class="lin">Buscamos en el pasado días parecidos a hoy. Cada % dice en cuántos de cada 100 se cumplió.</p><ul class="cau">${[...r.causes, ...r.against].map(fila).join("")}</ul>`
      + (r.average_of ? `<div class="tot"><p class="cq"><strong>Promedio de los ${r.average_of} cálculos</strong> <b>${r.pct} %</b></p><p>(${r.causes.filter((x) => x.pct != null).map((x) => x.pct).join(" + ")}) ÷ ${r.average_of} = ${r.pct}</p>${r.check_text ? `<p>${esc(r.check_text)}${r.check_warning ? ` <strong>${esc(r.check_warning)}</strong>` : ""}</p>` : ""}</div>` : "")
      + linea("Margen de error:", r.margin_text) + linea("Qué puede fallar:", r.risk) + linea("Los datos:", r.base)
      + `<button type="button" class="ab" aria-expanded="false">${COMO[0]}</button><div class="num">`
      + r.causes.map((x) => num1(esc(x.text), x.how)).join("") + num1("Todo junto", r.check_text, r.total_how) + num1("Margen de error", r.margin_flood, r.margin_how) + num1("En caso de que…", ...r.if, r.if_how) + num1("Lo que no sabemos", r.unknown, r.unknown_how)
      + num1("Lo que ya pasó", ...r.past.map((x) => `${x.text} ${x.how}`)) + num1("Cuánto erran los datos", ...r.data.map((x) => `${x.name}: ${x.error_text}`)) + PRUEBAS + "</div></details>";
    if (h !== razonesHtml) { el.innerHTML = razonesHtml = h; const d = el.querySelector("details"); if (d) { d.open = abierto; verComo(como); } } else if (!abierto && h) { el.querySelector("details").open = false; verComo(false); } // la curva se vuelve a dibujar seguido: si nada cambió no se toca, para no perder el foco del teclado
  }
  /** Muestra u oculta, de una sola vez, todos los números. */
  function verComo(si) { const b = $("razones").querySelector(".ab[aria-expanded]"); b.parentElement.classList.toggle("ver", si); b.setAttribute("aria-expanded", String(si)); b.textContent = COMO[+si]; }
  const COMO = ["Ver los números", "Ocultar los números"];
  let razonesDe = "", razonesHtml = "";
  /** La gráfica del río. todo: con todas las líneas de referencia. En celular, además, sin los rombos del INA y con menos días medidos. */
  function curva(svg = $("curva"), tip = $("cinfo"), todo = false) {
    $("dela").textContent = deCuando(C()); $("dela").hidden = !$("dela").textContent;
    const f = C(), W = svg.clientWidth || 600;
    tip.hidden = true; // un cartelito abierto quedaría con los números de antes
    const corta = !todo && cel.matches, obs = corta ? f.observed.slice(-DIAS_CURVA) : f.observed, own = f.own.points, inaTodo = f.ina?.points || [], ina = corta ? [] : inaTodo;
    const refs = todo ? f.references : f.references.filter((r) => /^(Evacuación|Máximo)/.test(r.label));
    const ba = barras(f, Math.max(0, ...own.map((p) => T(p.date)))), alto = 16 + 21 * ba.length, H = 304 + alto, m = { l: 40, r: 14, t: alto, b: 30 };
    svg.style.height = `${H}px`;
    const fechas = [...obs, ...own, ...ina].map((p) => T(p.date));
    if (!obs.length) { svg.style.height = "60px"; $("hitos").innerHTML = $("leycurva").innerHTML = $("razones").innerHTML = razonesHtml = ""; svg.innerHTML = `<text x="20" y="40">Sin lecturas</text>`; return; }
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
      s += `<path class="barra${b.dos ? " dos" : ""}" d="M${x} ${b.dos ? y + 6 : y - 12}V${H - m.b}"/><text class="barrat${b.dos ? " dos" : ""}" x="${b.dos ? x : x - 7}" y="${y}" text-anchor="${b.dos ? "middle" : "end"}">${b.t}</text>`; });
    s += `<circle cx="${X(u.date)}" cy="${Y(u.level_m)}" r="5" fill="#22405f" stroke="#fff" stroke-width="2"/><text class="hoyt" x="${X(u.date) - 8}" y="${Y(u.level_m) - 12}" text-anchor="end">${num(u.level_m)} m${!corta || f.nuevas?.length || pasoElDia() ? ` el ${dia(u.date)}` : ""}</text><path class="cruz" stroke="#22405f" stroke-opacity=".5" d=""/>`;
    svg.innerHTML = s;
    // El cartel de la segunda barra va encima de ella, corrido lo justo para que entre. El de la primera, a su izquierda; si no entra, se corre
    for (const t of /** @type {any} */ (svg.querySelectorAll(".barrat"))) {
      if (t.classList.contains("dos")) { const b = t.getBBox(); t.setAttribute("x", +t.getAttribute("x") + Math.max(0, -b.x) - Math.max(0, b.x + b.width - W)); }
      else if (t.getBBox().x < 0) { const b = t.getBBox(); if (b.x < 0) t.setAttribute("x", +t.getAttribute("x") - b.x); const r = /** @type {any} */ (t.previousElementSibling); r.setAttribute("d", r.getAttribute("d").replace(/^M(\S+) \S+V/, `M$1 ${+t.getAttribute("y") + 6}V`)); } // si no entra al costado, la barra empieza debajo del cartel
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
      return (b.x >= m.l && b.x + b.width <= W && b.y >= 0 && b.y + b.height <= H - m.b ? 0 : 100) + 9 * otros.filter((o) => choca(b, o)).length + [...puntos, ...rayas, ...trazo].filter((o) => choca(b, o)).length;
    };
    lugar([["end", -12], ...[-12, -20, -28, -36, -44, -52, 22, 40, 58].map((v) => ["start", v])].map((l) => ({ l, n: lugar(l) })).reduce((a, b) => (b.n < a.n ? b : a)).l);
    const medida = origen(nodo(f.id));
    const todos = [...obs.map((p) => ({ ...p, q: medida })), ...own.map((p) => ({ ...p, q: p.forecast ? `Cálculo nuestro, ${p.phase}` : "Lo que puede pasar" })), ...ina.map((p) => ({ ...p, q: "Pronóstico del INA" }))];
    const medio = (v, borde) => (Math.round((v + .15 * borde) * 2) / 2).toLocaleString("es-AR");
    // Después del día 16 no se da una altura exacta: solo entre qué valores puede estar
    const txt = (p) => `${p.forecast === false ? `entre ${medio(p.low_m, -1)} y ${medio(p.high_m, 1)} m` : `${num(p.level_m)} m`}${p.forecast !== false && p.low_m != null ? ` (${num(p.low_m)} a ${num(p.high_m)})` : ""}${p.pct >= 80 ? `, qué tan seguro: ${Math.floor(p.pct / 10)} de 10` : ""}`;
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
    const leyenda = `<li><i class="i"></i>${esc(medida)}</li>` + [["subida", "s"], ["meseta", "t"], ["bajada", "v"]].filter(([q]) => own.some((p) => p.phase === q)).map(([q, k]) => `<li><i class="i ${k}"></i>${q[0].toUpperCase()}${q.slice(1)}</li>`).join("") + (ina.length ? `<li><i class="i d"></i>Rombo: lo que calcula el INA (publicado el ${dia(f.ina.issued_at)}); la raya, entre qué alturas</li>` : "") + (sal?.late ? `<li><i class="i g"></i>Rango de fechas</li>` : "") + (own.length ? `<li class="mu">Zona gris: el río puede andar por ahí${posible && f.fall?.evidence?.number_ok !== false ? `. Desde el ${dia(posible.date)} es más dudoso` : ""}${f.fall?.certainty?.range_this_flood == null ? "" : `. En esta crecida, a 7 días, acertó ${f.fall.certainty.range_this_flood} de cada 100 veces`}</li>` : "");
    if (svg !== $("curva")) return leyenda; // la gráfica completa, en su ventana
    $("leycurva").innerHTML = leyenda;
    $("lectura").innerHTML = avisoRecord(f, nodo(f.id))
      + (caida?.peak.falls && caida.peak.falls[0] < caida.peak.falls[1] ? `Son dos cálculos distintos: en el nuestro, el río empezaría a bajar ${parteDelMes(caida.peak.falls[0])}; en el del INA, hacia el ${dia(caida.peak.falls[1])}${caida.peak.official_city === f.id ? "" : ` en ${esc(nodo(caida.peak.official_city).name.split(" (")[0])}`}. Por eso nuestra línea baja antes.<br>` : "")
      + (f.fall?.lake ? `${esc(f.fall.lake.now)} ${esc(f.fall.lake.month)} ${badge("api")}` : "")
      + (f.own.notice ? `<span class="mu">${esc(f.own.notice)}</span>` : "")
      + (f.own.missing.length ? `No hay estimación propia: falta ${esc(f.own.missing.join(", "))}.` : "");
    // Cuándo: la fecha estimada con su rango (scripts/fechas.py). Nunca una fecha sola (REGLAS.md, sección 3)
    // Sin rango no hay fecha
    const de10 = (k) => +(/(\d+) de cada 10/.exec(k?.estimate?.sure || "")?.[1] || 0), cuando = (k) => { const e = k.estimate;
      if (!e?.from) return ["todavía no se puede decir", "", 0];
      if (!e.date) return [`después del ${fecha(e.from)}`, "", de10(k)];
      return [`hacia el ${fecha(e.date)}`, e.to ? `Entre el ${fecha(e.from)} y el ${fecha(e.to)}` : `Desde el ${fecha(e.from)}, o más tarde`, de10(k)]; };
    // Una sola forma de decir cuánto creerle, igual en todos: diez puntitos y "Qué tan seguro: 8 de 10". Menos de 8 no se escribe
    const deDiez = (n) => (n >= 8 && n <= 10 ? `<span class="seg"><span class="pts" aria-hidden="true">${"<i></i>".repeat(n)}${"<u></u>".repeat(10 - n)}</span>Qué tan seguro: <b>${n} de 10</b></span>` : "");
    const hito = (t, v, n, seguro, marca = "") => `<div${marca}><h3>${t}</h3><strong>${v}</strong>${n ? `<span class="mu">${n}</span>` : ""}${deDiez(seguro)}</div>`;
    const pk = caida?.peak, pb = f.fall?.evidence, confiable = pb?.number_ok !== false, medible = !!caida?.certainty?.measured; // number_ok falso: la altura de la curva no es confiable
    // Lo poco seguro no se muestra: una fecha entra solo si se cumplió 8 de cada 10 veces o más (REGLAS.md, sección 2)
    const segura = (k) => /^acertó ([89]|10) /.test(k?.estimate?.sure || ""), ac = caida?.agree, fr = f.fall?.phrase, sobreMarca = fr?.kind === "sigue_sobre_la_marca" && fr.of_10 >= 8;
    const ev = evac && `${evac.level_m.toLocaleString("es-AR")} m`, t8 = pk?.top8_m; // la altura que no pasó 8 de cada 10 veces. Sin ese dato no hay tope ni puntitos
    const nv = ultimaNueva(f)?.level_m, H0 = hoy(), dh = nv != null || pasoElDia() ? dia(u.date) : ""; // una fecha que ya pasó, o algo que la altura nueva ya desmintió, no se muestra
    $("hitos").innerHTML = !caida ? "" : (!superada(f) && (pk.falling || pk.to >= H0) && medible && confiable ? hito("Punto más alto", pk.falling ? "ya está bajando" : pk.from === pk.to ? "en los próximos días" : `${fecha(pk.from)} <span class="nw">${FLE}${fecha(pk.to)}</span>`, pk.falling ? "" : `Unos ${num(pk.level_m)} m${t8 != null ? `. No pasaría de ${num(t8)} m` : ""}`, t8 != null && !pk.falling ? 8 : 0) : "")
      + (ac && ac.of_10 >= 8 && ac.date >= H0 ? (dh ? hito(`Para el ${dia(ac.date)}`, `más bajo que el ${dh}`, `Medía ${num(u.level_m)} m`, ac.of_10) : hito("En 10 días", "más bajo que hoy", `El ${fecha(ac.date)}`, ac.of_10)) : "")
      + (sobreMarca && fr.until >= H0 && !(nv < evac?.level_m) ? hito(`Sobre los ${ev}`, `por lo menos hasta el ${fecha(fr.until)}`, "Es la marca de evacuación", fr.of_10) : "")
      + (!(nv <= pk.level_m - 1) && segura(caida.minus_1m) ? hito("Baja 1 metro", ...cuando(caida.minus_1m)) : "")
      + (!(nv < evac?.level_m) && segura(caida.below_evac) ? hito(`Baja de los ${ev}`, ...cuando(caida.below_evac), ' class="marca-ev"') : "");
    $("baja").innerHTML = pb?.short?.length ? `<h3>${esc(pb.title)}</h3><ul>${pb.short.map((x) => renglon(x.dir, `<strong>${esc(x.head)}:</strong> ${esc(x.text)}`)).join("")}</ul>${pb.reasons ? "" : PRUEBAS}` : ""; // con la sección, el botón va adentro, al final
    razones(f);
    // Un solo aviso, el más claro
    $("ojo").textContent = !confiable ? `Ojo: ${pb.number_text[0].toLowerCase()}${pb.number_text.slice(1)}` : f.fall?.over?.text || (caida && !medible ? `Ojo: no podemos decir hasta dónde llegaría. ${caida.certainty?.reason === "alto" ? "En los años que probamos, el río nunca estuvo tan alto." : "Acá todavía no medimos cuánto acierta la cuenta."}` : "");
    const [res, ...det] = f.why.curve;
    const leyendo = !!$("porque").querySelector("details[open]"); // si llegan datos nuevos, no se le cierra al vecino lo que está leyendo
    $("porque").innerHTML = res ? `<div class="pq"><strong>Por qué decimos esto</strong> ${badge(res.kind)}<p>${esc(res.text)}</p>${det.length ? `<details${leyendo ? " open" : ""}><summary>Ver la explicación completa</summary>${det.map((x) => `<p><strong>${esc(x.title)}.</strong> ${esc(x.text)} ${badge(x.kind)}</p>`).join("")}</details>` : ""}</div>` : "";
    // En orden de fecha. Los días que calcula el INA llevan también el nuestro, para poder compararlos.
    const tabla = !corta ? todos : [...todos, ...inaTodo.map((p) => ({ ...p, q: "Pronóstico del INA" }))], delIna = new Set(inaTodo.map((p) => p.date)), filas = tabla.filter((p, i) => i >= obs.length - 7 && (i < obs.length + 7 || i >= obs.length + own.length || (i - obs.length) % 7 === 6 || delIna.has(p.date))).sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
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
      return `${corte}<tr><td><strong>${esc(x.name)}</strong></td><td>${mm(x.last30)}</td><td>${mm(x.next7)}</td><td>${x.flow_m3s == null ? (x.deduced ? `unos ${num(x.deduced.m3s, 0)} m³/s<br><span class="mu">deducido de su altura, no medido</span>` : '<span class="mu">sin medición</span>') : `${num(x.flow_m3s, 0)} m³/s<br><span class="mu">${x.id === "ivai_piquiri" ? "en" : x.id === "pantanal" ? "en el puesto" : "en la represa"} ${esc(x.flow_place)}, el ${dia(x.flow_at)}</span>`}</td><td><b class="${k}">${f}</b></td></tr>`;
    }).join("") + "</tbody>";
    $("pqafl").innerHTML = caja(c.why.tributaries);
    $("notaafl").textContent = "La lluvia sale de modelos corregidos con mediciones, no de pluviómetros. " + (pr ? "" : "Los afluentes del Paraguay no publican su caudal al día: ahí solo miramos la lluvia. ") + "“Cómo viene” compara el último caudal con el de una semana antes; si no está medido, compara la lluvia de estos días con la de antes."
      + (t.some((x) => x.id === "iguazu" && x.flow_m3s != null) ? " El Iguazú se mide en dos puntos: acá, en la represa Salto Caxias (Brasil); en “Lo que viene de río arriba”, en Andresito (Misiones), más cerca del Paraná. Por eso los números no son iguales." : "");
    const n = b.nino, d = py ? [n.days_1m.clorinda_con, n.days_1m.clorinda_sin] : [n.days_1m.corrientes_con, n.days_1m.corrientes_sin], mx = Math.max(d[0].median, d[1].median);
    $("nino").innerHTML = `<p>${esc(b.why_nino)}</p><h3>Días que tardó el río en bajar el primer metro</h3><div class="barras">${[["Con El Niño", d[0]], ["Sin El Niño", d[1]]].map(([q, x], i) => `<span>${q}</span><i class="${i ? "" : "n"}" style="width:${(100 * x.median) / mx}%"></i><strong>${x.median} días</strong>`).join("")}</div>
      <p class="nota">Valor del medio de ${d[0].n} crecidas con El Niño y ${d[1].n} sin El Niño desde 1970, medidas en ${py ? "Clorinda" : "Corrientes"}. ${badge("estimacion")}</p>${b.why_days[py ? "clorinda" : "corrientes"] ? `<p>${esc(b.why_days[py ? "clorinda" : "corrientes"])}</p>` : ""}`;
    const k = py ? "clorinda" : "corrientes", cp = b.compare[k], kp = py ? "paraguay_arriba" : "paraguay_medio", g = py ? "Clorinda" : "Corrientes";
    const fila = (q, o, x, cls = "") => `<tr class="${cls}"><td><strong>${q}</strong></td><td>${o == null ? "" : num(o, 1)}</td><td>${num(x.rain[kp], 0)} mm</td><td>${num(x.rain.parana_medio, 0)} mm</td><td>${num(x.level_m)} m</td><td>${x.d30_cm == null ? "?" : `${signo(x.d30_cm, 0)} cm`}</td><td>${x.days_over == null ? "?" : `${x.days_over} días`}</td></tr>`;
    $("comp").innerHTML = `<thead><tr><th>Año</th><th>Fuerza de El Niño</th><th>Lluvia, cuenca del Paraguay</th><th>Lluvia, cuenca del Paraná</th><th>Río en ${g} a esta fecha</th><th>30 días después</th><th>Días sobre evacuación en 6 meses</th></tr></thead><tbody>`
      + fila(`${cp.now.year} (al ${dia(E.cities.find((x) => x.id === k).observed.slice(-1)[0].date)})`, cp.now.oni, cp.now, "ahora") + cp.strong.map((x) => fila(x.year, x.oni, x)).join("") + `<tr><td><strong>Años sin El Niño</strong><br><span class="mu">promedio de ${cp.without.years}</span></td><td></td><td>${num(cp.without.rain[kp], 0)} mm</td><td>${num(cp.without.rain.parana_medio, 0)} mm</td><td>${num(cp.without.level_m)} m</td><td></td><td>${cp.without.days_over} días</td></tr></tbody>`;
    $("pqcomp").innerHTML = caja(b.why_compare[k]);
    $("gnoti").hidden = !b.news.length;
    $("noti").innerHTML = b.news.map((x) => `<li><a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.title)}</a><br><span class="mu">${esc(x.site)}, ${dia(x.date)}</span></li>`).join("");
  }

  function represas() {
    const K = ["q_in", "q_turb", "q_spill", "q_out", "dv"], T = ["Entra", "Turbinado", "Vertido", "Sale", "Queda en el lago"];
    $("trep").innerHTML = `<thead><tr><th>m³/s</th>${T.map((t) => `<th>${t}</th>`).join("")}<th>Lectura</th></tr></thead><tbody>` + E.nodes.filter((n) => n.type === "dam").map((n) => {
      const f = Object.fromEntries(n.technical.map((x) => [x.key, x]));
      return `<tr><td><strong>${esc(n.name)}</strong></td>${K.map((k) => `<td>${f[k]?.value == null ? '<span class="mu">sin dato</span>' : `${k === "dv" ? signo(f[k].value, 0) : num(f[k].value, 0)}<br>${badge(f[k].kind)}`}</td>`).join("")}<td>${momento(f.q_out?.at)}</td></tr>`;
    }).join("") + "</tbody>";
    $("pqrep").innerHTML = caja(E.basin.why_dams);
  }
  /** De dónde sale cada parte: qué fuentes entran en cada una. Una prueba revisa que no falte ninguna. */
  const FUENTES = { altura: ["ina_a5", "dmh", "municipio", "prefectura"], mapa: ["ina_a5", "dmh", "ons", "eby"], curva: ["ina_a5", "dmh", "ina_prono", "ina_reporte", "open_meteo", "nasa_power", "noaa", "gdelt", "estimacion", "muestra"],
    rio: ["ina_a5", "dmh", "ons", "eby", "ana", "open_meteo", "nasa_power", "estimacion", "muestra"], lluvia: ["open_meteo", "muestra"] };
  function fuentesDe(k) {
    const fallas = E.fetch_log.filter((r) => !r.ok && (r.used || k === "curva")); // las que no entran en ninguna cuenta (noticias) se dicen una sola vez
    return FUENTES[k].filter((x) => E.sources[x]).map((x) => { const s = E.sources[x]; return `<div class="dato"><div><span>${s.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.name)}</a>` : esc(s.name)}</span>${badge(s.kind, x)}</div></div>`; }).join("")
      + (fallas.length ? `<p class="nota"><strong>Fallaron en la última actualización:</strong> ${fallas.map((r) => `${esc(r.what || r.name)} (${esc(r.org || "")})${r.last ? `, se usa el último dato, del ${dia(r.last)}` : ""}`).join("; ")}.</p>` : "");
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
  let altoDe = "";
  const cuantaLluvia = (v) => (v >= LLUVIA_MUCHA ? "fuerte" : v >= LLUVIA_ALGO ? "media" : "poca");

  function vista() {
    const c = C(), n = nodo(c.id), p = n.provenance[0], obs = medidas(c), r = ritmo(obs), [f] = rumbo(r?.cm), modo = senal(), em = c.emergency, dr = n.drainage?.status;
    $("senal").innerHTML = modo ? `<p>${esc(modo)}</p>${copia === "fallo" ? REINTENTAR : ""}` : ""; $("senal").hidden = !modo;
    $("cciu").innerHTML = E.cities.map((x) => `<option value="${x.id}"${x.id === c.id ? " selected" : ""}>${esc(x.name)}</option>`).join("");
    const rec = avisoRecord(c, n).replace(/<strong>Ya superó/, "<strong>Récord: ya superó").replace(/ Es una estimación.*?Defensa Civil\./, " Es una estimación.").replace(/ class="avisorec" style="display:block"/, "");
    $("alto").className = `alto ${grave(n) ? "rojo" : n.status === "alerta" ? "ambar" : ""}`;
    const abierto = altoDe === c.id && !!$("alto").querySelector("details")?.open; altoDe = c.id; // si llegan datos nuevos no se cierra lo que se está leyendo
    $("alto").innerHTML = `<details${abierto ? " open" : ""}><summary><span>${p ? `<span class="nw de">${p.mode === "noticia" ? "Altura" : "Altura medida"} el ${dia(p.observed_at)}</span>` : "Altura del río"}${viejo(n) ? ' <span class="b viejo">Dato viejo</span>' : ""}<strong class="gran">${n.main.level_m == null ? "sin dato" : `${num(n.main.level_m)}<small> m</small>`}</strong></span>
        <span class="fle">${r ? `<b aria-hidden="true">${f}</b><strong>${porDia(r).replace("por día", '<span class="nw">por día</span>')}</strong>` : "<small>No hay lecturas para decir cuánto cambia por día</small>"}</span><svg class="abrir" viewBox="0 0 24 24" role="img" aria-label="Ver más"><path d="M5 9l7 7 7-7"/></svg></summary>
      ${sobre(c, n.main.level_m) ? `<p>${sobre(c, n.main.level_m)}</p>` : n.status === "sin_umbral" ? "<p>Esta ciudad no tiene una marca de evacuación cargada</p>" : ""}${rec ? `<p>${rec}</p>` : ""}${/reflujo/.test(dr) ? `<p>${esc(DREN[dr])}</p>` : ""}
      <p>${tendencia(obs) ? `${tendencia(obs).replace(/^\S+ /, "")}. ` : ""}${p ? medido(p) : "Sin lecturas."}${r ? ` Los cm por día son el promedio de ${r.n} días.` : ""}</p>
      <p><strong>Si ${esc(em.who)} te avisa o ves que el agua se acerca, salí.</strong> Esta página no ordena evacuar. En ${esc(em.country)}: <a href="tel:${esc(em.phone)}">${esc(em.phone)}</a>.</p>
      <p><small>${esc(origen(n))}.${c.id === "formosa" ? " Otra lectura de Prefectura del mismo día puede dar unos 7 cm menos, y no sabemos cuál es la buena." : ""}</small></p></details>`;
    const fr = c.fall?.phrase;
    $("frase").innerHTML = fr && fr.of_10 >= 8 && fr.kind !== "sigue_sobre_la_marca" && (!fr.until || fr.until >= hoy()) ? `<strong>${esc(fr.text)}</strong> <span class="mu nw">Qué tan seguro: ${fr.of_10} de 10.</span>${c.fall.stable ? " La altura la maneja la represa: por eso no se marca una fecha de bajada." : ""}` : c.fall?.stable ? "La altura la maneja la represa: por eso no se marca una fecha de bajada." : c.own.missing.length ? `No hay estimación propia: falta ${esc(c.own.missing.join(", "))}.` : "";
    matriz(c);
    $("pagina").textContent = `Página actualizada el ${aLas(E.generated_at)}. No reemplaza los partes ni las alertas oficiales de Prefectura Naval, INA, EBY o Defensa Civil.`;
    // Lluvia prevista
    // Río arriba, solo las zonas cuya agua llega a esta ciudad: las mismas de "Cuánto tarda" (lag_by_city, REGLAS.md)
    const LL = E.rain_matrix.filter((x) => x.next3_mm != null && (x.local || x.lag_by_city[c.id])), tope = Math.max(LLUVIA_MUCHA, ...LL.map((x) => x.next3_mm)), NOM3 = { alto_parana: "Alto Paraná", iguazu: "Río Iguazú", paraguay: "Río Paraguay", paraguay_norte: "Río Paraguay", local: "Corrientes" };
    const l1 = E.basin.rain_check?.from || masDias(calculado(), 1), l3 = masDias(l1, 2), yaPaso = l3 < hoy(); // los tres días que siguen al de la cuenta
    $("tllu").textContent = `Lluvia prevista, ${pasoElDia() ? "" : "próximos 3 días: "}del ${dia(l1)} al ${dia(l3)}`;
    const suya = (x) => x.local && !!x.lag_by_city[c.id], fila = (x) => `<li class="${cuantaLluvia(x.next3_mm)}${suya(x) ? " yo" : ""}"><span>${esc(NOM3[x.id] || x.name.replace("Local ", ""))}</span><i><u style="width:${Math.max(2, (x.next3_mm / tope) * 100)}%"></u></i><b>${num(x.next3_mm, 0)} mm</b><em>${cuantaLluvia(x.next3_mm)}</em></li>`;
    const lista = (t, xs, cual, pie = "") => (xs.length ? `<div><h4>${t}</h4>${pie}<ul class="llu ${cual}">${xs.sort((a, b) => Number(suya(b)) - Number(suya(a)) || b.next3_mm - a.next3_mm).map(fila).join("")}</ul></div>` : "");
    $("lluvia1").innerHTML = (pasoElDia() ? `<p class="senal">Previsión hecha el ${dia(calculado())}. ${yaPaso ? "Esos días ya pasaron" : "Todavía no tenemos una más nueva"}.</p>` : "") + (LL.length ? `<div class="dos">` + lista("Río arriba: esta lluvia sí hace subir el río", LL.filter((x) => !x.local), "arriba", `<p class="nota">Tarda días en llegar.</p>`) + lista("En las ciudades: casi no sube el río, puede inundar calles", LL.filter((x) => x.local), "ciudad") + "</div>" : "<p>Sin dato de lluvia.</p>") + LL.filter((x) => suya(x) && x.next3_text).map((x) => `<p class="lseg"><strong>${esc(c.name)}:</strong> ${esc(x.next3_text)}</p>`).join("") + (E.basin.rain_used?.text ? `<p class="nota">${esc(E.basin.rain_used.text)}</p>` : "") + `<p class="nota"><b>Poca:</b> menos de ${LLUVIA_ALGO} mm. <b>Media:</b> de ${LLUVIA_ALGO} a ${LLUVIA_MUCHA - 1}. <b>Fuerte:</b> ${LLUVIA_MUCHA} o más. Es lluvia prevista, no lluvia medida.</p>`;
  }

  // La contraprueba (scripts/contraprueba.py): de dónde viene el agua que pasa por Corrientes. Lo deducido se dice siempre.
  const DEDUCIDO = "deducido, no medido", masMenos = (x) => `${num(x.m3s, 0)}</strong> <small>(${num(x.margin_m3s, 0)} más o menos)</small>`;
  function repartoCorto() {
    const b = E.basin.balance; if (!b) return "";
    return `<p>Por Corrientes pasan unos <strong>${num(b.total.m3s, 0)} m³/s</strong> <small>(${num(b.total.margin_m3s, 0)} más o menos)</small></p>
      <div class="partes" aria-hidden="true"><i style="width:${b.parana.pct}%"></i><i style="width:${b.paraguay.pct}%"></i></div>
      <ul><li><i></i><span>Del Paraná de río arriba: <strong>${masMenos(b.parana)}</span></li><li><i></i><span>Del Paraguay: <strong>${masMenos(b.paraguay)}${b.parts.find((p) => p.id === "paraguay")?.deduced ? ` <small>${DEDUCIDO}</small>` : ""}</span></li></ul>
      ${b.doubtful.map((d) => `<p class="duda">${esc(d.text)}</p>`).join("")}`;
  }
  function repartoLargo() {
    const b = E.basin.balance; if (!b) return "";
    return `<h3>De dónde viene el agua que pasa por Corrientes</h3><p>${esc(b.text)}</p>${b.change_text ? `<p>${esc(b.change_text)}</p>` : ""}
      <ul class="origen">${b.parts.map((p) => `<li>${esc(p.name)}: <strong>${p.m3s <= 0 ? "casi nada</strong>" : masMenos(p)}${p.deduced ? `, ${DEDUCIDO}` : ""}. Tarda de ${p.days[0]} a ${p.days[1]} días.</li>`).join("")}</ul><p class="nota">${esc(b.detail)}</p>`;
  }

  /** Todos los ríos y las represas que llegan a la ciudad, de más a menos agua (REGLAS.md, sección 3). Los que no tienen caudal medido, al final y por su lluvia. */
  function matriz(c) {
    const af = E.basin.tributaries.filter((x) => x.reaches.includes(c.id)), viaje = Object.fromEntries(c.upstream.map((u) => [u.node, u.lag_h])), ig = nodo("iguazu"), ids = c.upstream.map((u) => u.node);
    if (ig.main.flow_m3s != null && af.some((x) => x.id === "iguazu") && !ids.includes("iguazu")) ids.push("iguazu"); // el Iguazú va una sola vez
    const VA = { sube: ["más", "▲", "más"], baja: ["menos", "▼", "menos"], estable: ["igual", "＝", "igual"] }, DE = { más: "sube", menos: "baja", igual: "estable" };
    const vieja = (at) => (at && horas(at) > E.headline.ttl_h ? ` <small class="vj">${horas(at) > 96 ? `viejo (${dia(at)})` : `del ${dia(at)}`}</small>` : ""); // recién a los 3 días cumplidos es "viejo"
    const bal = E.basin.balance, dudoso = Object.fromEntries((bal?.doubtful || []).map((d) => [d.id, d.reason === "falta" ? `falta ${dia(d.date)}` : "dudoso"]));
    const nodos = ids.map((id) => { const x = nodo(id), py = id === "clorinda", q = py ? null : x.main.flow_m3s, igu = id === "iguazu", dam = x.type === "dam";
      // El caudal del Paraguay es el mismo del reparto: el que se publica para Clorinda da de más con el río alto (REGLAS.md, "La contraprueba")
      if (py && bal && ["corrientes", "paso_patria"].includes(c.id)) {
        const m = bal.paraguay.m3s, d = bal.change?.parts.find((p) => p.id === "paraguay")?.m3s;
        return { id: "formosa", mide: "paraguay", q: m, nombre: "Paraguay", lugar: "calculado con Formosa", llega: viaje.clorinda, va: d == null ? null : Math.abs(d) <= CAMBIO_CAUDAL * (m - d) ? "estable" : d > 0 ? "sube" : "baja", plazo: "en 7 días", cuanta: num(m, 0), at: bal.date };
      }
      return { id, q, llega: viaje[id], nombre: igu ? "Iguazú, en Andresito" : dam ? x.name : `Paraguay, en ${x.name.split(" (")[0]}`, va: igu && q != null ? x.main.flow_trend : x.trend, plazo: "en 1 día", semana: igu ? c.fall?.evidence?.rivers?.find((r) => r.id === "iguazu")?.trend : "",
        cuanta: q != null ? num(q, 0) : x.main.level_m == null ? "sin dato" : `<small>altura: ${num(x.main.level_m)} m</small>`, at: x.provenance.find((p) => p.data[0] === (q != null ? "q" : "h"))?.observed_at }; });
    const rios = af.filter((x) => x.id !== "iguazu" || !ids.includes("iguazu")).map((x) => ({ q: x.flow_m3s, nombre: x.flow_m3s == null ? x.name : `${x.name}, en ${x.flow_place}`, va: DE[x.contribution], plazo: x.flow_m3s == null ? "" : "en 7 días",
      cuanta: x.flow_m3s != null ? num(x.flow_m3s, 0) : x.last30 ? `${num(x.last30.ratio, 1)} veces` : "sin dato", at: x.flow_at, llovio: x.last30?.ratio ?? -1 }));
    const fila = (x) => { const [k, s, t] = VA[x.va] || ["nada", "", "sin dato"], [a, b] = x.nombre.split(", en ");
      const nom = `<strong>${esc(a)}</strong>${b || x.lugar ? ` <small>${x.lugar || `en ${esc(b)}`}</small>` : ""}${x.llega ? ` <small>llega ${ventana(x.llega)}</small>` : ""}`;
      return `<tr class="${k}"><td>${x.id ? `<button type="button" data-mini="${x.id}">${nom}</button>` : nom}</td><td>${x.cuanta}${vieja(x.at)}${dudoso[x.mide || x.id] ? ` <small class="vj">${dudoso[x.mide || x.id]}</small>` : ""}</td><td><b>${s} ${t}</b>${x.va && x.plazo ? ` <small>${x.plazo}</small>` : ""}${x.semana && x.semana !== t ? ` <small class="sem">${x.semana} que hace 7 días</small>` : ""}</td></tr>`; }; // el Iguazú puede ir para un lado en un día y para el otro en la semana: se dicen los dos
    const todos = [...nodos, ...rios], sin = todos.filter((x) => x.q == null && !x.id).sort((a, b) => b.llovio - a.llovio);
    $("matriz").innerHTML = `<thead><tr><th>Río o represa</th><th>Agua (m³/s)</th><th>Cómo viene</th></tr></thead><tbody>${todos.filter((x) => !sin.includes(x)).sort((a, b) => (b.q ?? -1) - (a.q ?? -1)).map(fila).join("")}${sin.length ? `<tr class="corte"><th colspan="3">Sin caudal medido: según la lluvia de 30 días, comparada con lo normal</th></tr>${cel.matches ? sin.map(fila).join("") : `<tr class="varios"><td colspan="3"><ul>${sin.map((x) => { const [k, s, t] = VA[x.va] || ["nada", "", "sin dato"]; return `<li class="${k}"><strong>${esc(x.nombre)}</strong><span>${x.cuanta}</span><b>${s} ${t}</b></li>`; }).join("")}</ul></td></tr>`}` : ""}</tbody>`;
    $("notamatriz").innerHTML = `<b class="mas-c">Rojo ▲</b> manda más agua · <b class="menos-c">Verde ▼</b> se está normalizando · <b>Gris</b> igual o sin dato.${nodos.some((x) => x.q == null) ? " Cada ciudad mide desde su propio cero" : ""}${nodos.some((x) => x.id === "iguazu" && x.q != null) ? "<br>Iguazú: acá es cuánta agua trae en Andresito, contra el día anterior. En el mapa es la altura en Puerto Iguazú, contra el día anterior. Pueden ir para lados distintos." : ""}`;
    const re = c.id === "corrientes" ? repartoCorto() : ""; $("reparto").innerHTML = re; $("reparto").hidden = !re;
  }

  // Ventanas. Suman un paso al historial, como el panel: el botón Atrás las cierra. El texto es el mismo cuadro de la computadora, prestado: nada está dos veces.
  // La "i" de cada parte abre de dónde sale el dato (FUENTES) y, abajo, la explicación.
  const IMPORTANTE = { mapa: "Las alturas se miden una vez por día: ahora el río puede estar distinto. En las ciudades, cuánto sube o baja es el promedio de 3 días; en las represas y Puerto Iguazú, el cambio del último día.", curva: "La línea de los días que vienen es un cálculo nuestro, no una medición: cuanto más lejos, menos acierta.",
    rio: "El agua que hoy sueltan las represas tarda varios días en llegar: todavía no se ve en tu ciudad.", pruebas: "Lo que ya se midió, lo que falta saber y cuánto le erramos.", lluvia: "La lluvia prevista acierta bien la primera semana; después, poco." };
  const HOJAS = { pruebas: ["Las pruebas"], mapa: ["Sobre el mapa"], curva: ["Sobre la curva y las fechas", "frase", "lectura", "porque", "gnumeros", "gnino", "gnoti"], rio: ["Sobre lo que viene de río arriba", "viene", "gafl", "grep"], lluvia: ["Sobre la lluvia, y cuánto subiría el río", "glluvia"] };
  /** "Ver las pruebas": primero lo que dijimos y lo que pasó, con los errores. Lo publicado y lo rehecho después van en tablas separadas y nunca se promedian juntos. */
  function pruebas(c) {
    const x = c.fall?.evidence, k = c.track, p = (t) => (t ? `<p>${esc(t)}</p>` : ""), linea = (id) => x.lines.find((l) => l.id === id)?.text;
    if (!x) return "";
    const tabla = (cols, filas) => `<table class="pru"><thead><tr>${cols.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${filas.join("")}</tbody></table>`;
    const error = (cm) => (cm ? `${Math.abs(cm)} cm de ${cm > 0 ? "más" : "menos"}` : "ninguno");
    const fila = (f, rehecho) => `<tr${rehecho ? ' class="rh"' : ""}><td>${dia(f.for)}${rehecho ? "" : ` <small>dicho ${f.days} ${f.days === 1 ? "día" : "días"} antes</small>`}</td><td>${num(f.said_m)} m</td><td>${num(f.measured_m)} m</td><td>${error(f.error_cm)}</td></tr>`;
    const DIJO = ["Día", "Dijimos", "Pasó", "Error"], HARIA = ["Día", "Habría dicho", "Pasó", "Error"]; // lo rehecho nunca se publicó: no es "dijimos"
    const hay = k && (k.published.length || k.claims.length);
    const dichos = !k ? "" : `${hay ? `<h3>Lo que dijimos y lo que pasó</h3>${p(k.text)}` : ""}${k.published.length ? tabla(DIJO, k.published.map((f) => fila(f))) : ""}`
      + (k.claims.length ? `<ul class="dichos">${k.claims.map((f) => `<li>El ${dia(f.said)} dijimos que el ${dia(f.for)} estaría más bajo que ${num(f.than_m)} m. Midió ${num(f.measured_m)}: <b>${f.ok ? "se cumplió" : "no se cumplió"}</b>.</li>`).join("")}</ul>` : "")
      + (k.redone.length ? `<h3>Rehecho después</h3>${p(k.redone_text?.replace(/^Rehecho después: e/, "E"))}${tabla(HARIA, k.redone.map((f) => fila(f, true)))}` : "")
      + (hay ? "" : p(`Desde el ${dia(k.since)} guardamos cada pronóstico. Cuando pasen los días, acá vas a ver si acertamos.`));
    if (x.kind === "paraguay") return `<h3>Lo que se sabe hoy</h3><ul class="pqs">${x.lines.map((l) => renglon(l.tone, esc(l.text))).join("")}</ul>${p(x.number_text)}${dichos}`;
    const v = (q, u) => (u === "m" ? `${num(q.value)} m` : num(q.value, 0)), FL = { más: ["tr", "▲"], menos: ["tv", "▼"], igual: ["", "＝"] };
    const rio = (q) => `<tr><td><strong>${esc(q.name)}</strong> <small>${esc(q.place)}</small></td><td>${v(q.from, q.unit)} <small>${dia(q.from.date)}</small></td><td>${v(q.to, q.unit)} <b class="${FL[q.trend]?.[0] || ""}">${FL[q.trend]?.[1] || ""}</b> <small>${dia(q.to.date)}</small></td><td>${q.arrives ? `${dia(q.arrives[0])} al <span class="nw">${dia(q.arrives[1])}</span>` : ""}</td></tr>${q.note ? `<tr class="nt"><td colspan="4">${esc(q.note)}</td></tr>` : ""}`;
    const con = x.rivers.filter((q) => q.measured && q.from && q.to), sin = x.rivers.filter((q) => !q.measured), i = x.ina, nos = i?.points.some((q) => q.own_m != null);
    let h = `<h3>El agua que ya se midió</h3><ul class="pqs">${[["baja", linea("medido")], ["sube", linea("en_contra")]].filter(([, t]) => t).map(([d, t]) => renglon(d, esc(t))).join("")}</ul>`
      + (con.length ? tabla(["Río (m³/s)", "Hace 7 días", "Ahora", "Llega acá"], con.map(rio)) : "") + p(x.measured?.text);
    if (x.rain || x.if_rain) h += `<h3>La lluvia que falta caer</h3>${p(x.rain?.text)}${p(x.rain?.nearby_text)}${x.reasons ? "" : p(x.if_rain?.text)}${p(x.rain?.double_text)}${p(x.rain?.later_text)}`;
    if (i) h += `<h3>${nos ? "El INA y nosotros" : "El INA"}</h3>${p(i.text)}${tabla(["Día", "INA", ...(nos ? ["Nosotros", "Diferencia"] : [])], i.points.map((q) => `<tr><td>${dia(q.date)}</td><td>${num(q.ina_m)} m <small>entre ${num(q.low_m)} y ${num(q.high_m)}</small></td>${nos ? `<td>${q.own_m == null ? "sin dato" : `${num(q.own_m)} m`}</td><td>${q.diff_cm == null ? "" : `${Math.abs(q.diff_cm)} cm`}</td>` : ""}</tr>`))}`;
    if (k?.ina_text) h += p(k.ina_text);
    h += dichos;
    // con la sección "Cómo llegamos a esta conclusión", esto y "si no llueve más" ya están ahí. De los ríos sin medir, la primera frase ya la dice "unknown"
    if (x.unknown && !x.reasons) h += `<h3>Lo que no sabemos</h3>${p(x.unknown)}${sin.map((q) => p(`${q.name}: ${(q.note || "").replace(/^No encontramos.*?agua trae\. /, "")}`)).join("")}`;
    return h;
  }
  let devolver = [], despues = null;
  const abierta = () => $("hoja").open || $("mini").open;
  function mostrar(d) { $("tip").hidden = true; history.pushState({ panel: 1 }, ""); document.documentElement.classList.add("con-panel"); d.showModal(); d.scrollTop = 0; }
  function hoja(k) {
    const c = C(), cu = $("hcuerpo"), [t, ...ids] = HOJAS[k];
    $("htit").textContent = t; $("hoja").classList.toggle("ancha", k !== "mapa");
    cu.innerHTML = `<p class="imp"><strong>${IMPORTANTE[k]}</strong></p>${k !== "mapa" && deCuando(c) ? `<p class="senal">${esc(deCuando(c))}</p>` : ""}${k === "mapa" ? `<ul class="ley">${$("leymapa").innerHTML}</ul>` : ""}${k === "rio" && c.id === "corrientes" ? repartoLargo() : ""}${k === "pruebas" ? pruebas(c) : `<details${k === "mapa" ? " open" : ""}><summary>De dónde salen los datos</summary>${fuentesDe(k)}</details>`}`;
    if (k === "curva" && c.outlook) cu.insertAdjacentHTML("beforeend", `<h3>Qué dice el INA</h3>${horas(c.outlook.at) > REPORTE_H && !/^No tenemos un reporte nuevo/.test(c.outlook.text) ? "<p>No tenemos un reporte nuevo del INA. El último que leímos ya es viejo.</p>" : `<p>${esc(c.outlook.text)}</p>`}<p class="nota">Reporte del ${dia(c.outlook.at.slice(0, 10))}. <a href="${esc(E.sources[c.outlook.source].url)}" target="_blank" rel="noopener">Leer el reporte</a>${c.ina ? `. Las alturas que calcula el INA, publicadas el ${dia(c.ina.issued_at)}, están en los números de la curva` : ""}</p>`);
    for (const id of ids) {
      if (id === "gnumeros") cu.insertAdjacentHTML("beforeend", `<h3>La curva completa</h3><div class="curva"><svg id="curva2" role="img" aria-label="Altura del río: medida, estimada y pronóstico del INA"></svg><div id="cinfo2" class="tip" hidden></div></div><ul class="ley" id="ley2"></ul>`);
      const el = $(id), hueco = document.createComment(id); el.replaceWith(hueco); cu.append(el); devolver.push(() => hueco.replaceWith(el));
    }
    mostrar($("hoja"));
    if (k === "curva") $("ley2").innerHTML = curva($("curva2"), $("cinfo2"), true) || "";
  }
  /** Ventanita del mapa: lo justo, sin tapar la pantalla. */
  function mini(id) {
    const n = nodo(id), c = E.cities.find((x) => x.id === id), m = n.main, r = c && ritmo(medidas(c)), [a, k] = r ? rumbo(r.cm) : deTexto(n.trend), p = n.provenance[0], dam = n.type === "dam";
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
      else if (d?.ver) cerrarVentana(() => abrir(d.ver)); });
  }
  let volverA = "";
  $("razones").addEventListener("click", (e) => { const b = /** @type {any} */ (e.target).closest(".ab[aria-expanded]"); if (!b) return; const y = b.getBoundingClientRect().top; verComo(b.getAttribute("aria-expanded") !== "true"); scrollBy({ top: b.getBoundingClientRect().top - y, behavior: "instant" }); }); // el botón queda donde estaba el dedo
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
  const facil = (n) => { const c = E.cities.find((x) => x.id === n.id), t = c && deCuando(c); return (t ? `<p class="senal">${esc(t)}</p>` : "") + n.easy.map((x) => `<h3>${esc(x.title)}</h3><p>${esc(x.text)}${x.kind === "estimacion" ? ` ${badge(x.kind)}` : ""}</p>`).join("")
    + `<p class="nota">${n.provenance[0] ? `${badge(n.provenance[0].mode)} Lectura del ${momento(n.provenance[0].observed_at)}` : "Sin lecturas"}${viejo(n) ? ' <span class="b viejo">Dato viejo</span>' : ""}</p>`; };
  const dato = (f) => `<div class="dato"><div><span>${esc(f.label)}</span><strong>${f.value == null ? "sin dato" : `${/^d(\d|v)/.test(f.key) ? signo(f.value, f.decimals) : num(f.value, f.decimals)} ${esc(f.unit)}`}</strong></div>
    <p class="nota">${f.value == null ? esc(f.note || "La fuente no lo publica.") : `${badge(f.kind, f.source)} ${momento(f.at)} · confianza ${esc(f.confidence)}${f.note ? ` · ${esc(f.note)}` : ""}`}</p></div>`;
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
    <p class="nota">Serie ${esc(p.data)} · medido ${momento(p.observed_at)} · capturado ${hora(p.captured_at)}${sinHora(p.observed_at) ? "" : ` · demora ${num(p.publication_lag_h, 1)} h`} · confianza ${esc(p.confidence)}${p.stale ? ' · <span class="b viejo">Dato viejo</span>' : ""}</p>${p.notes ? `<p class="nota">${esc(p.notes)}</p>` : ""}</div>`).join("")
    + (n.drainage ? `<div class="dato"><div><span>Cota de reflujo de ${esc(n.drainage.place)}: ${esc(E.sources.municipio.name)}</span>${badge("noticia", "municipio")}</div><p class="nota">Confianza ${esc(E.sources.municipio.confidence)}</p></div>` : "")
    + (aprende(n) ? `<h3>De dónde sale el pronóstico</h3><ul>${aprende(n).sources.map(([q, k]) => `<li>${esc(q)}: ${E.sources[k] ? `<a href="${esc(E.sources[k].url)}">${esc(E.sources[k].name)}</a>` : "hoy no se pudo usar"}</li>`).join("")}</ul>` : "")
    + `<p class="nota">Para auditar: <a href="data/estado_parana.json">estado_parana.json</a> tiene todos los valores de esta pantalla.</p>`;

  // El panel suma un paso al historial: el botón Atrás del teléfono lo cierra en vez de salir de la página
  function abrir(id) {
    volver = `#mapa [data-id="${id}"]`; sel = id; tab = "facil"; $("tip").hidden = true;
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
  M.addEventListener("click", (e) => { const id = de(e); if (!id) return; volverA = `#mapa [data-id="${id}"]`; mini(id); });
  M.addEventListener("keydown", (e) => { const id = de(e); if (id && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); volverA = `#mapa [data-id="${id}"]`; mini(id); } });
  M.addEventListener("pointermove", (e) => {
    const n = e.pointerType !== "touch" && E?.nodes.find((x) => x.id === de(e)), t = $("tip");
    t.hidden = !n; if (!n) return;
    const m = n.main, v = m.level_m != null ? `${num(m.level_m)} m` : m.flow_m3s != null ? `${num(m.flow_m3s, 0)} m³/s` : "";
    const ci = E.cities.find((c) => c.id === n.id), rc = ci && ritmo(medidas(ci));
    const d = rc ? porDia(rc) : m.delta_24h_m != null ? `${cm(m.delta_24h_m)} en 24 h` : m.delta_24h_m3s != null ? `${signo(m.delta_24h_m3s, 0)} m³/s en 24 h` : "";
    t.innerHTML = `<strong>${esc(n.name)}</strong><br>${[v, d].filter(Boolean).join(" · ")} ${badge(m.source)}`;
    t.style.left = `${Math.min(e.clientX + 14, innerWidth - 260)}px`; t.style.top = `${Math.min(e.clientY + 14, innerHeight - 90)}px`;
  });
  M.addEventListener("pointerleave", () => { $("tip").hidden = true; });
  function elegir(id, foco) {
    if (!E?.cities.some((c) => c.id === id)) return;
    ciudad = id; try { localStorage.setItem("ciudad", id); } catch {}
    pintar(); if (foco) $(`c-${id}`)?.focus({ preventScroll: true });
  }
  $("ciudades").addEventListener("click", (e) => { const id = e.target.dataset.ciudad; if (id) { history.replaceState(null, "", `#${id}`); elegir(id, true); } });
  // En celular va todo en una columna: altura, mapa, curva, lo que viene y lluvia (README, sección 5). Se mueven de verdad, no con CSS,
  // para que el lector de pantalla y el teclado sigan el mismo orden que se ve.
  const [izq, der] = document.querySelectorAll("main>.col");
  const ordenar = () => {
    document.body.classList.toggle("movil", cel.matches);
    if (cel.matches) izq.append($("ahora"), $("ruta"), $("pronostico"), $("cviene"), $("clluvias"));
    else { izq.append($("ahora"), $("ruta"), $("clluvias")); der.append($("pronostico"), $("cviene")); }
  };
  cel.onchange = () => { ordenar(); if (E && !abierta()) pintar(); }; ordenar(); // al girar el teléfono no se recarga: sigue la misma ciudad y la ventana abierta
  // La casita: cierra lo que esté abierto y vuelve arriba de todo. La ciudad elegida no cambia.
  function inicio() {
    const arriba = () => { document.querySelectorAll("main details[open]").forEach((d) => { /** @type {any} */ (d).open = false; });
      $("cinfo").hidden = $("tip").hidden = true;
      /** @type {any} */ (document.querySelector("#barra .casa")).focus({ preventScroll: true }); scrollTo({ top: 0, behavior: "instant" }); };
    const luego = () => setTimeout(arriba, 60); // después de que el navegador vuelve a su lugar
    if (abierta()) cerrarVentana(luego);
    else if (sel) { despues = luego; if (history.state?.panel) history.back(); else { despues = null; ocultar(); arriba(); } }
    else arriba();
  }
  document.addEventListener("click", (e) => { if (/** @type {any} */ (e.target).closest("[data-inicio]")) inicio(); });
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
  // Quién la hizo: sin la dirección, el renglón entero no aparece. Este es el único lugar donde va.
  const LINKEDIN = "";
  if (/^https:\/\/([a-z]+\.)?linkedin\.com\//.test(LINKEDIN)) { $("autor").innerHTML = `Hecha por <a href="${esc(LINKEDIN)}" target="_blank" rel="noopener">Marcos Roig</a>`; $("autor").hidden = false; }
  const pintarPausa = () => { document.body.classList.toggle("quieto", quieto); $("pausa").textContent = quieto ? "▶ Mover" : "Pausar"; $("pausa").setAttribute("aria-pressed", String(quieto)); };
  $("pausa").addEventListener("click", () => { quieto = !quieto; pintarPausa(); try { localStorage.setItem("pausa", quieto ? "1" : "0"); } catch {} });
  pintarPausa();
  requestAnimationFrame(cuadro);

  function pintar() { cabecera(); mapa(); lluvias(); curva(); afluentes(); represas(); fichas(); if (!abierta()) vista(); if (sel) detalle(); }
  // ------------------------------------------------------------ la página abierta se renueva sola cuando cambia el diseño (README, sección 7)
  // scripts/version.py le pone a la página publicada la huella de web/ y la misma huella en version.json. Sin huella o sin ese archivo no pasa nada.
  const VERSION = /** @type {any} */ (document.querySelector('meta[name="version"]'))?.content || "", QUIETA_MS = 5 * 60 * 1000;
  let nueva = "", ultima = Date.now(), renovando = false, vuelta = null;
  for (const x of ["pointerdown", "pointermove", "touchstart", "touchmove", "wheel", "keydown", "scroll", "input"]) addEventListener(x, () => { ultima = Date.now(); }, { passive: true, capture: true });
  const libre = () => !abierta() && !sel && (document.hidden || Date.now() - ultima >= QUIETA_MS);
  async function mirarVersion() {
    if (!VERSION) return;
    try { const r = await fetch("version.json", { cache: "no-store" }), v = r.ok ? (await r.json()).version : ""; nueva = typeof v === "string" && /^[0-9a-f]{8,64}$/.test(v) && v !== VERSION ? v : ""; } catch {}
    renovar();
  }
  /** Recarga una sola vez por versión, y solo si el servidor ya entrega la página nueva: así nunca queda recargando. */
  async function renovar() {
    if (!nueva || renovando || !libre()) return;
    renovando = true;
    try {
      if (sessionStorage.getItem("renovada") === nueva) return;
      const r = await fetch(location.pathname, { cache: "reload" });
      if (!r.ok || !(await r.text()).includes(`<meta name="version" content="${nueva}">`)) { nueva = ""; return; } // todavía no llegó: se vuelve a mirar en 10 minutos
      if (!libre()) return;
      const s = [...document.querySelectorAll("main section")].find((x) => x.getBoundingClientRect().bottom > 90);
      sessionStorage.setItem("renovada", nueva);
      sessionStorage.setItem("vuelta", JSON.stringify({ ciudad, y: scrollY, parte: s?.id, dy: s?.getBoundingClientRect().top, alto: !!$("alto").querySelector("details")?.open }));
      location.reload();
    } catch {} finally { renovando = false; } // sin dónde anotarlo no se recarga
  }
  try { vuelta = JSON.parse(sessionStorage.getItem("vuelta") || "null"); sessionStorage.removeItem("vuelta"); } catch {}
  /** Después de renovarse: la misma ciudad y la misma parte a la vista. */
  function volverAlLugar() {
    const v = vuelta, d = $("alto").querySelector("details"), s = v.parte && $(v.parte); vuelta = null;
    if (d && v.alto) d.open = true;
    const ir = () => scrollTo({ top: v.y < 10 || !s ? v.y : scrollY + s.getBoundingClientRect().top - v.dy, behavior: "instant" });
    ir(); const antes = ultima; addEventListener("load", () => setTimeout(() => { if (ultima - antes < 1000) ir(); }, 60), { once: true });
  }
  document.addEventListener("visibilitychange", () => { mirarVersion(); });
  setInterval(renovar, 30 * 1000);
  let primera = true;
  function recibir(j) {
    let cambio = j.generated_at !== E?.generated_at; const rojos = () => E?.nodes.filter(grave).map((n) => n.id).join();
    const antes = rojos(); E = j; ponerVivo(); fechar(); cambio ||= antes !== rojos(); document.body.classList.remove("sin-datos"); document.body.classList.add("listo");
    if (primera) { primera = false; let g = location.hash.slice(1); try { if (!E.cities.some((c) => c.id === g)) g = localStorage.getItem("ciudad") || ""; } catch {} if (vuelta?.ciudad) g = vuelta.ciudad; if (E.cities.some((c) => c.id === g)) ciudad = g; }
    const foco = document.activeElement?.id;
    pintar(); if (cambio) prepararAgua();
    if (foco && document.activeElement?.id !== foco) $(foco)?.focus({ preventScroll: true });
    if (vuelta) volverAlLugar();
    pedirVivo();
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
  setInterval(() => { cargar(); mirarVersion(); }, 10 * 60 * 1000);
  setInterval(pedirVivo, 60 * 1000); document.addEventListener("visibilitychange", pedirVivo);
  cargar(); mirarVersion();
}
