// La altura pedida al INA desde la página, en un navegador de verdad. No corre en GitHub (ahí no hay navegador): se corre a mano.
//   python tests/armar_sitio.py /tmp/sitio && node tests/navegador_altura.js /tmp/sitio [carpeta de capturas]
// El INA es de mentira y el reloj está fijo: el resultado no depende del día ni de la red.
const { chromium } = require("playwright"), http = require("http"), fs = require("fs"), path = require("path");
const [sitio, fotos] = process.argv.slice(2), E = JSON.parse(fs.readFileSync(path.join(sitio, "data/estado_parana.json"), "utf8"));
const TIPO = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json" };
const srv = http.createServer((q, r) => { const f = path.join(sitio, q.url.split("?")[0].replace(/\/$/, "/index.html")); if (!fs.existsSync(f)) { r.writeHead(404); return r.end(); } r.writeHead(200, { "content-type": TIPO[path.extname(f)] || "text/plain" }); r.end(fs.readFileSync(f)); });
const DIA = 864e5, gen = Date.parse(E.generated_at), S = E.live.series;
const ult = (c) => c.observed[c.observed.length - 1], num = (v) => v.toLocaleString("es-AR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }), dm = (s) => `${+s.slice(8, 10)}/${+s.slice(5, 7)}`;
const sig = (s, n = 1) => new Date(Date.parse(s + "T03:00:00Z") + n * DIA).toISOString();
const fila = (c, t, valor) => ({ series_id: S[c.id].id, timestart: t, valor });
const ig = E.nodes.find((n) => n.id === "iguazu"), PTOS = [...E.cities, { id: "iguazu", observed: [{ date: ig.provenance[0].observed_at.slice(0, 10), level_m: ig.main.level_m }] }];
const con = (f) => PTOS.filter((c) => S[c.id]).flatMap((c) => f(c, ult(c)));
const sube = (n = 1, d = 0.13) => con((c, u) => [fila(c, sig(u.date, 0), u.level_m), ...Array.from({ length: n }, (_, i) => fila(c, sig(u.date, i + 1), +(u.level_m + d * (i + 1)).toFixed(2)))]);
const json = (x) => ({ status: 200, contentType: "text/plain", headers: { "access-control-allow-origin": "*" }, body: typeof x === "string" ? x : JSON.stringify(x) });
// nombre: [qué contesta el INA, horas desde la última actualización, ¿tiene que aparecer la altura nueva?]
const CASOS = {
  normal: [() => json(sube()), 4, true], caido: [() => "abort", 4, false], error500: [() => ({ status: 500, body: "x" }), 4, false], lento: [() => "colgado", 4, false],
  absurdo_0_32: [() => json(con((c, u) => fila(c, sig(u.date), 0.32))), 4, false], absurdo_99: [() => json(con((c, u) => fila(c, sig(u.date), 99))), 4, false], roto: [() => json("<html>no"), 4, false], vacio: [() => json([]), 4, false],
  nulos: [() => json(con((c, u) => [fila(c, sig(u.date), null), fila(c, "cualquiera", 9), null])), 4, false], futuro: [() => json(con((c, u) => fila(c, sig(u.date, 9), u.level_m + 0.1))), 4, false], viejo: [() => json(con((c, u) => fila(c, sig(u.date, -3), u.level_m - 0.4))), 4, false],
  record: [() => json(con((c, u) => fila(c, sig(u.date), c.id === "formosa" ? 10.75 : u.level_m + 0.05))), 4, true],
  atraso_1: [() => json(sube(2)), 28, true], atraso_3_caido: [() => "abort", 76, false], atraso_6: [() => json(sube(7, 0.05)), 148, true],
};
(async () => {
  await new Promise((r) => srv.listen(0, r));
  const url = `http://localhost:${srv.address().port}/`, b = await chromium.launch(); let mal = 0, bien = 0;
  const ok = (si, que) => { if (si) bien++; else { mal++; console.log("MAL ", que); } };
  const solo = (process.env.CASOS || "").split(",").filter(Boolean);
  for (const [caso, [resp, horas, nueva]] of Object.entries(CASOS).filter(([k]) => !solo.length || solo.includes(k))) for (const ancho of [390, 1280]) for (const c of E.cities) {
    const ctx = await b.newContext({ viewport: { width: ancho, height: 900 }, serviceWorkers: "block" }), p = await ctx.newPage(), err = []; let pedidos = 0;
    p.on("pageerror", (e) => err.push(String(e)));
    await p.addInitScript(() => localStorage.setItem("pausa", "1")); // sin dibujar el agua: es lo único lento
    await p.clock.install({ time: new Date(gen + horas * 36e5) });
    await p.route((u) => u.hostname !== "localhost", async (r) => { if (!r.request().url().startsWith(E.live.url)) return r.abort(); pedidos++; const x = resp(); if (x === "abort") return r.abort(); if (x === "colgado") return; return r.fulfill(x); });
    await p.goto(`${url}#${c.id}`); await p.waitForSelector("#alto strong.gran"); await p.waitForTimeout(150); await p.clock.fastForward(15000); await p.waitForTimeout(60);
    const q = `${caso} ${ancho} ${c.id}`, u = ult(c), t = await p.evaluate(() => { const x = (s) => document.querySelector(s)?.innerText || ""; return { alto: x("#alto summary"), todo: document.querySelector("#alto").textContent, dela: x("#dela"), curva: document.querySelector("#curva").textContent, senal: (x("#senal") + x("#chips")), lluvia: x("#clluvias"), pron: x("#pronostico"), body: document.body.innerText, ancho: document.documentElement.scrollWidth }; });
    const hay = nueva && !!S[c.id], filas = hay ? JSON.parse(resp().body).filter((f) => f.series_id === S[c.id].id && Date.parse(f.timestart) <= gen + horas * 36e5) : [], v = hay ? filas[filas.length - 1] : { timestart: sig(u.date, 0), valor: u.level_m };
    const d = dm(new Date(Date.parse(v.timestart) - 3 * 36e5).toISOString()), H = num(v.valor);
    ok(!err.length, `${q}: ${err}`); ok(pedidos === 1, `${q}: ${pedidos} pedidos`); ok(t.ancho <= ancho, `${q}: se sale del ancho`);
    ok(t.alto.includes(`el ${d}`) && t.alto.replace(/\s/g, "").includes(`${H}m`), `${q}: cuadro ${t.alto}, esperaba ${H} del ${d}`);
    ok(!/NaN|undefined|Invalid|sin dato m/.test(t.body), `${q}: texto roto`);
    const mapa = await p.evaluate((id) => document.querySelector(`#mapa [data-id="${id}"]`).textContent, c.id);
    ok(mapa.includes(`${H} m`), `${q}: mapa ${mapa}`);
    const cmd = (s) => (/casi quieto/.test(s) || /\(0 cm/.test(s) ? "0" : (/([+-]?\d+)\s*cm/.exec(s.replace(/\s+/g, " ")) || [])[1]?.replace(/[+-]/, "")); ok(cmd(t.alto) === cmd(mapa), `${q}: por día ${cmd(t.alto)} y ${cmd(mapa)}`);
    ok(t.curva.includes(`${num(u.level_m)} m`), `${q}: la curva cambió`);
    if (hay) ok(t.dela.includes(`(${num(u.level_m)} m)`) && t.dela.includes(`(${H} m)`) && t.curva.includes(`el ${dm(u.date)}`), `${q}: falta decir de cuándo es la cuenta: ${t.dela}`);
    else ok(horas < 24 ? !t.dela : /^Cuenta hecha/.test(t.dela), `${q}: aviso de la cuenta: ${t.dela}`);
    ok(/Página atrasada/.test(t.senal) === horas > 6, `${q}: atraso ${t.senal}`);
    if (hay || horas > 24) ok(!/que hoy|[Aa]hora sube|próximos \d+ días/.test(t.pron), `${q}: quedó «hoy» en ${/.{40}(que hoy|[Aa]hora sube|próximos \d+ días)/.exec(t.pron)?.[0]}`);
    if (horas > 24) ok(!/próximos 3 días/.test(t.lluvia) && /Previsión hecha el/.test(t.lluvia) && (/ya pasaron/.test(t.lluvia) === horas > 76), `${q}: lluvia ${t.lluvia.slice(0, 160)}`);
    else ok(/próximos 3 días: del \d+\/\d+ al \d+\/\d+/.test(t.lluvia), `${q}: lluvia sin fecha`);
    if (caso === "record" && c.id === "formosa") ok(/Récord: ya superó/.test(t.todo) && !/podría pasar/.test(t.todo), `${q}: ${t.todo}`);
    ok(/Medido el \d+\/\d+ a las 0/.test(t.todo) === ["corrientes", "itati", "clorinda"].includes(c.id) && /7 cm menos/.test(t.todo) === (c.id === "formosa"), `${q}: hora ${t.todo.slice(-420)}`);
    const pisa = await p.evaluate(() => { const L = [...document.querySelectorAll("#mapa .lab")].flatMap((l) => { return [...l.children].filter((x) => x.textContent && getComputedStyle(x).display !== "none").map((x) => { const r = document.createRange(); r.selectNodeContents(x); const b = r.getBoundingClientRect(); return { de: l.parentElement.dataset.id, t: x.textContent, x: b.x, y: b.y + b.height * 0.2, X: b.right, Y: b.bottom - b.height * 0.2 }; }); });
      return L.flatMap((a, i) => L.slice(i + 1).filter((b) => a.de !== b.de && a.x < b.X && b.x < a.X && a.y < b.Y && b.y < a.Y).map((b) => `${a.t} / ${b.t}`)); });
    ok(!pisa.length, `${q}: en el mapa se pisan ${pisa}`);
    const igu = await p.textContent('#mapa [data-id="iguazu"]'), ita = await p.textContent('#mapa [data-id="itaipu"]');
    if (nueva && caso !== "record") ok(igu.includes(num(JSON.parse(resp().body).filter((f) => f.series_id === S.iguazu.id && Date.parse(f.timestart) <= gen + horas * 36e5).pop().valor)), `${q}: Iguazú ${igu}`);
    const hQ = (gen + horas * 36e5 - Date.parse(E.nodes.find((n) => n.id === "itaipu").provenance[0].observed_at)) / 36e5; ok(/[Vv]iejo/.test(ita) === hQ > 66 && /28\/12/.test(ita), `${q}: Itaipú ${ita}, ${hQ} h`);
    // las ventanas: tienen que abrir y no contradecir
    if (["normal", "caido"].includes(caso)) for (const h of ["curva", "rio", "lluvia"]) { await p.click(`.inf[data-hoja="${h}"]`); await p.clock.fastForward(200); const x = await p.innerText("#hoja"); ok(!/NaN|undefined/.test(x) && (!hay || x.includes("Cuenta hecha con la altura")), `${q}: ventana ${h}`); await p.keyboard.press("Escape"); await p.clock.fastForward(200); await p.waitForTimeout(40); }
    if (caso === "normal" && c.id === "corrientes") { await p.clock.fastForward(29 * 6e4 - 20000); await p.waitForTimeout(60); ok(pedidos === 1, `${q}: insistió, ${pedidos}`); }
    if (caso === "normal") { await p.reload(); await p.waitForSelector("#alto strong.gran"); await p.waitForTimeout(100); ok(pedidos === 1 && (await p.innerText("#alto summary")).replace(/\s/g, "").includes(`${H}m`), `${q}: al recargar`); }
    if (fotos && ["normal", "atraso_6"].includes(caso)) await p.screenshot({ path: path.join(fotos, `${caso}_${ancho}_${c.id}.png`), fullPage: true });
    err.length && console.log(err); await ctx.close();
  }
  await b.close(); srv.close(); console.log(`${bien} bien, ${mal} mal`); process.exit(mal ? 1 : 0);
})();
