"use strict";
const $ = (id) => document.getElementById(id), AZURE = "#1E9EFF", AQUA = "#54DCE8", RED = "#F0343A", BONE = "#F2F4EE", INK = "#0D1715";
const get = async (u, body) => { const r = await fetch(u, body ? {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)} : {}); const d = await r.json(); if (!r.ok) throw new Error(d.error || r.status); return d; };
const text = (el, s) => { if (el.textContent !== s) el.textContent = s; };
let about = null, state = {}, stream = null, img = null, last = 0, came = 0, shown = 0;

/* ---------- Live ---------- */
const poly = (g, pts, close) => { g.beginPath(); pts.forEach(([x, y], i) => i ? g.lineTo(x, y) : g.moveTo(x, y)); if (close) g.closePath(); };
function across(y) {                                                     // the arrival line, from one side of the track zone to the other
  const z = about.zone, n = z.length / 2, L = z.slice(0, n), R = z.slice(n).reverse(), at = (s) => { for (let i = 1; i < n; i++) if (s[i][1] >= y) { const f = (y - s[i - 1][1]) / (s[i][1] - s[i - 1][1]); return s[i - 1][0] + f * (s[i][0] - s[i - 1][0]); } return s[n - 1][0]; };
  return [at(L), at(R)];
}
function track(g, w, line = true) {
  if (!about.zone) return; const z = about.zone, far = z[0][1], near = z[z.length / 2 - 1][1], f = g.createLinearGradient(0, far, 0, near); f.addColorStop(0, "rgba(84,220,232,.30)"); f.addColorStop(1, "rgba(84,220,232,.10)");
  poly(g, z, true); g.fillStyle = f; g.fill(); g.lineWidth = 2 * w; g.strokeStyle = "rgba(84,220,232,.55)"; g.stroke(); if (line) arrival(g, w, about.config.line_y, across(about.config.line_y));
}
function arrival(g, w, y, [a, b]) { g.lineWidth = 6 * w; g.strokeStyle = AQUA; g.beginPath(); g.moveTo(a, y); g.lineTo(b, y); g.stroke(); g.lineWidth = 3 * w; g.fillStyle = INK; for (const x of [a, b]) { g.fillRect(x - 7 * w, y - 7 * w, 14 * w, 14 * w); g.strokeRect(x - 7 * w, y - 7 * w, 14 * w, 14 * w); } }
function draw() {
  const c = $("view"), g = c.getContext("2d"); if (!about?.size) return; const [W, H] = about.size, big = Math.min(1, 1920 / Math.max(W, H)); if (c.width !== Math.round(W * big)) { c.width = Math.round(W * big); c.height = Math.round(H * big); }
  g.setTransform(big, 0, 0, big, 0, 0); if (img) g.drawImage(img, 0, 0, W, H); else { g.fillStyle = INK; g.fillRect(0, 0, W, H); } const w = Math.max(W, H) / 1600, hot = state.people > 0 && ["seen", "counting"].includes(state.state);
  g.save(); if (state.inv) { const m = state.inv; g.transform(m[0][0], m[1][0], m[0][1], m[1][1], m[0][2], m[1][2]); } track(g, w); g.restore();   // with --steady the marks follow the picture
  for (const [x1, y1, x2, y2, inside] of state.people_boxes || []) if (inside) { g.lineWidth = (hot ? 7.5 : 5) * w; g.strokeStyle = hot ? RED : BONE; g.strokeRect(x1, y1, x2 - x1, y2 - y1); }
  if (state.box) { const [x1, y1, x2, y2] = state.box; g.lineWidth = 5 * w; g.strokeStyle = AZURE; g.strokeRect(x1, y1, x2 - x1, y2 - y1); g.font = `600 ${24 * w}px Montserrat`; const s = "Train", tw = g.measureText(s).width + 20 * w; g.fillStyle = INK; g.fillRect(x1 - 2.5 * w, y1 - 38 * w, tw, 36 * w); g.fillStyle = BONE; g.fillText(s, x1 + 7 * w, y1 - 12 * w); }
}
const secs = (n) => `${n} ${n === 1 ? "second" : "seconds"}`;
function show() {
  const s = state.state, big = $("big"), num = s === "counting", n = Math.round(state.likely); big.className = num ? "" : "word";
  text(big, state.error ? "No picture" : num ? String(n) : s === "seen" ? "Train seen" : s === "arrived" ? "Arrived" : s === "none" ? "No train seen" : s === "ended" ? "Clip ended" : s === "unsteady" ? "Picture moved" : about?.config ? "Starting" : "Not set up yet");
  text($("unit"), state.error ? state.error : num ? `${n === 1 ? "second" : "seconds"} to the line` : s === "seen" ? (state.before ? `Last number: ${secs(Math.round(state.before[0]))}, ${state.before[1].toFixed(1)} s ago` : "Working out the seconds") : s === "arrived" ? "The train has reached the line" : s === "setup" || !about?.config ? "Mark the track on the Setup page" : "");
  text($("early"), num ? `earliest ${Math.floor(state.early)} s` : s === "unsteady" ? "It can't be lined up with the setup, so there is no number" : "");
  const k = state.people || 0, p = $("people"); p.hidden = !!state.error || !["none", "seen", "counting", "arrived"].includes(s);      // no picture, or one that moved: say nothing about people, not "nobody"
  text(p, k ? `${k} ${k === 1 ? "person" : "people"} in the track zone${["seen", "counting"].includes(s) ? ", train coming" : ""}` : "Nobody seen in the track zone"); p.className = k && ["seen", "counting"].includes(s) ? "alert" : "";
  const said = (v, left, d) => v === "" || v === undefined ? "no number" : `${v.toFixed(1)} s, off by ${Math.abs(d) < .05 ? "0.0" : (d > 0 ? "+" : "-") + Math.abs(d).toFixed(1)}`;
  const rows = (state.trains || []).map((t) => [`${t.train}`, t.warning_s === "" ? "" : `${t.warning_s.toFixed(1)} s`, said(t.number_10s, t.left_10s, t.diff_10s), said(t.number_5s, t.left_5s, t.diff_5s), `${t.people_in_zone}`, t.note]), key = JSON.stringify(rows);
  if ($("log").dataset.key !== key) { $("log").dataset.key = key; $("log").replaceChildren(...(rows.length ? rows : [["None yet", "", "", "", "", ""]]).map((r) => { const tr = document.createElement("tr"); tr.append(...r.map((v) => { const td = document.createElement("td"); td.textContent = v; return td; })); return tr; })); }
}
function siteWords(s) {
  if (!s) return ["Not checked yet. Enter the line speed on the Setup page."];
  const at = `At ${s.speed_kmh} km/h a train covers the last ${Math.round(s.meters)} m to the line in ${s.seconds.toFixed(1)} s.`, num = `The number can come ${s.first_number_later_s.toFixed(0)} s after that point, which leaves ${s.seconds_with_number.toFixed(1)} s. That comes from simulated trains; on real trains it was sometimes later still.`;
  const rule = s.need_s == null ? "" : s.enough_with_number ? `Your rule asks for ${s.need_s} s. This position meets it, on paper.` : s.enough ? `Your rule asks for ${s.need_s} s. The first sight meets it on paper, the number does not.` : `Your rule asks for ${s.need_s} s. On paper this position is too short.`;
  return [rule, at, num, `Counted from where a 3.7 m high train is ${about.limit_px} px tall, or from the end of the marked rails. Here: ${s.limited_by}. Daylight only.`].filter(Boolean);
}
const siteShow = () => $("site").replaceChildren(...siteWords(about.site).map((t, i) => { const p = document.createElement("p"); p.textContent = t; if (i) { p.className = "dim"; p.style.fontSize = "15px"; } else p.style.fontWeight = 600; return p; }));
async function load() {
  about = await get("/api/about"); text($("where"), `${about.name ? about.name + " · " : ""}${about.camera ? "USB camera" : about.source}${about.steady ? " · steadied" : ""}`); $("simtag").hidden = !about.synthetic; text($("credit"), about.credit && about.credit !== "SYNTHETIC" ? `Clip: ${about.credit}` : ""); $("tbox").hidden = about.camera; siteShow(); draw(); show();
}
function listen() {
  stream = new EventSource("/events"); stream.onmessage = async (m) => {
    const d = JSON.parse(m.data), my = ++came; last = Date.now(); if (!about || d.state.run !== about.run) await load(); let i = null;
    if (d.jpg) { i = new Image(); i.src = "data:image/jpeg;base64," + d.jpg; await i.decode().catch(() => { i = null; }); }
    if (my < shown) return; shown = my;                                 // a picture that took longer to decode than the next one is too old, and so is its number
    state = d.state; if (i) img = i; draw(); show(); window.frames_seen = (window.frames_seen || 0) + 1;
  }; stream.onerror = () => { state = {error: "The board does not answer. Trying again."}; show(); };
}
function tab(t) { for (const k of ["live", "setup"]) { $(k).hidden = k !== t; $("t-" + k).setAttribute("aria-selected", k === t); } $("live2").hidden = t !== "live"; window.history.replaceState(null, "", "#/" + t); if (t === "setup" && !still) newStill(); }
$("t-live").onclick = () => tab("live"); $("t-setup").onclick = () => tab("setup");

/* ---------- Setup ---------- */
const M = {rail_left: [], rail_right: [], line_y: null, vp: null}; let step = "rail_left", still = null, fit = null, known = null, zoom = {k: 1, x: 0, y: 0}, undo = [], timer = null;
async function newStill() {
  text($("msg"), "Taking a picture"); const i = new Image(); i.src = `/api/still?t=${parseFloat($("at").value) || 0}&n=${Date.now()}`;
  try { await i.decode(); } catch { $("msg").className = "bad"; return text($("msg"), "No picture from the source."); } still = i; $("mark").width = i.naturalWidth; $("mark").height = i.naturalHeight; text($("msg"), "");
  if (about?.config && !M.rail_left.length && !M.rail_right.length) { const c = about.config; Object.assign(M, {rail_left: c.rail_left.slice(), rail_right: c.rail_right.slice(), line_y: c.line_y, vp: c.vp}); $("gauge").value = c.gauge_m; $("name").value = about.name; const s = about.site_input || {}; if (s.speed_kmh) $("speed").value = s.speed_kmh; if (s.need_s != null) $("need").value = s.need_s; if (s.hfov) $("hfov").value = s.hfov; if (s.known) { known = s.known[0]; $("known_m").value = s.known[1]; } }
  refit(); paint();
}
function pickStep(s) { step = s; for (const b of document.querySelectorAll(".steps button")) b.classList.toggle("on", b.dataset.s === s); $("pick").classList.toggle("on", s === "known"); }
function paint() {
  const c = $("mark"), g = c.getContext("2d"); g.setTransform(1, 0, 0, 1, 0, 0); g.fillStyle = INK; g.fillRect(0, 0, c.width, c.height); if (!still) return; g.setTransform(zoom.k, 0, 0, zoom.k, zoom.x, zoom.y); g.imageSmoothingEnabled = zoom.k < 4; g.drawImage(still, 0, 0);
  const w = c.width / 1600 / zoom.k; if (fit) { poly(g, fit.zone, true); g.fillStyle = "rgba(84,220,232,.14)"; g.fill(); for (const k of ["left", "right"]) { poly(g, fit.lines[k]); g.lineWidth = 4 * w; g.strokeStyle = AQUA; g.stroke(); } }
  for (const k of ["rail_left", "rail_right"]) for (const [x, y] of M[k]) { g.beginPath(); g.arc(x, y, 9 * w, 0, 7); g.fillStyle = k === "rail_left" ? "#FF7AC8" : AZURE; g.fill(); g.lineWidth = 1.5 * w; g.strokeStyle = INK; g.stroke(); }
  if (M.line_y) { const r = [...M.rail_left, ...M.rail_right].map((p) => p[0]), a = fit ? null : [Math.min(...r, c.width), Math.max(...r, 0)]; let e = a; if (fit) { const keep = about.zone; about.zone = fit.zone; e = across(M.line_y); about.zone = keep; } arrival(g, w, M.line_y, r.length ? e : [0, c.width]); }
  const vp = M.vp || fit?.vp; if (vp) { g.lineWidth = 3 * w; g.strokeStyle = BONE; g.beginPath(); g.arc(vp[0], vp[1], 14 * w, 0, 7); g.moveTo(vp[0] - 22 * w, vp[1]); g.lineTo(vp[0] + 22 * w, vp[1]); g.moveTo(vp[0], vp[1] - 22 * w); g.lineTo(vp[0], vp[1] + 22 * w); g.stroke(); }
  if (known) { g.lineWidth = 3 * w; g.strokeStyle = "#C6F24E"; g.setLineDash([12 * w, 8 * w]); g.beginPath(); g.moveTo(0, known); g.lineTo(c.width, known); g.stroke(); g.setLineDash([]); }
  for (const b of document.querySelectorAll(".steps button")) { const k = b.dataset.s; b.querySelector("span").textContent = k.startsWith("rail") ? (M[k].length ? `(${M[k].length})` : "") : k === "vp" ? (M.vp ? "(set)" : fit ? "(guessed)" : "") : M[k] ? "(set)" : ""; }
}
const body = () => ({...M, gauge_m: parseFloat($("gauge").value), setup_t: parseFloat($("at").value) || 0, name: $("name").value.trim()});
function refit() { clearTimeout(timer); timer = setTimeout(async () => { const e = $("msg"); try { fit = await get("/api/fit", body()); e.className = ""; text(e, "The lines show the rails as the app understands them. They should lie on yours."); } catch (x) { fit = null; e.className = "bad"; text(e, M.rail_left.length + M.rail_right.length ? x.message : ""); } paint(); }, 120); }
function here(e) { const c = $("mark"), r = c.getBoundingClientRect(), s = c.width / r.width; return [(e.clientX - r.left) * s, (e.clientY - r.top) * s]; }
function clickAt(x, y) {
  undo.push(JSON.stringify([M, known])); x = Math.round(x * 10) / 10; y = Math.round(y * 10) / 10;
  if (step === "line_y") { M.line_y = y; if (!M.vp) pickStep("vp"); } else if (step === "vp") M.vp = [x, y]; else if (step === "known") known = y; else M[step].push([x, y]); refit(); paint();
}
{ const c = $("mark"); let down = null; c.onpointerdown = (e) => { down = {p: here(e), z: {...zoom}, moved: false}; c.setPointerCapture(e.pointerId); };
  c.onpointermove = (e) => { if (!down) return; const p = here(e), dx = p[0] - down.p[0], dy = p[1] - down.p[1]; if (Math.hypot(dx, dy) > 8) down.moved = true; if (down.moved) { zoom.x = down.z.x + dx; zoom.y = down.z.y + dy; keep(); paint(); } };
  c.onpointerup = (e) => { if (down && !down.moved) { const p = here(e); clickAt((p[0] - zoom.x) / zoom.k, (p[1] - zoom.y) / zoom.k); } down = null; };
  const keep = () => { zoom.x = Math.min(0, Math.max(c.width * (1 - zoom.k), zoom.x)); zoom.y = Math.min(0, Math.max(c.height * (1 - zoom.k), zoom.y)); };
  c.addEventListener("wheel", (e) => { e.preventDefault(); const [x, y] = here(e), k = Math.min(16, Math.max(1, zoom.k * Math.exp(-e.deltaY / 400))); zoom = {k, x: x - (x - zoom.x) * k / zoom.k, y: y - (y - zoom.y) * k / zoom.k}; keep(); paint(); }, {passive: false}); }
for (const b of document.querySelectorAll(".steps button")) b.onclick = () => pickStep(b.dataset.s); $("pick").onclick = () => pickStep("known");
$("undo").onclick = () => { if (undo.length) { const [m, k] = JSON.parse(undo.pop()); Object.assign(M, m); known = k; refit(); paint(); } };
$("clear").onclick = () => { undo.push(JSON.stringify([M, known])); Object.assign(M, {rail_left: [], rail_right: [], line_y: null, vp: null}); known = fit = null; pickStep("rail_left"); text($("msg"), ""); paint(); };
$("gauge").onchange = refit; $("at").onchange = newStill;
$("save").onclick = async () => { const e = $("msg"); try { const r = await get("/api/save", body()); e.className = ""; text(e, `Saved as ${r.saved}.`); setTimeout(() => tab("live"), 600); } catch (x) { e.className = "bad"; text(e, x.message); } };
$("check").onclick = async () => { const e = $("sitemsg"); try { about.site = await get("/api/site", {speed_kmh: $("speed").value, need_s: $("need").value, hfov: $("hfov").value, known_row: $("known_m").value ? known : null, known_m: $("known_m").value}); e.className = ""; text(e, siteWords(about.site).slice(0, 3).join(" ")); siteShow(); } catch (x) { e.className = "bad"; text(e, x.message); } };
setInterval(() => { if (last && Date.now() - last > 3000 && ["none", "seen", "counting", "arrived"].includes(state.state) && !state.error) { state = {error: "Nothing new from the camera for 3 seconds."}; show(); } }, 500);      // never leave an old number up
pickStep("rail_left"); load().then(() => { listen(); tab(location.hash === "#/setup" || !about.config ? "setup" : "live"); });
