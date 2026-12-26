#!/usr/bin/env node
/**
 * SSDP discovery for Roku TVs on the local network.
 * Highlights TCL 5-Series / S535 matches.
 */

import dgram from "node:dgram";
import http from "node:http";

const SSDP_ADDR = "239.255.255.250";
const SSDP_PORT = 1900;
const SEARCH_TIMEOUT_MS = 2500;
const JSON_MODE = process.argv.includes("--json");

const M_SEARCH = [
  "M-SEARCH * HTTP/1.1",
  `HOST: ${SSDP_ADDR}:${SSDP_PORT}`,
  'MAN: "ssdp:discover"',
  "MX: 2",
  "ST: roku:ecp",
  "",
  "",
].join("\r\n");

function extractTag(xml, tag) {
  const re = new RegExp(`<${tag}>([\\s\\S]*?)</${tag}>`, "i");
  const match = xml.match(re);
  return match ? match[1].trim() : "";
}

function fetchDeviceInfo(locationUrl) {
  return new Promise((resolve) => {
    let url;
    try {
      url = new URL("/query/device-info", locationUrl);
    } catch {
      resolve(null);
      return;
    }

    const req = http.get(url, { timeout: 2000 }, (res) => {
      if (res.statusCode !== 200) {
        res.resume();
        resolve({
          ip: url.hostname,
          port: Number(url.port) || 8060,
          friendlyName: "",
          modelName: "",
          vendorName: "",
          softwareVersion: "",
          statusCode: res.statusCode,
        });
        return;
      }

      const chunks = [];
      res.on("data", (c) => chunks.push(c));
      res.on("end", () => {
        const xml = Buffer.concat(chunks).toString("utf8");
        resolve({
          ip: url.hostname,
          port: Number(url.port) || 8060,
          friendlyName: extractTag(xml, "friendly-device-name") || extractTag(xml, "user-device-name"),
          modelName: extractTag(xml, "model-name"),
          modelNumber: extractTag(xml, "model-number"),
          hardwareId: extractTag(xml, "hardware-id"),
          vendorName: extractTag(xml, "vendor-name"),
          softwareVersion: extractTag(xml, "software-version"),
          statusCode: 200,
        });
      });
    });

    req.on("timeout", () => {
      req.destroy();
      resolve(null);
    });
    req.on("error", () => resolve(null));
  });
}

function isTcl535Match(dev) {
  const hay = `${dev.friendlyName} ${dev.modelName} ${dev.modelNumber || ""} ${dev.hardwareId || ""} ${dev.vendorName}`.toLowerCase();
  return (
    hay.includes("50s535") ||
    hay.includes("a118x") ||
    hay.includes("535") ||
    (hay.includes("tcl") && hay.includes("5-series")) ||
    hay.includes("s535")
  );
}

async function discover() {
  const locations = new Set();
  const socket = dgram.createSocket({ type: "udp4", reuseAddr: true });

  await new Promise((resolve) => {
    socket.on("message", (msg) => {
      const text = msg.toString("utf8");
      const match = text.match(/^LOCATION:\s*(.+)$/im);
      if (match) {
        locations.add(match[1].trim());
      }
    });

    socket.on("error", (err) => {
      if (!JSON_MODE) {
        console.error(`SSDP socket error: ${err.message}`);
      }
      resolve();
    });

    socket.bind(0, () => {
      const buf = Buffer.from(M_SEARCH, "utf8");
      socket.send(buf, 0, buf.length, SSDP_PORT, SSDP_ADDR);
      setTimeout(() => socket.send(buf, 0, buf.length, SSDP_PORT, SSDP_ADDR), 600);
      setTimeout(() => {
        socket.close();
        resolve();
      }, SEARCH_TIMEOUT_MS);
    });
  });

  const infos = (await Promise.all([...locations].map(fetchDeviceInfo))).filter(Boolean);
  const seen = new Set();
  const devices = [];
  for (const dev of infos) {
    if (seen.has(dev.ip)) continue;
    seen.add(dev.ip);
    devices.push({
      ...dev,
      isTcl535: isTcl535Match(dev),
    });
  }

  devices.sort((a, b) => Number(b.isTcl535) - Number(a.isTcl535) || a.ip.localeCompare(b.ip));

  if (JSON_MODE) {
    console.log(JSON.stringify(devices, null, 2));
    return;
  }

  if (devices.length === 0) {
    console.log("No Roku devices discovered via SSDP.");
    console.log("Tip: Confirm your Mac and TCL S535 are on the same LAN/Wi-Fi and ECP Network access is Permissive.");
    return;
  }

  console.log(`Found ${devices.length} Roku device(s):\n`);
  for (const d of devices) {
    const tag = d.isTcl535 ? " [TCL 535 MATCH]" : "";
    const status = d.statusCode === 200 ? "ECP OK" : `ECP HTTP ${d.statusCode}`;
    console.log(`  ${d.ip}:${d.port}${tag}`);
    console.log(`    Name:   ${d.friendlyName || "(unnamed)"}`);
    console.log(`    Model:  ${d.vendorName || "Roku"} ${d.modelName || d.modelNumber || "Unknown"}`);
    console.log(`    OS:     ${d.softwareVersion || "Unknown"}  (${status})\n`);
  }
}

discover();
