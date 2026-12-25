// Films the app's page for the README, with film_app.py running: node film_app.mjs setup|live|site|walk OUT_DIR [frames]
// Real clicks and typing go through Chrome's DevTools protocol; every picture is what the page showed. Node 22 or newer, Google Chrome.
import { spawn } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync, existsSync, rmSync, mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
const BASE = process.env.BASE || "http://127.0.0.1:8090", [mode, out, count = "40"] = process.argv.slice(2), [W, H] = (process.env.SIZE || (mode === "live" ? "1200x690" : "1200x900")).split("x").map(Number);
const CHROME = process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", profile = mkdtempSync(join(tmpdir(), "film-")), sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const chrome = spawn(CHROME, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--no-first-run", "--hide-scrollbars", "--mute-audio", "--force-color-profile=srgb", "about:blank"], { stdio: "ignore" });
let port; for (let i = 0; i < 300 && !port; i++) { const f = join(profile, "DevToolsActivePort"); if (existsSync(f)) port = readFileSync(f, "utf8").split("\n")[0]; else await sleep(100); }
const page = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find((t) => t.type === "page"), ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise((r) => ws.addEventListener("open", r, { once: true }));
let id = 0; const pending = new Map(); ws.addEventListener("message", (m) => { const d = JSON.parse(m.data); if (d.id) { pending.get(d.id)(d.result); pending.delete(d.id); } });
const send = (method, params = {}) => new Promise((r) => { pending.set(++id, r); ws.send(JSON.stringify({ id, method, params })); }), ev = async (e) => (await send("Runtime.evaluate", { expression: e, awaitPromise: true, returnByValue: true })).result?.value;
const until = async (e, what = e) => { for (let i = 0; i < 200; i++) { if (await ev(e)) return; await sleep(50); } throw new Error("waited 10 s for: " + what + " | page says: " + await ev("location.href + \" / \" + document.getElementById(\"msg\")?.textContent + \" / \" + document.getElementById(\"big\")?.textContent")); };
mkdirSync(out, { recursive: true }); let n = 0;
const shot = async (hold = 1) => { const s = await send("Page.captureScreenshot", { format: "png" }); for (let i = 0; i < hold; i++) writeFileSync(join(out, String(n++).padStart(4, "0") + ".png"), Buffer.from(s.data, "base64")); };
const click = async (x, y) => { for (const type of ["mousePressed", "mouseReleased"]) await send("Input.dispatchMouseEvent", { type, x, y, button: "left", clickCount: 1 }); };
const press = async (sel) => { await ev(`document.querySelector('${sel}').scrollIntoView({block:'nearest'})`); const [x, y] = await ev(`(()=>{const r=document.querySelector('${sel}').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()`); await click(x, y); };
const type = async (sel, s) => { await press(sel); await ev(`document.querySelector('${sel}').select()`); await send("Input.insertText", { text: s }); };
const mark = async (px, py) => { const [x, y] = await ev(`(()=>{const c=document.getElementById('mark'),r=c.getBoundingClientRect();return [r.x+${px}*r.width/c.width,r.y+${py}*r.height/c.height]})()`); await click(x, y); };
const step = async () => { const was = await ev("window.frames_seen||0"); await fetch("http://127.0.0.1:8091/"); await until(`(window.frames_seen||0)>${was}`, "the next frame"); };
await send("Page.enable"); await send("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: +(process.env.SCALE || 1), mobile: false });
await send("Page.navigate", { url: BASE + "/#/" + (mode === "live" ? "live" : "setup") }); await sleep(1200); await ev("document.fonts.ready.then(()=>1)");
if (mode === "walk") { await until("document.getElementById('msg').textContent.startsWith('The lines')"); await press("#clear"); }      // README step 4 against a running app: BASE=http://board:8090
if (mode === "setup" || mode === "walk") {
  const c = JSON.parse(process.env.CLICKS); await until("document.getElementById('msg').textContent===''"); await shot(4);
  for (const [k, side] of [["rail_left", "left"], ["rail_right", "right"]]) { await press(`[data-s=${k}]`); for (const p of c[side]) { await mark(...p); await sleep(260); await shot(2); } }
  await press("[data-s=line_y]"); await mark(c.line_x, c.line_y); await sleep(400); await shot(3); await mark(...c.vp); await sleep(400); await shot(8);
}
if (mode === "walk") {
  await type("#name", process.env.NAME); await press("#save"); await until("document.getElementById('msg').textContent.startsWith('Saved')"); console.log(await ev("document.getElementById('msg').textContent"));
  await until("/^\\d+$/.test(document.getElementById('big').textContent)", "a number"); console.log("number:", await ev("document.getElementById('big').textContent")); await shot();
}
if (mode === "site") {
  const s = JSON.parse(process.env.SITE); await until("document.getElementById('msg').textContent.startsWith('The lines')"); await ev("document.querySelector('#speed').scrollIntoView({block:'center'})"); await shot(2);
  for (const [k, v] of Object.entries(s)) { await type("#" + k, v); await shot(3); } await press("#check"); await sleep(500); await ev("document.getElementById('sitemsg').scrollIntoView({block:'end'})"); await sleep(100); await shot(12);
}
if (mode === "live" && process.env.SITE) { await fetch(BASE + "/api/site", { method: "POST", headers: { "Content-Type": "application/json" }, body: process.env.SITE }); await ev("load()"); }
if (mode === "live") console.log(JSON.stringify(await ev(`["#big","canvas","img"].flatMap((q)=>[...document.querySelectorAll(q)].map((e)=>{const r=e.getBoundingClientRect();return [q,e.id,r.x,r.y,r.width,r.height]}))`)));
if (mode === "live") for (let i = 0; i < +count; i++) { await step(); await sleep(40); await shot(); }
console.log(`${n} pictures in ${out}`); ws.close(); chrome.kill(); await sleep(200); rmSync(profile, { recursive: true, force: true });
