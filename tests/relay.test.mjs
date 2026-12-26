import assert from "node:assert/strict";
import http from "node:http";
import { after, before, test } from "node:test";
import { createRelayServer } from "../tools/companion-relay.mjs";

const MOCK_APPS_XML = `<?xml version="1.0" encoding="UTF-8"?>
<apps>
  <app id="tvinput.hdmi4" type="tvin" version="1.0.0">HDMI 4 eARC</app>
  <app id="837" type="appl" version="2.22.0">YouTube</app>
  <app id="dev" type="appl" version="1.0.0">Side Launcher</app>
</apps>`;

// Minimal valid 1x1 PNG bytes
const MOCK_PNG = Buffer.from(
  "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000a49444154789c63000100000500010d0a2db40000000049454e44ae426082",
  "hex",
);

let mockRoku;
let relayServer;
let relayBase;
let lastRokuRequest = null;
let mockStatusOverride = null;

before(async () => {
  mockRoku = http.createServer((req, res) => {
    lastRokuRequest = { method: req.method, url: req.url };
    if (mockStatusOverride !== null) {
      const code = mockStatusOverride;
      mockStatusOverride = null;
      res.writeHead(code, { "Content-Type": "text/plain" });
      res.end("ECP Forbidden");
      return;
    }
    if (req.method === "GET" && req.url === "/query/apps") {
      res.writeHead(200, { "Content-Type": "text/xml; charset=utf-8" });
      res.end(MOCK_APPS_XML);
      return;
    }
    if (req.method === "GET" && req.url === "/query/icon/837") {
      res.writeHead(200, { "Content-Type": "image/png" });
      res.end(MOCK_PNG);
      return;
    }
    if (req.method === "POST" && req.url?.startsWith("/launch/")) {
      res.writeHead(200);
      res.end();
      return;
    }
    if (req.method === "POST" && req.url?.startsWith("/keypress/")) {
      res.writeHead(200);
      res.end();
      return;
    }
    res.writeHead(404);
    res.end("Not Found");
  });

  await new Promise((resolve) => mockRoku.listen(0, "127.0.0.1", resolve));
  const mockAddr = mockRoku.address();

  relayServer = createRelayServer({
    rokuIp: "127.0.0.1",
    rokuPort: mockAddr.port,
    bindHost: "127.0.0.1",
    port: 0,
  });
  const relayAddr = await relayServer.listenPort();
  relayBase = `http://127.0.0.1:${relayAddr.port}`;
});

after(async () => {
  await Promise.all([
    new Promise((resolve) => relayServer.close(resolve)),
    new Promise((resolve) => mockRoku.close(resolve)),
  ]);
});

test("GET /api/health returns expected JSON", async () => {
  const res = await fetch(`${relayBase}/api/health`);
  assert.equal(res.status, 200);
  const data = await res.json();
  assert.equal(data.ok, true);
  assert.equal(data.rokuIp, "127.0.0.1");
  assert.ok(Array.isArray(data.endpoints));
});

test("GET / serves Apple TV-style TCL S535 Side Launcher HTML", async () => {
  const res = await fetch(`${relayBase}/`);
  assert.equal(res.status, 200);
  const html = await res.text();
  assert.match(html, /TCL/i);
  assert.match(html, /S535/i);
  assert.match(html, /Side Launcher/i);
  assert.match(html, /pillbar/i);
  assert.match(html, /Apple TV Style/i);
  assert.match(html, /TOP DOCK/i);
});

test("GET /ecp/apps proxies XML from mock Roku", async () => {
  const res = await fetch(`${relayBase}/ecp/apps`);
  assert.equal(res.status, 200);
  const xml = await res.text();
  assert.ok(xml.includes("tvinput.hdmi4"));
  assert.ok(xml.includes("YouTube"));
});

test("GET /ecp/icon/:id proxies binary PNG with content-type", async () => {
  const res = await fetch(`${relayBase}/ecp/icon/837`);
  assert.equal(res.status, 200);
  assert.match(res.headers.get("content-type") || "", /image\/png/i);
  const bytes = Buffer.from(await res.arrayBuffer());
  assert.deepEqual(bytes, MOCK_PNG);
});

test("POST /ecp/launch/:id forwards exact POST path and query string", async () => {
  const res = await fetch(`${relayBase}/ecp/launch/837?contentId=abc`, { method: "POST" });
  assert.equal(res.status, 200);
  assert.deepEqual(lastRokuRequest, {
    method: "POST",
    url: "/launch/837?contentId=abc",
  });
});

test("POST /ecp/keypress/:key forwards POST keypress", async () => {
  const res = await fetch(`${relayBase}/ecp/keypress/VolumeUp`, { method: "POST" });
  assert.equal(res.status, 200);
  assert.deepEqual(lastRokuRequest, {
    method: "POST",
    url: "/keypress/VolumeUp",
  });
});

test("403 Forbidden from TV passes through cleanly", async () => {
  mockStatusOverride = 403;
  const res = await fetch(`${relayBase}/ecp/apps`);
  assert.equal(res.status, 403);
});

test("path traversal attempt is rejected with 400", async () => {
  const target = new URL(relayBase);
  const raw = await new Promise((resolve, reject) => {
    const req = http.request(
      {
        hostname: target.hostname,
        port: target.port,
        path: "/ecp/launch/../secret",
        method: "POST",
      },
      (res) => {
        res.resume();
        res.on("end", () => resolve(res.statusCode));
      },
    );
    req.on("error", reject);
    req.end();
  });
  assert.equal(raw, 400);
});
