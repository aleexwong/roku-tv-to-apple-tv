#!/usr/bin/env node
/**
 * Zero-dependency Companion Relay + Web Side-Launcher for TCL 5-Series S535 Roku TV.
 * Proxies LAN ECP traffic for the sideloaded Roku channel when on-TV self-ECP is blocked.
 */

import http from "node:http";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const SAFE_ID_RE = /^[A-Za-z0-9._-]+$/;
const ENDPOINTS = [
  "GET /api/health",
  "GET /",
  "GET /ecp/apps",
  "GET /ecp/device-info",
  "GET /ecp/active-app",
  "GET /ecp/icon/:id",
  "POST /ecp/launch/:id",
  "POST /ecp/keypress/:key",
];

function isPrivateOrLoopbackIpv4(host) {
  if (typeof host !== "string") return false;
  const trimmed = host.trim();
  const m = trimmed.match(/^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/);
  if (!m) return false;
  const octets = m.slice(1).map(Number);
  if (octets.some((o) => o < 0 || o > 255)) return false;
  const [a, b] = octets;
  if (a === 127) return true;
  if (a === 10) return true;
  if (a === 192 && b === 168) return true;
  if (a === 172 && b >= 16 && b <= 31) return true;
  return false;
}

function getLocalLanIp() {
  const ifaces = os.networkInterfaces();
  for (const name of Object.keys(ifaces)) {
    for (const info of ifaces[name] || []) {
      if (info.family === "IPv4" && !info.internal) {
        return info.address;
      }
    }
  }
  return "127.0.0.1";
}

// Host names a public website cannot point at this relay through DNS rebinding:
// IPv4 literals, single-label names (localhost, raspberrypi), *.local, or the bind host.
function isTrustedHostHeader(hostHeader, bindHost) {
  const m = /^([A-Za-z0-9._-]+)(?::\d{1,5})?$/.exec(hostHeader || "");
  if (!m) return false;
  const name = m[1].toLowerCase();
  return (
    /^(\d{1,3}\.){3}\d{1,3}$/.test(name) ||
    !name.includes(".") ||
    name.endsWith(".local") ||
    name === bindHost.toLowerCase()
  );
}

// Browsers send Origin on cross-site reads and on every POST. The Roku channel and
// curl send none, so a missing Origin is allowed.
function isSameOriginOrAbsent(req) {
  const { origin, host } = req.headers;
  return origin === undefined || origin.toLowerCase() === `http://${host}`.toLowerCase();
}

function sendJson(res, statusCode, payload) {
  const body = JSON.stringify(payload);
  res.writeHead(statusCode, {
    "Content-Type": "application/json; charset=utf-8",
    "Content-Length": Buffer.byteLength(body),
  });
  res.end(body);
}

function isSafeSegment(seg) {
  return SAFE_ID_RE.test(seg) && !seg.includes("..");
}

function proxyToRoku({ rokuIp, rokuPort, method, targetPath, res }) {
  const proxyReq = http.request(
    {
      hostname: rokuIp,
      port: rokuPort,
      path: targetPath,
      method,
      timeout: 5000,
    },
    (proxyRes) => {
      const chunks = [];
      proxyRes.on("data", (chunk) => chunks.push(chunk));
      proxyRes.on("end", () => {
        const body = Buffer.concat(chunks);
        const headers = {
          "Content-Length": body.length,
        };
        if (proxyRes.headers["content-type"]) {
          headers["Content-Type"] = proxyRes.headers["content-type"];
        }
        res.writeHead(proxyRes.statusCode || 502, headers);
        res.end(body);
      });
    },
  );

  proxyReq.on("timeout", () => {
    proxyReq.destroy();
    if (!res.headersSent) {
      sendJson(res, 504, { ok: false, error: `Timeout reaching Roku TV at ${rokuIp}:${rokuPort}` });
    }
  });

  proxyReq.on("error", (err) => {
    if (!res.headersSent) {
      sendJson(res, 502, { ok: false, error: `Failed reaching Roku TV: ${err.message}` });
    }
  });

  proxyReq.end();
}

function buildWebUiHtml(rokuIp, rokuPort) {
  const safeTarget = `${rokuIp}:${rokuPort}`.replaceAll("<", "&lt;").replaceAll(">", "&gt;");
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>Side Launcher — TCL 5-Series S535 (Apple TV Style)</title>
<style>
  :root {
    --bg: #090a0f;
    --glass: rgba(255, 255, 255, 0.08);
    --glass-border: rgba(255, 255, 255, 0.18);
    --pill-bg: rgba(20, 24, 34, 0.72);
    --text: #f8fafc;
    --muted: rgba(241, 245, 249, 0.68);
    --cyan: #38bdf8;
    --teal: #2dd4bf;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI", sans-serif;
    background:
      radial-gradient(ellipse 65% 42% at 22% 10%, rgba(56, 189, 248, 0.22), transparent 65%),
      radial-gradient(ellipse 58% 40% at 82% 12%, rgba(167, 139, 250, 0.20), transparent 65%),
      var(--bg);
    color: var(--text);
    min-height: 100vh;
    padding-bottom: 48px;
  }
  header.topbar {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    padding: 20px 36px;
    gap: 16px;
  }
  .brand { display: flex; flex-direction: column; }
  .brand strong { font-size: 15px; letter-spacing: .01em; }
  .brand span { font-size: 12px; color: var(--muted); }
  nav.pillbar {
    display: inline-flex;
    gap: 6px;
    padding: 6px;
    border-radius: 999px;
    background: var(--pill-bg);
    border: 1px solid var(--glass-border);
    backdrop-filter: blur(24px);
    -webkit-backdrop-filter: blur(24px);
    box-shadow: 0 12px 34px rgba(0, 0, 0, 0.45);
  }
  nav.pillbar button {
    border: none;
    background: transparent;
    color: rgba(255, 255, 255, 0.78);
    font-size: 13px;
    font-weight: 600;
    padding: 9px 22px;
    border-radius: 999px;
    cursor: pointer;
    transition: background .16s ease, color .16s ease, transform .16s ease;
  }
  nav.pillbar button:hover { color: #fff; background: rgba(255, 255, 255, 0.14); }
  nav.pillbar button.active {
    background: #fff;
    color: #090a0f;
    box-shadow: 0 4px 14px rgba(255, 255, 255, 0.25);
  }
  .status-right {
    justify-self: end;
    text-align: right;
    font-size: 12px;
    color: var(--muted);
  }
  .status-right strong { color: #fff; }
  main { max-width: 1280px; margin: 0 auto; padding: 0 36px; }
  .top-shelf {
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    gap: 24px;
    padding: 28px 0 32px;
  }
  .kicker {
    font-size: 11px;
    font-weight: 700;
    letter-spacing: .12em;
    color: #93c5fd;
    margin-bottom: 6px;
  }
  .top-shelf h1 { margin: 0 0 8px; font-size: 38px; letter-spacing: -.02em; }
  .top-shelf p { margin: 0; font-size: 15px; color: var(--muted); max-width: 600px; }
  .shelf-actions { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 18px; }
  .chip-btn {
    border: 1px solid var(--glass-border);
    background: rgba(255, 255, 255, 0.12);
    color: #fff;
    padding: 10px 18px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    backdrop-filter: blur(18px);
    transition: transform .15s ease, background .15s ease;
  }
  .chip-btn.primary { background: #fff; color: #090a0f; border-color: #fff; }
  .chip-btn:hover { transform: scale(1.03); }
  .dock {
    background: var(--glass);
    border: 1px solid var(--glass-border);
    border-radius: 28px;
    padding: 22px;
    backdrop-filter: blur(28px);
    -webkit-backdrop-filter: blur(28px);
    box-shadow: 0 24px 60px rgba(0, 0, 0, 0.45);
    margin-bottom: 28px;
  }
  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(186px, 1fr));
    gap: 20px;
  }
  .tile {
    border: none;
    background: transparent;
    color: var(--text);
    padding: 0;
    cursor: pointer;
    text-align: center;
    transition: transform .18s cubic-bezier(.22, 1, .36, 1);
  }
  .tile-card {
    aspect-ratio: 16 / 9;
    border-radius: 18px;
    background: linear-gradient(145deg, rgba(30, 41, 59, 0.92), rgba(15, 23, 42, 0.96));
    border: 1px solid rgba(255, 255, 255, 0.14);
    box-shadow: 0 10px 24px rgba(0, 0, 0, 0.42);
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    position: relative;
    transition: box-shadow .18s ease, border-color .18s ease;
  }
  .tile-card::after {
    content: "";
    position: absolute;
    inset: 0;
    background: linear-gradient(135deg, rgba(255, 255, 255, 0.16), transparent 48%);
    pointer-events: none;
  }
  .tile-card img { width: 100%; height: 100%; object-fit: contain; }
  .tile-card .glyph { font-size: 17px; font-weight: 700; letter-spacing: .02em; padding: 12px; }
  .tile-card.hdmi { background: linear-gradient(135deg, #0ea5e9, #1d4ed8); }
  .tile-card.earc { background: linear-gradient(135deg, #14b8a6, #0f766e); }
  .tile-card.tuner { background: linear-gradient(135deg, #f59e0b, #c2410c); }
  .tile-card.av { background: linear-gradient(135deg, #c084fc, #7e22ce); }
  .tile-card.ctrl { background: linear-gradient(135deg, #10b981, #0f766e); }
  .tile:hover, .tile:focus-visible { transform: scale(1.07); outline: none; }
  .tile:hover .tile-card, .tile:focus-visible .tile-card {
    border-color: rgba(255, 255, 255, 0.92);
    box-shadow: 0 20px 38px rgba(0, 0, 0, 0.65);
  }
  .tile .label {
    margin-top: 9px;
    font-size: 13px;
    font-weight: 600;
    color: rgba(248, 250, 252, 0.85);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .tile:hover .label { color: #fff; }
  .section-label {
    font-size: 13px;
    font-weight: 600;
    color: var(--muted);
    letter-spacing: .04em;
    text-transform: uppercase;
    margin: 12px 0 14px;
  }
  .hidden { display: none !important; }
  .toast {
    position: fixed; left: 50%; bottom: 24px; transform: translateX(-50%);
    background: rgba(24, 30, 46, 0.92);
    border: 1px solid var(--glass-border);
    backdrop-filter: blur(18px);
    color: #fff; padding: 11px 22px; border-radius: 999px;
    font-size: 13px; font-weight: 600;
    opacity: 0; transition: opacity .2s;
    pointer-events: none;
  }
  .toast.show { opacity: 1; }
  @media (max-width: 820px) {
    header.topbar { grid-template-columns: 1fr; justify-items: center; text-align: center; padding: 16px; }
    .status-right { justify-self: center; text-align: center; }
    main { padding: 0 16px; }
    .top-shelf { flex-direction: column; align-items: flex-start; }
  }
</style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <strong>Side Launcher</strong>
      <span>TCL 5-Series S535</span>
    </div>
    <nav class="pillbar" aria-label="Primary">
      <button class="active" data-tab="home" onclick="setTab('home')">Home</button>
      <button data-tab="inputs" onclick="setTab('inputs')">Inputs</button>
      <button data-tab="apps" onclick="setTab('apps')">Apps</button>
      <button data-tab="remote" onclick="setTab('remote')">Remote</button>
    </nav>
    <div class="status-right">
      <div><strong>${safeTarget}</strong></div>
      <div id="health">Checking relay...</div>
    </div>
  </header>

  <main>
    <section class="top-shelf">
      <div>
        <div class="kicker" id="kicker">TOP DOCK</div>
        <h1 id="heroTitle">Apple TV Style Launcher</h1>
        <p id="heroSub">Instant companion remote and ECP relay for your TCL 5-Series S535 4K QLED Roku TV.</p>
        <div class="shelf-actions">
          <button class="chip-btn primary" onclick="launch('dev')">Open on TV</button>
          <button class="chip-btn" onclick="loadApps()">Sync Channels</button>
        </div>
      </div>
    </section>

    <section class="dock" id="dockSection">
      <div class="grid" id="dockGrid"></div>
    </section>

    <div class="section-label" id="lowerLabel">All Channels</div>
    <div class="grid" id="lowerGrid"></div>
  </main>

  <div class="toast" id="toast"></div>
<script>
const DEFAULT_INPUTS = [
  { id: "tvinput.hdmi1", name: "HDMI 1", cls: "hdmi" },
  { id: "tvinput.hdmi2", name: "HDMI 2", cls: "hdmi" },
  { id: "tvinput.hdmi3", name: "HDMI 3", cls: "hdmi" },
  { id: "tvinput.hdmi4", name: "HDMI 4 • eARC", cls: "earc" },
  { id: "tvinput.dtv", name: "Live TV", cls: "tuner" },
  { id: "tvinput.cvbs", name: "AV Input", cls: "av" },
];
const REMOTE_KEYS = [
  { id: "Home", name: "Home" }, { id: "Back", name: "Back" },
  { id: "Up", name: "Up" }, { id: "Down", name: "Down" },
  { id: "Left", name: "Left" }, { id: "Right", name: "Right" },
  { id: "Select", name: "OK" }, { id: "Info", name: "Options (*)" },
  { id: "VolumeUp", name: "Volume +" }, { id: "VolumeDown", name: "Volume -" },
  { id: "VolumeMute", name: "Mute" }, { id: "PowerOff", name: "Power Off" },
];
let state = { tab: "home", inputs: DEFAULT_INPUTS, apps: [] };
let toastTimer;

function toast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 2600);
}
async function launch(id) {
  const r = await fetch("/ecp/launch/" + encodeURIComponent(id), { method: "POST" });
  toast(r.ok ? "Launched " + id : "Failed HTTP " + r.status);
}
async function sendKey(k) {
  const r = await fetch("/ecp/keypress/" + encodeURIComponent(k), { method: "POST" });
  toast(r.ok ? "Sent " + k : "Failed HTTP " + r.status);
}
function makeTile(item, mode) {
  const btn = document.createElement("button");
  btn.className = "tile";
  btn.onclick = () => mode === "key" ? sendKey(item.id) : launch(item.id);
  const card = document.createElement("div");
  card.className = "tile-card " + (item.cls || (mode === "key" ? "ctrl" : ""));
  if (mode === "app" && item.useIcon !== false) {
    const img = document.createElement("img");
    img.src = "/ecp/icon/" + encodeURIComponent(item.id);
    img.alt = item.name;
    img.loading = "lazy";
    img.onerror = () => { img.remove(); card.innerHTML = '<div class="glyph">' + item.name.replace(/</g, "&lt;") + '</div>'; };
    card.appendChild(img);
  } else {
    const g = document.createElement("div");
    g.className = "glyph";
    g.textContent = item.name;
    card.appendChild(g);
  }
  const label = document.createElement("div");
  label.className = "label";
  label.textContent = item.name;
  btn.appendChild(card);
  btn.appendChild(label);
  return btn;
}
function render() {
  document.querySelectorAll("nav.pillbar button").forEach(b => {
    b.classList.toggle("active", b.dataset.tab === state.tab);
  });
  const dock = document.getElementById("dockGrid");
  const lower = document.getElementById("lowerGrid");
  const lowerLabel = document.getElementById("lowerLabel");
  const kicker = document.getElementById("kicker");
  const heroTitle = document.getElementById("heroTitle");
  dock.innerHTML = "";
  lower.innerHTML = "";

  if (state.tab === "home") {
    kicker.textContent = "TOP DOCK";
    heroTitle.textContent = "Apple TV Style Launcher";
    state.inputs.slice(0, 5).forEach(i => dock.appendChild(makeTile(i, "input")));
    lowerLabel.textContent = "Installed Channels";
    lowerLabel.classList.remove("hidden");
    state.apps.forEach(a => lower.appendChild(makeTile(a, "app")));
  } else if (state.tab === "inputs") {
    kicker.textContent = "TCL 5-SERIES S535";
    heroTitle.textContent = "TV Inputs & eARC";
    state.inputs.forEach(i => dock.appendChild(makeTile(i, "input")));
    lowerLabel.classList.add("hidden");
  } else if (state.tab === "apps") {
    kicker.textContent = "INSTALLED CHANNELS";
    heroTitle.textContent = "All Apps";
    state.apps.slice(0, 5).forEach(a => dock.appendChild(makeTile(a, "app")));
    lowerLabel.textContent = "More Channels";
    lowerLabel.classList.toggle("hidden", state.apps.length <= 5);
    state.apps.slice(5).forEach(a => lower.appendChild(makeTile(a, "app")));
  } else {
    kicker.textContent = "QUICK CONTROLS";
    heroTitle.textContent = "Remote Controls";
    REMOTE_KEYS.slice(0, 5).forEach(k => dock.appendChild(makeTile(k, "key")));
    lowerLabel.textContent = "More Buttons";
    lowerLabel.classList.remove("hidden");
    REMOTE_KEYS.slice(5).forEach(k => lower.appendChild(makeTile(k, "key")));
  }
}
function setTab(tab) { state.tab = tab; render(); }
async function loadApps() {
  render();
  try {
    const res = await fetch("/ecp/apps");
    if (!res.ok) {
      document.getElementById("health").textContent = "TV ECP HTTP " + res.status;
      return;
    }
    const xmlText = await res.text();
    const doc = new DOMParser().parseFromString(xmlText, "text/xml");
    const apps = [...doc.querySelectorAll("app")].map(el => ({
      id: el.getAttribute("id") || "",
      name: (el.textContent || "").trim(),
    })).filter(a => a.id && a.id !== "dev");
    const foundInputs = apps.filter(a => a.id.startsWith("tvinput.")).map(i => ({
      ...i,
      cls: i.id.includes("hdmi4") ? "earc" : i.id.includes("hdmi") ? "hdmi" : i.id.includes("dtv") ? "tuner" : "av",
    }));
    state.inputs = foundInputs.length ? foundInputs : DEFAULT_INPUTS;
    state.apps = apps.filter(a => !a.id.startsWith("tvinput."));
    document.getElementById("health").textContent = "Connected (" + apps.length + " entries)";
    render();
  } catch (err) {
    document.getElementById("health").textContent = "Relay error: " + err.message;
  }
}
loadApps();
</script>
</body>
</html>`;
}

export function createRelayServer({ rokuIp, rokuPort = 8060, bindHost = "0.0.0.0", port = 8760 } = {}) {
  if (!isPrivateOrLoopbackIpv4(rokuIp)) {
    throw new Error(`Invalid Roku TV IP "${rokuIp}". Expected a private LAN IPv4 address (or 127.0.0.1).`);
  }
  const normalizedPort = Number(rokuPort);
  if (!Number.isInteger(normalizedPort) || normalizedPort <= 0 || normalizedPort > 65535) {
    throw new Error(`Invalid Roku ECP port "${rokuPort}".`);
  }

  const relayHost = bindHost === "0.0.0.0" ? getLocalLanIp() : bindHost;
  const webHtml = buildWebUiHtml(rokuIp, normalizedPort);

  const server = http.createServer((req, res) => {
    const rawUrl = req.url || "/";
    const qIdx = rawUrl.indexOf("?");
    const rawPath = qIdx >= 0 ? rawUrl.slice(0, qIdx) : rawUrl;
    const rawQuery = qIdx >= 0 ? rawUrl.slice(qIdx) : "";

    // Keep websites open in a LAN user's browser from reading or controlling the TV
    if (!isTrustedHostHeader(req.headers.host, bindHost) || !isSameOriginOrAbsent(req)) {
      sendJson(res, 403, { ok: false, error: "Cross-site request blocked by relay" });
      return;
    }

    // Reject path traversal BEFORE URL normalization can collapse segments
    if (rawPath.includes("..") || /%2e/i.test(rawPath)) {
      sendJson(res, 400, { ok: false, error: "Invalid path segment" });
      return;
    }

    if (req.method === "GET" && rawPath === "/") {
      res.writeHead(200, {
        "X-Frame-Options": "DENY",
        "Content-Type": "text/html; charset=utf-8",
        "Content-Length": Buffer.byteLength(webHtml),
      });
      res.end(webHtml);
      return;
    }

    if (req.method === "GET" && rawPath === "/api/health") {
      sendJson(res, 200, {
        ok: true,
        rokuIp,
        rokuPort: normalizedPort,
        relayHost,
        endpoints: ENDPOINTS,
      });
      return;
    }

    if (req.method === "GET" && rawPath === "/ecp/apps") {
      proxyToRoku({ rokuIp, rokuPort: normalizedPort, method: "GET", targetPath: "/query/apps", res });
      return;
    }

    if (req.method === "GET" && rawPath === "/ecp/device-info") {
      proxyToRoku({ rokuIp, rokuPort: normalizedPort, method: "GET", targetPath: "/query/device-info", res });
      return;
    }

    if (req.method === "GET" && rawPath === "/ecp/active-app") {
      proxyToRoku({ rokuIp, rokuPort: normalizedPort, method: "GET", targetPath: "/query/active-app", res });
      return;
    }

    if (req.method === "GET" && rawPath.startsWith("/ecp/icon/")) {
      const id = rawPath.slice("/ecp/icon/".length);
      if (!isSafeSegment(id)) {
        sendJson(res, 400, { ok: false, error: "Invalid app icon ID" });
        return;
      }
      proxyToRoku({ rokuIp, rokuPort: normalizedPort, method: "GET", targetPath: `/query/icon/${id}`, res });
      return;
    }

    if (req.method === "POST" && rawPath.startsWith("/ecp/launch/")) {
      const id = rawPath.slice("/ecp/launch/".length);
      if (!isSafeSegment(id)) {
        sendJson(res, 400, { ok: false, error: "Invalid channel or input ID" });
        return;
      }
      proxyToRoku({
        rokuIp,
        rokuPort: normalizedPort,
        method: "POST",
        targetPath: `/launch/${id}${rawQuery}`,
        res,
      });
      return;
    }

    if (req.method === "POST" && rawPath.startsWith("/ecp/keypress/")) {
      const key = rawPath.slice("/ecp/keypress/".length);
      if (!isSafeSegment(key)) {
        sendJson(res, 400, { ok: false, error: "Invalid keypress name" });
        return;
      }
      proxyToRoku({
        rokuIp,
        rokuPort: normalizedPort,
        method: "POST",
        targetPath: `/keypress/${key}`,
        res,
      });
      return;
    }

    sendJson(res, 404, { ok: false, error: `Unknown route: ${req.method} ${rawPath}` });
  });

  server.listenPort = () =>
    new Promise((resolve, reject) => {
      server.once("error", reject);
      server.listen(port, bindHost, () => {
        server.removeListener("error", reject);
        resolve(server.address());
      });
    });

  return server;
}

function parseCliArgs(argv) {
  let rokuIp = process.env.ROKU_IP || "";
  let rokuPort = Number(process.env.ROKU_PORT || 8060);
  let port = Number(process.env.PORT || 8760);
  let bindHost = process.env.BIND_HOST || "0.0.0.0";

  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === "--roku-ip" && argv[i + 1]) {
      rokuIp = argv[++i];
    } else if (arg === "--roku-port" && argv[i + 1]) {
      rokuPort = Number(argv[++i]);
    } else if (arg === "--port" && argv[i + 1]) {
      port = Number(argv[++i]);
    } else if (arg === "--host" && argv[i + 1]) {
      bindHost = argv[++i];
    }
  }
  return { rokuIp, rokuPort, port, bindHost };
}

const isMain = process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isMain) {
  const { rokuIp, rokuPort, port, bindHost } = parseCliArgs(process.argv.slice(2));
  if (!rokuIp) {
    console.error("Usage: ROKU_IP=192.168.1.50 node tools/companion-relay.mjs [--port 8760]");
    console.error("Tip: Run `npm run discover` to find your TCL 5-Series S535 IP address.");
    process.exit(1);
  }
  const server = createRelayServer({ rokuIp, rokuPort, bindHost, port });
  server
    .listenPort()
    .then((addr) => {
      const displayHost = bindHost === "0.0.0.0" ? getLocalLanIp() : bindHost;
      console.log(`TCL S535 Companion Relay listening on http://${displayHost}:${addr.port}`);
      console.log(`Proxying ECP traffic to http://${rokuIp}:${rokuPort}`);
      console.log(`Open http://${displayHost}:${addr.port} in a browser or enter it in Side Launcher > Settings.`);
    })
    .catch((err) => {
      console.error(`Failed to start relay: ${err.message}`);
      process.exit(1);
    });
}
