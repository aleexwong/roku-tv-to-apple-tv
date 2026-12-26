#!/usr/bin/env node
/**
 * Interactive Roku ECP remote forwarder and Secret Screen 2 helper.
 * Zero external dependencies (Node.js built-ins only).
 *
 * Intentionally avoids blind keypress automation inside native Roku Settings
 * or Secret Screen menus: Roku OS restricts UI inspection outside sideloaded
 * developer channels, so you should watch the TV screen while navigating.
 */

import http from "node:http";

const DEFAULT_PORT = 8060;
const REQUEST_TIMEOUT_MS = 3000;
const MACRO_SPACING_MS = 180;
const ESC_SEQUENCE_WAIT_MS = 35;

const SECRET_SCREEN_2_SEQUENCE = [
  "Home",
  "Home",
  "Home",
  "Home",
  "Home",
  "Up",
  "Right",
  "Down",
  "Left",
  "Up",
];

const HIDE_CHECKLIST = `
Stock Roku $0 Hide-Without-Deleting Checklist
----------------------------------------------
1. Settings -> Home screen
   Hide unused items (What to Watch, Featured Free, Sports, Live TV,
   Recommendation rows, Shortcuts). Use Parental Controls as a fallback if
   a build omits a toggle. Optional: set Tile size to Large.

2. Secret Screen 2 (press 's' here or run with --secret-screen)
   - Cycle scrollable ads: Always Disabled
   - Cycle home screen ad banner server: Demo 3 (or Staging 2)
   - Restart TV (Settings -> System -> Power -> System restart)

3. Settings -> Privacy -> Advertising
   Turn off Personalized ads and restrict sensitive ad categories.

4. Router DNS update & ad blocking
   Load blocklist/roku-update-blocklist.txt (Pi-hole / router DNS) or
   blocklist/adguard-roku-updates.txt (AdGuard Home / NextDNS).
   Redirect outbound UDP/TCP port 53 to your local DNS server and block
   outbound DoH/DoT (Roku hardcodes 8.8.8.8 / 8.8.4.4).

Full guide: docs/STOCK-DEBLOAT.md
`.trim();

const KEY_LEGEND = `
Interactive Key Legend
----------------------
  Arrow keys        Up / Down / Left / Right
  Enter             Select
  Backspace / Esc   Back
  h                 Home
  s                 Open Secret Screen 2 (Home x5, Up, Right, Down, Left, Up)
  c                 Print the 4-step Stock Roku Hide Checklist
  q / Ctrl-C        Quit cleanly and restore terminal state
`.trim();

function printHelp() {
  console.log(`Usage:
  ROKU_IP=<TV_IP> node tools/debloat-assist.mjs [options]
  node tools/debloat-assist.mjs --ip <TV_IP> [options]

Options:
  --ip <ip>           Target Roku TV IPv4 address (or set ROKU_IP env var).
                      Must be a private or loopback IPv4 address:
                      10.x.x.x, 172.16-31.x.x, 192.168.x.x, or 127.x.x.x.
  --port <port>       ECP HTTP port (default: ${DEFAULT_PORT}).
  --dry-run           Print planned ECP POST commands without sending requests.
  --home              One-shot: send POST /keypress/Home and exit.
  --secret-screen     One-shot: send Secret Screen 2 macro with ${MACRO_SPACING_MS}ms spacing
                      (Home x5, Up, Right, Down, Left, Up) and exit.
  -h, --help          Show this help message and exit.

Environment:
  ROKU_IP             Default target Roku TV IPv4 address when --ip is omitted.

When no one-shot flag (--home or --secret-screen) is given, the script opens
an interactive raw-mode TTY remote forwarder so you can keep your eyes on the TV.

${KEY_LEGEND}

Examples:
  node tools/debloat-assist.mjs --ip 192.168.1.50 --dry-run --secret-screen
  ROKU_IP=192.168.1.50 node tools/debloat-assist.mjs --home
  ROKU_IP=192.168.1.50 node tools/debloat-assist.mjs`);
}

function parseArgs(argv) {
  const opts = {
    ip: process.env.ROKU_IP ? process.env.ROKU_IP.trim() : "",
    port: DEFAULT_PORT,
    dryRun: false,
    home: false,
    secretScreen: false,
    help: false,
  };

  const readValue = (args, index, flag) => {
    const next = args[index + 1];
    if (next === undefined || next.startsWith("-")) {
      throw new Error(`Missing value for ${flag}.`);
    }
    return next.trim();
  };

  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--help" || arg === "-h") {
      opts.help = true;
    } else if (arg === "--dry-run") {
      opts.dryRun = true;
    } else if (arg === "--home") {
      opts.home = true;
    } else if (arg === "--secret-screen") {
      opts.secretScreen = true;
    } else if (arg === "--ip") {
      opts.ip = readValue(argv, i, "--ip");
      i += 1;
    } else if (arg.startsWith("--ip=")) {
      opts.ip = arg.slice("--ip=".length).trim();
    } else if (arg === "--port") {
      opts.port = parsePort(readValue(argv, i, "--port"));
      i += 1;
    } else if (arg.startsWith("--port=")) {
      opts.port = parsePort(arg.slice("--port=".length).trim());
    } else {
      throw new Error(`Unknown argument: ${arg}. Use --help for usage.`);
    }
  }

  if (opts.home && opts.secretScreen) {
    throw new Error("Choose only one of --home or --secret-screen per invocation.");
  }

  return opts;
}

function parsePort(raw) {
  if (!/^\d+$/.test(raw)) {
    throw new Error(`Invalid port "${raw}". Expected an integer from 1 to 65535.`);
  }
  const port = Number(raw);
  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    throw new Error(`Invalid port "${raw}". Expected an integer from 1 to 65535.`);
  }
  return port;
}

function isPrivateOrLoopbackIPv4(ip) {
  if (typeof ip !== "string" || !/^\d{1,3}(\.\d{1,3}){3}$/.test(ip)) {
    return false;
  }
  const parts = ip.split(".");
  const octets = [];
  for (const part of parts) {
    if (part.length > 1 && part.startsWith("0")) {
      return false;
    }
    const n = Number(part);
    if (!Number.isInteger(n) || n < 0 || n > 255) {
      return false;
    }
    octets.push(n);
  }

  const [a, b] = octets;
  if (a === 10) return true;
  if (a === 172 && b >= 16 && b <= 31) return true;
  if (a === 192 && b === 168) return true;
  if (a === 127) return true;
  return false;
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function formatKeypressUrl(ip, port, key) {
  return `http://${ip}:${port}/keypress/${encodeURIComponent(key)}`;
}

function sendKeypress({ ip, port, key, dryRun }) {
  const url = formatKeypressUrl(ip, port, key);
  if (dryRun) {
    console.log(`[dry-run] POST ${url}`);
    return Promise.resolve();
  }

  return new Promise((resolve, reject) => {
    const req = http.request(
      {
        hostname: ip,
        port,
        path: `/keypress/${encodeURIComponent(key)}`,
        method: "POST",
        headers: { "Content-Length": 0 },
        timeout: REQUEST_TIMEOUT_MS,
      },
      (res) => {
        res.resume();
        res.on("end", () => {
          const code = res.statusCode ?? 0;
          if (code >= 200 && code < 300) {
            resolve();
          } else {
            reject(new Error(`ECP POST ${url} failed with HTTP ${code}`));
          }
        });
      }
    );

    req.on("timeout", () => {
      req.destroy(new Error(`ECP POST ${url} timed out after ${REQUEST_TIMEOUT_MS}ms`));
    });
    req.on("error", (err) => {
      reject(new Error(`ECP POST ${url} failed: ${err.message}`));
    });
    req.end();
  });
}

async function runSecretScreenMacro({ ip, port, dryRun, isCancelled = () => false }) {
  const modeLabel = dryRun ? "[dry-run] " : "";
  console.log(
    `${modeLabel}Secret Screen 2 macro (${SECRET_SCREEN_2_SEQUENCE.length} keys, ${MACRO_SPACING_MS}ms spacing):`
  );
  for (let i = 0; i < SECRET_SCREEN_2_SEQUENCE.length; i += 1) {
    if (isCancelled()) {
      console.log("Secret Screen 2 macro cancelled.");
      return;
    }
    const key = SECRET_SCREEN_2_SEQUENCE[i];
    if (dryRun) {
      console.log(
        `[dry-run] POST ${formatKeypressUrl(ip, port, key)}  (${i + 1}/${SECRET_SCREEN_2_SEQUENCE.length}, +${i * MACRO_SPACING_MS}ms)`
      );
    } else {
      await sendKeypress({ ip, port, key, dryRun: false });
      console.log(`  sent ${key} (${i + 1}/${SECRET_SCREEN_2_SEQUENCE.length})`);
      if (i < SECRET_SCREEN_2_SEQUENCE.length - 1) {
        await sleep(MACRO_SPACING_MS);
      }
    }
  }
}

function runInteractive({ ip, port, dryRun }) {
  if (!process.stdin.isTTY) {
    console.error(
      "Interactive mode requires a TTY terminal. Use --home, --secret-screen, --dry-run, or --help instead."
    );
    process.exitCode = 1;
    return;
  }

  const stdin = process.stdin;
  const wasRaw = Boolean(stdin.isRaw);
  let closed = false;
  let busy = false;
  let escTimer = null;

  const restoreTerminal = () => {
    if (escTimer !== null) {
      clearTimeout(escTimer);
      escTimer = null;
    }
    if (stdin.isTTY && typeof stdin.setRawMode === "function") {
      try {
        stdin.setRawMode(wasRaw);
      } catch {
        // Ignore restore errors during shutdown.
      }
    }
    stdin.pause();
  };

  const cleanupAndExit = (code = 0) => {
    if (closed) return;
    closed = true;
    restoreTerminal();
    process.off("SIGINT", onSigint);
    process.off("SIGTERM", onSigterm);
    process.off("exit", restoreTerminal);
    console.log("\nDisconnected cleanly. Terminal restored.");
    process.exit(code);
  };

  const onSigint = () => cleanupAndExit(0);
  const onSigterm = () => cleanupAndExit(0);

  process.on("SIGINT", onSigint);
  process.on("SIGTERM", onSigterm);
  process.on("exit", restoreTerminal);

  const dispatchKey = async (key) => {
    if (closed || busy) return;
    busy = true;
    try {
      await sendKeypress({ ip, port, key, dryRun });
      if (!dryRun) {
        console.log(`  -> ${key}`);
      }
    } catch (err) {
      console.error(`  ! ${err.message}`);
    } finally {
      busy = false;
    }
  };

  const dispatchSecretScreen = async () => {
    if (closed || busy) return;
    busy = true;
    try {
      await runSecretScreenMacro({
        ip,
        port,
        dryRun,
        isCancelled: () => closed,
      });
    } catch (err) {
      console.error(`  ! ${err.message}`);
    } finally {
      busy = false;
    }
  };

  const handleToken = (token) => {
    if (closed) return;

    if (token === "\x03") {
      cleanupAndExit(0);
      return;
    }

    // Arrow keys (CSI: ESC [ A-D, SS3: ESC O A-D)
    if (token === "\x1b[A" || token === "\x1bOA") {
      void dispatchKey("Up");
    } else if (token === "\x1b[B" || token === "\x1bOB") {
      void dispatchKey("Down");
    } else if (token === "\x1b[C" || token === "\x1bOC") {
      void dispatchKey("Right");
    } else if (token === "\x1b[D" || token === "\x1bOD") {
      void dispatchKey("Left");
    } else if (token === "\r" || token === "\n") {
      void dispatchKey("Select");
    } else if (token === "\x7f" || token === "\b" || token === "\x1b") {
      void dispatchKey("Back");
    } else if (token === "h" || token === "H") {
      void dispatchKey("Home");
    } else if (token === "s" || token === "S") {
      void dispatchSecretScreen();
    } else if (token === "c" || token === "C") {
      console.log(`\n${HIDE_CHECKLIST}\n`);
    } else if (token === "q" || token === "Q") {
      cleanupAndExit(0);
    }
  };

  let pendingEsc = false;

  stdin.on("data", (chunk) => {
    const str = chunk.toString("utf8");

    if (pendingEsc) {
      if (escTimer !== null) {
        clearTimeout(escTimer);
        escTimer = null;
      }
      pendingEsc = false;
      const combined = `\x1b${str}`;
      if (
        combined === "\x1b[A" ||
        combined === "\x1b[B" ||
        combined === "\x1b[C" ||
        combined === "\x1b[D" ||
        combined === "\x1bOA" ||
        combined === "\x1bOB" ||
        combined === "\x1bOC" ||
        combined === "\x1bOD"
      ) {
        handleToken(combined);
        return;
      }
      handleToken("\x1b");
      // Fall through to process remaining characters.
    }

    if (str === "\x1b") {
      pendingEsc = true;
      escTimer = setTimeout(() => {
        escTimer = null;
        pendingEsc = false;
        handleToken("\x1b");
      }, ESC_SEQUENCE_WAIT_MS);
      return;
    }

    if (
      str === "\x1b[A" ||
      str === "\x1b[B" ||
      str === "\x1b[C" ||
      str === "\x1b[D" ||
      str === "\x1bOA" ||
      str === "\x1bOB" ||
      str === "\x1bOC" ||
      str === "\x1bOD"
    ) {
      handleToken(str);
      return;
    }

    for (const ch of str) {
      handleToken(ch);
    }
  });

  stdin.setRawMode(true);
  stdin.resume();

  const target = `http://${ip}:${port}`;
  console.log(`Roku Debloat Assist — interactive mode${dryRun ? " (DRY RUN)" : ""}`);
  console.log(`Target: ${target}`);
  console.log("Safety: Keep your eyes on the TV screen; blind Settings automation is disabled.\n");
  console.log(`${KEY_LEGEND}\n`);
  console.log("Ready for keypresses...");
}

async function main() {
  let opts;
  try {
    opts = parseArgs(process.argv.slice(2));
  } catch (err) {
    console.error(`Error: ${err.message}`);
    process.exit(1);
  }

  if (opts.help) {
    printHelp();
    return;
  }

  if (!opts.ip) {
    console.error("Error: Missing Roku TV IP. Set ROKU_IP=<TV_IP> or pass --ip <TV_IP>.");
    process.exit(1);
  }

  if (!isPrivateOrLoopbackIPv4(opts.ip)) {
    console.error(
      `Error: Refusing target "${opts.ip}". Only private or loopback IPv4 addresses are allowed (10.x, 172.16-31.x, 192.168.x, 127.x).`
    );
    process.exit(1);
  }

  if (opts.home) {
    await sendKeypress({ ip: opts.ip, port: opts.port, key: "Home", dryRun: opts.dryRun });
    if (!opts.dryRun) {
      console.log(`Sent Home to http://${opts.ip}:${opts.port}`);
    }
    return;
  }

  if (opts.secretScreen) {
    await runSecretScreenMacro({ ip: opts.ip, port: opts.port, dryRun: opts.dryRun });
    return;
  }

  runInteractive({ ip: opts.ip, port: opts.port, dryRun: opts.dryRun });
}

main().catch((err) => {
  console.error(`Error: ${err.message}`);
  process.exit(1);
});
