# Stock Roku Home Screen Debloat Guide ($0 Hide-Without-Deleting)

This guide reduces clutter, ads, and unsolicited OS updates on a stock Roku TV **without deleting channels or risking a bricked configuration**. Everything here uses built-in Roku settings, Secret Screen 2, and optional router DNS rules.

## Why This Tool Does Not Auto-Click Inside `Settings`

On Roku OS 15.3, developer inspection endpoints such as `/plugin_inspect` screenshots and `/query/app-ui` are restricted to **sideloaded developer channels**. They are unavailable inside Roku's native `Settings` menu and hidden secret screens.

Because a script cannot verify which row is focused, how far a list has scrolled, or whether a firmware update reordered options, **blind keypress automation inside `Settings` or `Secret Screen 2` risks toggling the wrong system setting**.

Use [`tools/debloat-assist.mjs`](../tools/debloat-assist.mjs) instead for safe, eyes-on-TV control:

- One-shot jump to stock Home:
  ```bash
  ROKU_IP=<TV_IP> node tools/debloat-assist.mjs --home
  ```
- One-shot launch of **Secret Screen 2** (preview first with `--dry-run`):
  ```bash
  ROKU_IP=<TV_IP> node tools/debloat-assist.mjs --secret-screen --dry-run
  ROKU_IP=<TV_IP> node tools/debloat-assist.mjs --secret-screen
  ```
- Interactive terminal remote (arrow keys, `Enter`, `Backspace`/`Esc`, `h` Home, `s` Secret Screen 2, `c` checklist, `q`/Ctrl-C quit):
  ```bash
  ROKU_IP=<TV_IP> node tools/debloat-assist.mjs
  ```

> **Note:** The helper enforces private/loopback IPv4 targets only (`10.x`, `172.16-31.x`, `192.168.x`, `127.x`) and makes no network requests when `--dry-run` is passed.

---

## $0 Hide-Without-Deleting Checklist

### 1. Hide extra Home screen items (`Settings → Home screen`)

Open **Settings → Home screen** on the TV and hide the built-in promotional shelves and shortcuts you do not use:

- **What to Watch** → Hide
- **Featured Free** → Hide
- **Sports** → Hide
- **Live TV** → Hide (skip if you use antenna/OTA Live TV)
- **Recommendation rows** → Hide
- **Shortcuts** → Hide

**Parental Controls fallback:** If a Roku OS build removes or re-enables a Home screen visibility toggle, check **Settings → Parental controls** as a fallback to restrict unwanted content categories.

**Optional layout tweak:** Under **Settings → Home screen → Tile size**, select **Large** to reduce visual density and push extra grid rows further down the screen.

### 2. Disable scrollable ads and swap the banner server (Secret Screen 2)

Open **Secret Screen 2** using your remote:

```text
Home × 5, Up, Right, Down, Left, Up
```

Or launch it via ECP:

```bash
ROKU_IP=<TV_IP> npm run debloat -- --secret-screen
```

*(If your `package.json` does not define a `debloat` script, run `ROKU_IP=<TV_IP> node tools/debloat-assist.mjs --secret-screen` directly.)*

Inside **Secret Screen 2**, look at the TV carefully and change only these items:

1. **Cycle scrollable ads:** set to **`Always Disabled`**.
2. **Cycle home screen ad banner server:** set to **`Demo 3`** (or **`Staging 2`** if `Demo 3` still serves banners on your build).
3. **Restart the TV** (**Settings → System → Power → System restart**) so the updated ad settings take effect.

These settings are non-destructive and reversible by cycling them back and restarting again. Exact labels and behavior can vary slightly across Roku OS builds.

### 3. Restrict ad tracking (`Settings → Privacy → Advertising`)

Open **Settings → Privacy → Advertising**:

- Turn **off** **Personalized ads** (limit ad tracking).
- Review and restrict any **sensitive ad categories** listed on your TV model/OS version.

### 4. Block Roku OS updates & optional ad domains at your router / DNS

Use the blocklists in this repository:

- Pi-hole / router hosts-style list: [`../blocklist/roku-update-blocklist.txt`](../blocklist/roku-update-blocklist.txt)
- AdGuard Home / NextDNS custom filter rules: [`../blocklist/adguard-roku-updates.txt`](../blocklist/adguard-roku-updates.txt)

**Required router rules (DNS blocklist alone is not enough):**

Roku devices hardcode public DNS servers (`8.8.8.8` / `8.8.4.4`) and may fall back to encrypted DNS. On your router or firewall, pair the blocklist with:

1. A **NAT redirect rule** forcing all outbound **UDP and TCP port `53`** traffic from the TV's static LAN IP to your Pi-hole / AdGuard Home / local DNS server.
2. Firewall rules **blocking outbound DoH/DoT** to common public resolvers (such as `8.8.8.8`, `8.8.4.4`, `1.1.1.1`, and `1.0.0.1`).

Start with **Tier 1** (OTA firmware/update domains). Manual *Check now* update checks typically report **Error 003** once blocked. **Tier 2** telemetry/ad entries in those files are commented out on purpose—uncomment them only if you are ready to test your streaming apps, because aggressive blocking can trigger DNS retry storms or break icons, Channel Store, or activation.

---

## Post-Setup Security Hygiene

- **ECP port `:8060` is LAN-only by default:** Do not port-forward TCP port `8060` (or the Developer Mode installer port) on your router. Keep ECP strictly on your trusted local network.
- **Tighten ECP network access when finished:** Once you no longer need `debloat-assist.mjs`, deployment scripts, or local LAN companion tools, go to **Settings → System → Advanced system settings → Control by mobile apps → Network access** and switch it back to **`Default`** (or **`Disabled`**).
- **Do NOT disable Developer Mode if you keep sideloaded channels:** Turning off **Developer Mode** on a Roku TV **deletes sideloaded apps**, including any custom Side Launcher channel you installed. Keep Developer Mode enabled while you want sideloaded channels to remain on the TV.
