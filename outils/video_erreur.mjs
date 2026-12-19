// Vidéo de démonstration du site (squama.app) : une faute de frappe, l'erreur expliquée, le
// conseil, la correction. À relancer quand l'interface change :
//   .venv/bin/python outils/construire_web.py
//   node outils/video_erreur.mjs        (Node 22 ou plus récent)
// Résultat : site/captures/video-erreur.mp4, et video-erreur.jpg (image affichée avant la lecture).
//
// La vraie version web (dist/web) est pilotée dans un Chrome sans fenêtre (protocole DevTools) et
// enregistrée image par image, puis assemblée par ffmpeg. Il faut Google Chrome (autre chemin :
// variable CHROME), ffmpeg et l'environnement .venv. Le dossier site/ n'est pas dans le dépôt.
import { spawn, execFileSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const RACINE = fileURLToPath(new URL("..", import.meta.url));
const SORTIE = join(RACINE, "site", "captures");
const PORT = 9334, PORT_APP = 8798;
const URL_APP = `http://localhost:${PORT_APP}/`;
const CHROME = process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const PART = 0.5, TAILLE = 19;  // part de la console et taille du texte, lisibles même en petit
for (const chemin of [CHROME, join(RACINE, "dist/web/index.html"), join(RACINE, "site/index.html")]) {
  if (!existsSync(chemin)) { console.error("Introuvable : " + chemin); process.exit(1); }
}
// Le logo de la fin est celui de la page d'accueil (le serpent fait le S).
const LOGO = readFileSync(join(RACINE, "site/index.html"), "utf8").match(/<h1 class="marque".*?(<svg.*?<\/svg>)/s)[1]
  .replace(/\s*\n\s*/g, "").replaceAll("oeil-marque", "oeil-video");

const DOSSIER = mkdtempSync(join(tmpdir(), "squama-video-"));
const serveur = spawn(join(RACINE, ".venv/bin/python"), ["-c",
  "import sys, http.server; sys.path.insert(0, 'outils'); from construire_web import Serveur; "
  + `http.server.ThreadingHTTPServer(('127.0.0.1', ${PORT_APP}), Serveur).serve_forever()`],
  { cwd: RACINE, stdio: "ignore" });
const chrome = spawn(CHROME, [
  "--headless=new", `--remote-debugging-port=${PORT}`, `--user-data-dir=${DOSSIER}/profil`,
  "--hide-scrollbars", "--no-first-run", "--no-default-browser-check", "about:blank",
], { stdio: "ignore" });
process.on("exit", () => {
  serveur.kill(); chrome.kill("SIGKILL");
  try { rmSync(DOSSIER, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } catch { /* dossier temporaire */ }
});
const pause = (ms) => new Promise((r) => setTimeout(r, ms));

let cible;
for (let i = 0; i < 50 && !cible; i++) {
  await pause(200);
  try { cible = (await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json()).find((t) => t.type === "page"); } catch {}
}
const ws = new WebSocket(cible.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener("open", r, { once: true }));
let n = 0; const attente = new Map();
ws.addEventListener("message", (e) => { const m = JSON.parse(e.data); if (m.id && attente.has(m.id)) { attente.get(m.id)(m); attente.delete(m.id); } });
const cdp = (method, params = {}) => new Promise((res, rej) => {
  const id = ++n; attente.set(id, (m) => (m.error ? rej(new Error(method + ": " + m.error.message)) : res(m.result)));
  ws.send(JSON.stringify({ id, method, params }));
});
const js = async (code) => {
  const r = await cdp("Runtime.evaluate", { expression: `(async () => { ${code} })()`, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || "erreur JS");
  return r.result.value;
};
const rect = (sel) => js(`const r = document.querySelector(${JSON.stringify(sel)}).getBoundingClientRect(); return { x: r.left, y: r.top, width: r.width, height: r.height };`);
const L = 1024, H = 576, ECHELLE = 1.875;
const IMAGES = `${DOSSIER}/video-images`;
mkdirSync(IMAGES, { recursive: true });
let numero = 0;
// Une capture, gardée k images (25 images par seconde).
const image = async (k = 1) => {
  const r = await cdp("Page.captureScreenshot", { format: "jpeg", quality: 92 });
  const donnees = Buffer.from(r.data, "base64");
  for (let i = 0; i < k; i++) writeFileSync(`${IMAGES}/${String(numero++).padStart(4, "0")}.jpg`, donnees);
};
let souris = { x: 720, y: 340 };
const placerSouris = (x, y) => js(`const c = document.getElementById("curseur-video"); c.style.transform = "translate(${x}px, ${y}px)";`);
const deplacer = async (x, y, k = 14) => {
  const d = { ...souris };
  for (let i = 1; i <= k; i++) {
    const t = i / k, e = t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
    await placerSouris(d.x + (x - d.x) * e, d.y + (y - d.y) * e);
    await cdp("Input.dispatchMouseEvent", { type: "mouseMoved", x: d.x + (x - d.x) * e, y: d.y + (y - d.y) * e });
    await image(1);
  }
  souris = { x, y };
};
const cliquer = async () => {
  await js(`const o = document.getElementById("onde-video"); o.style.left = "${souris.x}px"; o.style.top = "${souris.y}px"; o.classList.remove("clic"); void o.offsetWidth; o.classList.add("clic");`);
  await cdp("Input.dispatchMouseEvent", { type: "mousePressed", x: souris.x, y: souris.y, button: "left", clickCount: 1 });
  await cdp("Input.dispatchMouseEvent", { type: "mouseReleased", x: souris.x, y: souris.y, button: "left", clickCount: 1 });
};
const centre = async (sel) => { const r = await rect(sel); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; };
// Images en temps réel pendant qu'on attend quelque chose (au plus max images).
const attendre = async (condition, max = 200) => {
  for (let i = 0; i < max; i++) { await image(1); if (await js(`return !!(${condition});`)) return; await pause(25); }
  throw new Error("Attente trop longue : " + condition);
};

await cdp("Page.enable"); await cdp("Runtime.enable");
await cdp("Emulation.setDeviceMetricsOverride", { width: L, height: H, deviceScaleFactor: ECHELLE, mobile: false });
await cdp("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: "light" }] });
await cdp("Page.navigate", { url: URL_APP + "?video=" + Date.now() });
await pause(2500);
await js(`for (let i = 0; i < 100 && !window.squama; i++) await new Promise(r => setTimeout(r, 100));`);
await js(`changerReglages({ theme: "squama", position_console: "droite", proportion_console: ${PART}, taille_police: ${TAILLE} });`);
// Python chargé avant d'enregistrer (sinon le premier lancement attend le téléchargement).
await js(`window.squama.ouvrirFichiers([{ nom: "moyenne.py", contenu: "x = 1\\n", ref: null }]);
  await new Promise(r => setTimeout(r, 300)); document.getElementById("btn-executer").click();
  for (let i = 0; i < 300 && !/Terminé/.test(document.getElementById("etat").textContent); i++) await new Promise(r => setTimeout(r, 100));
  document.getElementById("btn-effacer").click();
  const vue = CM.EditorView.findFromDOM(document.querySelector(".cm-editor"));
  const texte = "notes = [12, 15, 9, 17]\\nmoyenne = sum(notes) / len(notes)\\n";
  vue.dispatch({ changes: { from: 0, to: vue.state.doc.length, insert: texte }, selection: { anchor: texte.length } });
  vue.focus();
  // Pointeur de souris dessiné dans la page (Chrome sans fenêtre n'en affiche pas).
  const st = document.createElement("style");
  st.textContent = "#curseur-video{position:fixed;left:0;top:0;z-index:99999;pointer-events:none;width:22px;height:22px;filter:drop-shadow(0 1px 2px rgba(0,0,0,.35))}"
    + "#onde-video{position:fixed;z-index:99998;pointer-events:none;width:36px;height:36px;margin:-18px 0 0 -18px;border-radius:50%;background:rgba(13,138,128,.35);opacity:0;transform:scale(.3)}"
    + "#onde-video.clic{animation:onde .45s ease-out}@keyframes onde{0%{opacity:1;transform:scale(.3)}100%{opacity:0;transform:scale(1.4)}}"
    + "#fin-video{position:fixed;inset:0;z-index:99997;pointer-events:none;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;background:#fff;opacity:0;transition:opacity .4s;font:600 92px/1.1 system-ui,-apple-system,sans-serif;color:#0d8a80}"
    + "#fin-video span{background:linear-gradient(90deg,#34d399,#0891b2);-webkit-background-clip:text;color:transparent}.marque-video{display:flex;align-items:baseline;letter-spacing:-.01em}.marque-video svg{height:.72em;width:auto;aspect-ratio:15.7/19.8;margin-right:.02em;transform:translateY(.015em);fill:#34d399}#fin-video small{font:500 26px system-ui,-apple-system,sans-serif;color:#4f625f}";
  document.head.appendChild(st);
  document.body.insertAdjacentHTML("beforeend", '<div id="onde-video"></div><svg id="curseur-video" viewBox="0 0 24 24"><path d="M4 2l15 11.5-6.6.9 3.9 7.4-3 1.5-3.8-7.5L4 20.5z" fill="#fff" stroke="#111" stroke-width="1.4" stroke-linejoin="round"/></svg>'
    + '<div id="fin-video"><div class="marque-video">${LOGO}<span>quama</span></div><small>Les erreurs Python expliquées en français · squama.app</small></div>');
  await new Promise(r => setTimeout(r, 500));`);
await placerSouris(souris.x, souris.y);
await image(15);

// 1. L'élève écrit la dernière ligne… avec une faute de frappe.
for (const lettre of 'print("Moyenne :", moyene)') {
  await cdp("Input.insertText", { text: lettre });
  await image(2);
}
await cdp("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
await cdp("Input.dispatchKeyEvent", { type: "keyUp", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
await image(6);

// 2. Exécuter : l'erreur est expliquée.
let p = await centre("#btn-executer");
await deplacer(p.x, p.y);
await cliquer();
await image(2);
await deplacer(p.x + 140, p.y + 300, 8);  // hors du bouton : pas d'infobulle
await attendre(`document.querySelector(".carte-erreur")`);
for (let i = 0; i < 6; i++) { await pause(40); await image(1); }
await image(40);

// 3. Le conseil.
p = await centre(".ouvrir-conseil");
await deplacer(p.x, p.y);
await cliquer();
for (let i = 0; i < 5; i++) { await pause(40); await image(1); }
await image(55);
const imageConseil = numero - 1;  // sert d'image avant la lecture

// 4. Correction : il manque un n.
p = await js(`const vue = CM.EditorView.findFromDOM(document.querySelector(".cm-editor"));
  const pos = vue.state.doc.toString().lastIndexOf("moyene") + 4; const c = vue.coordsAtPos(pos);
  return { x: c.left, y: (c.top + c.bottom) / 2 };`);
await deplacer(p.x, p.y);
await cliquer();
await image(6);
await cdp("Input.insertText", { text: "n" });
await image(12);

// 5. On relance : ça marche.
p = await centre("#btn-executer");
await deplacer(p.x, p.y);
await cliquer();
await image(2);
await deplacer(p.x + 140, p.y + 300, 8);
await attendre(`/Terminé/.test(document.getElementById("etat").textContent)`);
await image(40);

// 6. Fin.
await js(`document.getElementById("fin-video").style.opacity = 1; document.getElementById("curseur-video").style.display = "none";`);
for (let i = 0; i < 10; i++) { await pause(40); await image(1); }
await image(32);
ws.close();

// Assemblage.
mkdirSync(SORTIE, { recursive: true });
const ffmpeg = (...args) => execFileSync("ffmpeg", ["-y", "-loglevel", "error", ...args], { stdio: "inherit" });
const video = join(SORTIE, "video-erreur.mp4");
ffmpeg("-framerate", "25", "-i", `${IMAGES}/%04d.jpg`, "-c:v", "libx264", "-preset", "slow", "-crf", "22",
  "-pix_fmt", "yuv420p", "-movflags", "+faststart", video);
writeFileSync(join(SORTIE, "video-erreur.jpg"), readFileSync(`${IMAGES}/${String(imageConseil).padStart(4, "0")}.jpg`));
console.log(`Vidéo enregistrée : ${video} (${(numero / 25).toFixed(1)} s)`);
process.exit(0);
