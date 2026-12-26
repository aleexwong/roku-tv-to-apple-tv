# Roku Side Launcher — TCL 5-Series S535

![Platform](https://img.shields.io/badge/tested%20on-Roku%20OS%2015.3.4-6f2da8)
![Dependencies](https://img.shields.io/badge/npm%20dependencies-zero-1f883d)
![License](https://img.shields.io/badge/license-MIT-blue)
![Status](https://img.shields.io/badge/status-archived%20experiment-orange)

An open-source Apple TV-inspired **sideloaded Roku SceneGraph launcher**, **zero-dependency Companion Relay**, **SSDP discovery CLI**, **4×-supersampled asset generator**, **validation suite**, and **DNS update blocklists** built and benchmarked on a **TCL 5-Series S535** (`A118X`, **Roku OS `15.3.4`**).

> **Honest Reality Check:**
> "I oversold what a sideloaded BrightScript app on Roku OS 15.3 can actually look and feel like — it’s lipstick on a locked-down OS and isn’t worth using."

This repository is published as an honest engineering reference and toolkit — **not** recommended as a daily-driver replacement for Roku's native Home screen.

---

## Should You Install This?

| Use Case | Recommendation |
|---|---|
| You want a fast, real **Apple TV-like home screen** on a TCL S535 | **No.** Buy an Apple TV 4K or Google TV box (see [Better Alternatives](#better-alternatives)). |
| You want the **Home button** to return to this launcher | **No.** Roku hardwires Home in firmware; exiting any app dumps you back to stock Roku Home. |
| You don't want to run a **Mac / PC / Pi relay** on your LAN | **No.** Roku OS `15.3.4` returns `HTTP 403` when a channel tries to call self-ECP (`:8060`). |
| You want to **hide clutter & reduce ads** on stock Roku for **$0** | **Skip the launcher** and use the [Stock Roku De-Bloat Checklist](#better-alternatives) + [`blocklist/`](blocklist/). |
| You want a **zero-dependency Roku SceneGraph / ECP reference** or **DNS update blocklist** | **Yes.** All BrightScript Task patterns, VRAM optimizations, tests, and blocklists work cleanly. |
| You want a **mobile/desktop web remote** for a Roku TV on your LAN | **Yes.** `npm run relay` runs standalone without sideloading the channel. |

---

## Screenshots

Generated with the repo's **built-in 4×-supersampled procedural icons** (no scraped logo files, no personal device info; some icons are code-drawn versions of third-party marks such as Netflix and YouTube). On a real TV, Roku OS provides no public "Up Next" or full-bleed Top Shelf artwork API, so the upper half remains static metadata + ambient glow rather than rich tvOS artwork. *(Drawer previews show 5 apps toggled ON as an example; code defaults to 3 ON: `HDMI 1`, `YouTube`, and `Netflix` plus `Settings`.)*

| Home Screen (6-Column Frosted Dock) | Settings Drawer (`*` / Options) | Home Apps Visibility Toggles |
|---|---|---|
| ![Home Screen](docs/screenshots/home-screen.png) | ![Settings Drawer](docs/screenshots/settings-drawer.png) | ![Home Apps Toggle](docs/screenshots/home-apps-toggle.png) |

---

## Hard Platform Limitations (Roku OS 15.3.4)

No amount of BrightScript or SceneGraph polish can bypass these platform locks:

1. **Firmware-hardwired Home button** — Exiting YouTube, Netflix, or any channel always returns to Roku's native Home screen, never to a sideloaded app.
2. **No native app-launch API** — BrightScript cannot launch other installed channels directly.
3. **Self-ECP blocked (`HTTP 403`)** — Even with *Control by mobile apps* set to `Permissive`, `roUrlTransfer` calling the TV's own port `8060` returns `HTTP 403` on Roku OS `15.3.4`. Launching apps from inside the channel requires an external LAN relay (`tools/companion-relay.mjs`).
4. **Double cold-boot on every launch** — Clicking YouTube bounces `TV → LAN relay → TV ECP`, terminates the launcher, flashes black, and cold-boots the exact same built-in YouTube app on the TV's budget SoC.
5. **No default-launcher or power-on channel option** — Power-on settings only allow Roku Home or hardware HDMI/AV inputs.
6. **Developer Mode cannot be disabled afterward** — Turning Developer Mode off immediately deletes the sideloaded channel.
7. **Severe UI ceiling** — Generic Roku system fonts, no GPU blur or parallax shaders, static low-res channel icons, and no Top Shelf artwork/Up Next API.

---

## Measured Findings Summary

Full benchmarks, debug commands, and BrightScript pitfalls live in **[`docs/FINDINGS.md`](docs/FINDINGS.md)**.

| Metric / Behavior | Before | After | Source |
|---|---|---|---|
| **UI Bitmap VRAM** | `36.62 MB` | **`3.64 MB`** *(21 UI bitmaps)* | `r2d2_bitmaps` (port `8080`) |
| **App Launch (`AppLaunchComplete`)** | `453 ms` | **`313–373 ms`** *(compile `28–44 ms`)* | Debug console (port `8085`) |
| **Static Package Size** | — | **`494.5 KB`** *(49 files, `4.65 MB` runtime UI RGBA)* | `tools/build.py` + `tests/validate.py` |
| **On-TV Self-ECP (`:8060`)** | `HTTP 403` | `HTTP 403` *(even in `permissive` mode)* | `EcpTask.brs` live test |
| **External LAN ECP (`host → TV:8060`)** | `HTTP 200` | **`HTTP 200`** *(15 channels/inputs synced)* | `companion-relay.mjs` |
| **Automatic OS Update Toggle** | None | None *(requires DNS + NAT `:53` redirect or WAN block)* | Router testing & Roku OS 15.3.4 |

---

## Better Alternatives

### Option 1 — Apple TV 4K on HDMI 1 *(the only real 1:1 tvOS experience)*
- Connect an Apple TV 4K to **HDMI 1**.
- Set TCL **Settings → System → Power → Power on → HDMI 1** and enable **HDMI-CEC**.
- **Disconnect the TCL TV from Wi-Fi completely.** Zero Roku UI, zero ads, zero forced OS updates, fast native apps.

### Option 2 — Google TV / onn. 4K + Projectivy Launcher on HDMI 1
- Unlike Roku OS, Android/Google TV lets you remap the Home button and boot directly into an ad-free, customizable launcher while keeping the TCL panel offline.

### Option 3 — `$0` Stock Roku De-Bloat *(Hide Without Deleting)*
Full step-by-step guide and security hygiene notes: **[`docs/STOCK-DEBLOAT.md`](docs/STOCK-DEBLOAT.md)**.

1. **`Settings → Home screen`** — set unwanted sidebar/row items to **Hide** (*What to Watch*, *Featured Free*, *Sports*, *Live TV*, *Recommendation rows*, *Shortcuts*). Optional: set **Tile size → Large**. *(If **Featured Free** lacks a toggle there, check **`Settings → Parental controls → Home screen`**.)*
2. **Secret Screen 2** — from Home, press **`Home × 5, Up, Right, Down, Left, Up`** (or run `ROKU_IP=<TV_IP> npm run debloat -- --secret-screen` while watching the TV), then set:
   - **Cycle scrollable ads** → **`Always Disabled`**
   - **Cycle home screen ad banner server** → **`Demo 3`** *(or **`Staging 2`**)*
   - Press **Home**, then restart (**`Settings → System → Power → System restart`**).
3. **`Settings → Privacy → Advertising`** — turn off **Personalized ads**.
4. **Block OTA updates on your router** (no Roku setting exists):
   - Pi-hole / router DNS + regex: [`blocklist/roku-update-blocklist.txt`](blocklist/roku-update-blocklist.txt)
   - AdGuard Home / NextDNS: [`blocklist/adguard-roku-updates.txt`](blocklist/adguard-roku-updates.txt)
   - **Required:** Roku ignores DHCP DNS and queries hardcoded Google DNS (`8.8.8.8` / `8.8.4.4`) with possible DoH fallback. Add a router **NAT port `53` redirect** from the TV's static IP to your local DNS server and block outbound DoH/DoT (`TCP/UDP 443, 853`) to public resolvers.

*(Optional interactive remote helper while following the checklist on your TV: `ROKU_IP=<TV_IP> npm run debloat`.)*

---

## Repository Structure

```text
channel/
  manifest                   # Roku FHD channel manifest (images generated locally)
  source/
    main.brs                 # Entry point, roDeviceInfo collection, AppLaunchComplete beacon
    catalog.brs              # TCL S535 input/app catalog, ECP merge, URL normalization
  components/
    MainScene.xml / .brs     # 6-column frosted dock, Top Shelf, Settings drawer, relay auto-config
    LauncherTile.xml / .brs  # Zero-animation tile with explicit loadWidth/loadHeight
    CCRowItem.xml / .brs     # Settings & Home Apps toggle rows
    EcpTask.xml / .brs       # Task-isolated roUrlTransfer client (Direct + Relay modes)
    RegistryTask.xml / .brs  # Task-isolated roRegistrySection persistence
tools/
  build.py                   # 4x-supersampled asset generator, zip packager & doc renderer
  deploy.sh                  # curl --digest sideload script with optional --relay auto-launch
  discover.mjs               # Zero-dep SSDP discovery CLI matching TCL S535 / A118X
  debloat-assist.mjs         # Zero-dep Secret Screen 2 & interactive stock Roku remote helper
  companion-relay.mjs        # Zero-dep LAN ECP proxy + mobile/desktop web remote
blocklist/
  roku-update-blocklist.txt  # Pi-hole / router DNS hosts + regex rules
  adguard-roku-updates.txt   # AdGuard Home / NextDNS custom filter rules
tests/
  validate.py                # Manifest, assets, 9-patch, VRAM, XML/IDs, keyword & zip checks
  relay.test.mjs             # Node integration tests against a mock Roku ECP server
docs/
  FINDINGS.md                # Full technical notes, VRAM breakdown & BrightScript pitfalls
  STOCK-DEBLOAT.md           # $0 hide-without-deleting checklist & post-setup security hygiene
  screenshots/               # Anonymized procedural-icon UI previews
```

---

## Architecture & Remote Navigation

- **Zero external npm dependencies:** Python 3 + Pillow for asset generation/packaging; pure Node.js built-ins for SSDP discovery, the LAN relay, and tests.
- **Task-thread isolation:** All `roUrlTransfer` calls run in `EcpTask.brs`; all `roRegistrySection` reads/writes run in `RegistryTask.brs`.
- **Performance choices:** Zero `<Animation>` nodes in `LauncherTile.xml`, `loadWidth`/`loadHeight` declared before `uri`, `960×540` baseline non-progressive backdrop JPEG, and `computeHomeFingerprint()` to skip redundant grid rebuilds.
- **Opt-in Home screen:** Defaults to `HDMI 1`, `YouTube`, and `Netflix` plus the `Settings` tile; toggle any input or installed app under **Settings → Home Screen Apps**.

| Remote Button | Action |
|---|---|
| **OK** | Launch focused input/app or activate selected row |
| **`*` (Options)** | Open or close the **Settings** slide-over drawer |
| **Back** | Return to root **Settings** view or close the drawer |
| **Left** *(at root **Settings**)* | Close the drawer |
| **Play / Replay** | Re-query installed channels & inputs live over ECP |

---

## Build, Validate, Discover & Deploy

```bash
# 1. Build assets & package zip (uses built-in procedural icons)
npm run build
# Optional: pull & frame icons locally from your own TV (never committed; channel/images/ is gitignored)
# ROKU_ICON_SOURCE=<TV_IP> npm run build
# Optional: regenerate docs/screenshots/*.png
# RENDER_DOCS=1 npm run build

# 2. Run static validator + mock-ECP relay integration tests
npm run validate
npm run test:relay
# Or all three:
npm test

# 3. Discover TV IP on your LAN
npm run discover

# 4. Run optional Companion Relay (required on Roku OS 15.3.4 for launching apps)
ROKU_IP=<TV_IP> npm run relay

# 5. Optional: trigger Secret Screen 2 or interactive remote while looking at your TV
ROKU_IP=<TV_IP> npm run debloat -- --secret-screen
ROKU_IP=<TV_IP> npm run debloat

# 6. Sideload & launch with relay auto-configuration
ROKU_IP=<TV_IP> ROKU_PASS=<DEV_PASS> RELAY_HOST=<RELAY_HOST>:8760 npm run deploy
```

> **Security Note:** `companion-relay.mjs` binds `0.0.0.0:8760` with no authentication for easy TV/phone access, so any device on your network can control the TV through it. It rejects cross-site browser requests (`Origin` check) and unknown host names (`Host` check), so open it by IP address, single-word host name, or `*.local` name. Run it **only on a trusted LAN**, never port-forward `:8060` or `:8760`, and pass `BIND_HOST=<LAN_IP>` (or `--host <LAN_IP>`) if you want to restrict binding. When finished experimenting, tighten **Control by mobile apps → Network access** back to `Default` or `Disabled`.

*(Developer Mode combo on the TV: **Home × 3, Up × 2, Right, Left, Right, Left, Right**. Set **Settings → System → Advanced system settings → Control by mobile apps → Network access → `Permissive`** and restart the TV.)*

---

## License & Trademarks

- Code and documentation are licensed under the [MIT License](LICENSE).
- Generated zips (`dist/`) and image assets (`channel/images/`) are gitignored, and no official logo files are included. `tools/build.py` draws lookalike icons for some brands (such as Netflix and YouTube), and these appear in `docs/screenshots/`.
- Roku, TCL, Apple TV, Netflix, YouTube, and other referenced names belong to their respective owners and are used solely for identification. This project is not affiliated with or endorsed by them.
