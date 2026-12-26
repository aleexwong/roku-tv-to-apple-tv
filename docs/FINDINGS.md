# Engineering Findings — TCL 5-Series S535 (`A118X`, Roku OS `15.3.4`)

Detailed technical notes, measurements, and BrightScript/SceneGraph pitfalls recorded while building and benchmarking this sideloaded launcher on real hardware.

---

## 1. ECP & Roku OS `15.3.4` Self-ECP Block (`HTTP 403`)

- **Device capability observed:** `<ecp-setting-mode>permissive</ecp-setting-mode>`, `<developer-enabled>true</developer-enabled>`, `<software-version>15.3.4</software-version>`, `<ui-resolution>1080p</ui-resolution>`.
- **On-TV self-ECP fails:** Even with *Control by mobile apps → Network access* set to **`Permissive`** and a full TV restart, a sideloaded channel using `roUrlTransfer` against its own local IP or `127.0.0.1:8060` returns **`HTTP 403 Forbidden`** on `/query/apps`, `/launch/*`, and `/keypress/*`.
- **External LAN ECP works:** Requests from another host on the same LAN (`http://<RELAY_HOST> → http://<TV_IP>:8060`) return **`HTTP 200`**.
- **Workaround implemented:** `tools/companion-relay.mjs` runs a zero-dependency Node HTTP proxy on port `8760` (plus a web remote UI). `tools/deploy.sh --relay <HOST:PORT>` passes `?relayHost=...` via `POST /launch/dev` (URL-encoding `:` as `%3A`), which `MainScene.brs` reads from `launchArgs` and persists in `roRegistrySection`.
- **Why this still kills the UX:** Every launch bounces `TV → relay → TV ECP`, exits the sideloaded channel immediately, flashes black, and cold-boots the target app. Pressing **Home** always exits to native Roku Home.

---

## 2. VRAM & Frame-Time Optimization

Measured live on `A118X` (`120 MB` max texture memory pool reported by `r2d2_bitmaps` on port `8080`) and the BrightScript debug console on port `8085`.

| Optimization | Impact |
|---|---|
| Downscale static wallpaper from full `1920×1080` to `960×540` baseline JPEG (hardware bilinear upscale) | Major drop in decoded RGBA texture footprint (`8.29 MB → 2.07 MB`) |
| Replace per-tile `<Animation>` nodes with instant focus state swap in `LauncherTile.xml` | Removed frame hitching across rapid D-pad navigation |
| Set `loadWidth="256"` / `loadHeight="144"` **before** `uri` on `Poster` | Prevents full-res decode spikes |
| Use tiny 9-patch surfaces (`.9.png`), `96×24` tinted ambient glow, and `2×64` shelf fade | Keeps UI chrome textures in kilobytes |
| Add `computeHomeFingerprint()` in `MainScene.brs` | Skips unnecessary `MarkupGrid` rebuilds after ECP sync |
| Drop unused `tvos-ghost-pill.9.png` and remove Home clock/status chrome | Cuts final asset count to 36 files (`494.5 KB` zip) |

### Key Measured Numbers
- **Initial unoptimized UI bitmap VRAM:** `36.62 MB`
- **Optimized live UI bitmap VRAM (`r2d2_bitmaps`, latest plugin tag only):** **`3.64 MB`** *(21 UI bitmaps, plus `7.97 MB` splash screen held by Roku shell)*
- **Static package validation budget:** `4.65 MB < 5.60 MB` max budget (`tests/validate.py`)
- **Initial launch (`AppLaunchComplete`):** `453 ms`
- **Optimized launch (`AppLaunchComplete`):** **`313 ms`** (`204 ms` render) in Pass 3; **`373 ms`** (`269 ms` render) on Pass 4 initial deploy (`650 ms` on a warm re-launch burst)
- **BrightScript compile time:** `28–44 ms`

---

## 3. BrightScript & SceneGraph Pitfalls Hit

1. **`tab` is a reserved BrightScript keyword (`compile error &h02`):**
   Using `tab` as a loop or local variable fails compilation. Rename to `navTab` (enforced by regex check in `tests/validate.py`).
2. **`MarkupList` default `wrapDividerHeight` clips the bottom row:**
   When wrapping `MarkupList` in a clipped `Group` (`clippingRect`), set both `wrapDividerHeight="0"` and `wrapDividerBitmapUri="pkg:/images/transparent.png"` so invisible default dividers don't push the final row past the clip bounds.
3. **`Poster` `loadWidth`/`loadHeight` ordering:**
   Declare `loadWidth`, `loadHeight`, and `loadDisplayMode` *before* `uri` so SceneGraph sizes the decode buffer before loading the bitmap.
4. **Non-progressive baseline JPEGs & valid `.9.png` borders:**
   Progressive JPEGs fail or misrender on Roku. Always save JPEGs with `progressive=False` and keep 1px pure-black stretch markers with transparent corners on `.9.png` files (checked by `tests/validate.py`).
5. **Transient `HTTP 404` on `/launch/dev` immediately after `/plugin_install`:**
   Roku replaces the running dev bundle asynchronously. Adding `sleep 1` before `POST /launch/dev?relayHost=...` (and encoding `:` → `%3A`) eliminates transient `404` errors in `tools/deploy.sh`.
6. **`r2d2_bitmaps` caches prior sideload tags:**
   Across repeated sideloads, port `8080` lists textures from older plugin hashes in an MRU cache. Always filter to the single newest plugin tag when measuring live VRAM usage.
7. **System UI & Secret Screens block inspection:**
   `/query/app-ui` and `/plugin_inspect` screenshots only work on sideloaded developer channels. Native Roku Home and Settings menus block remote inspection, so never automate blind keypresses into system menus.
8. **HTTP Digest auth in embedded browsers:**
   Roku's installer web UI returns a `401` HTTP Digest challenge that renders blank in some embedded preview browsers. Use `curl --digest -u "rokudev:<pass>"` (`tools/deploy.sh`) or a normal system browser.
9. **Node `http.request(urlString)` normalizes traversal paths client-side:**
   When writing path-traversal tests (`tests/relay.test.mjs`), pass `{ hostname, port, path: "/ecp/launch/../secret", method: "POST" }` rather than a URL string so Node doesn't normalize `..` before hitting the server.
10. **Framing 4:3 Roku icons into 16:9 squircles (when using `ROKU_ICON_SOURCE` locally):**
    If you optionally pull your own TV's icons locally, Roku embeds an outer border/shadow ring around 4:3 icons. Trim ~5.5% horizontally / ~4.5% vertically and over-fill sampled edge colors inward past the feather zone so no vertical pinstripe seams appear.

---

## 4. Developer Mode & OTA Software Update Prevention

- **First-time Developer Mode activation** requires internet access once to accept Roku's SDK license agreement.
- **Disabling Developer Mode deletes the sideloaded channel.** There is no way to install a sideloaded app and then turn Developer Mode off while keeping it.
- **No OS setting or Secret Menu toggle disables automatic OS updates.** The only reliable ways to prevent future updates are:
  1. **DNS blocking + mandatory NAT port `53` redirect + DoH/DoT block:** Roku ignores DHCP DNS and queries hardcoded Google DNS (`8.8.8.8` / `8.8.4.4`). Pair [`blocklist/roku-update-blocklist.txt`](../blocklist/roku-update-blocklist.txt) or [`blocklist/adguard-roku-updates.txt`](../blocklist/adguard-roku-updates.txt) with a router NAT redirect forcing all outbound `TCP/UDP 53` from the TV's static IP to your local DNS server, plus blocking `TCP/UDP 443, 853` to known public resolvers. Manual update checks will report **`Error 003`**.
  2. **Router WAN block (LAN-only):** Block outbound WAN traffic from the TV's IP/MAC while keeping LAN open (sideloading, LAN ECP, and local streaming still work).
  3. **Air-gap / offline panel:** Disconnect Wi-Fi/Ethernet and use an external HDMI 1 streaming box with `Power on → HDMI 1` and HDMI-CEC enabled.
- **Stock Roku ad reduction caveat:** Secret Screen 2 (`Home × 5, Up, Right, Down, Left, Up`) lets you set *Cycle scrollable ads* to `Always Disabled` and switch the ad banner server to `Demo 3` (or `Staging 2`), while `Settings → Home screen` hides sidebar items. Roku occasionally changes menu labels across firmware updates.
