#!/usr/bin/env python3
"""Studio-grade 4x-supersampled Apple TV (tvOS 18) asset generator & Roku packager."""

from __future__ import annotations

import io
import math
import os
from pathlib import Path
import urllib.request
import zipfile

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
CHANNEL_DIR = ROOT / "channel"
IMAGES_DIR = CHANNEL_DIR / "images"
DIST_DIR = ROOT / "dist"
ZIP_PATH = DIST_DIR / "roku-side-launcher-tcl535.zip"
PREVIEW_PATH = Path(os.environ.get("PREVIEW_PATH", str(DIST_DIR / "tvos-home-preview.png")))

BLACK_OPAQUE = (0, 0, 0, 255)
WHITE = (255, 255, 255)

FONT_REGULAR = [
    "/System/Library/Fonts/SFNS.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial.ttf",
]

FONT_BOLD = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/SFNS.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/Library/Fonts/Arial.ttf",
]


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = FONT_BOLD if bold else FONT_REGULAR
    for path in candidates:
        if os.path.exists(path):
            try:
                f = ImageFont.truetype(path, size=size)
                if path.endswith("SFNS.ttf") and bold and hasattr(f, "set_variation_by_name"):
                    try:
                        f.set_variation_by_name("Bold")
                    except Exception:
                        pass
                return f
            except OSError:
                continue
    return ImageFont.load_default()


def clean_images_dir() -> None:
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    for item in IMAGES_DIR.iterdir():
        if item.is_file():
            item.unlink()


def gradient_rect(
    width: int,
    height: int,
    c_tl: tuple[int, int, int],
    c_br: tuple[int, int, int],
    vertical_only: bool = False,
) -> Image.Image:
    gw, gh = (1, 64) if vertical_only else (48, 48)
    small = Image.new("RGB", (gw, gh))
    px = small.load()
    denom = max(1, (gw - 1) + (gh - 1))
    for y in range(gh):
        for x in range(gw):
            t = (y / max(1, gh - 1)) if vertical_only else ((x + y) / denom)
            px[x, y] = (
                int(c_tl[0] + (c_br[0] - c_tl[0]) * t),
                int(c_tl[1] + (c_br[1] - c_tl[1]) * t),
                int(c_tl[2] + (c_br[2] - c_tl[2]) * t),
            )
    return small.resize((width, height), resample=Image.Resampling.BILINEAR)


def add_glow(
    img: Image.Image,
    center: tuple[int, int],
    rx: int,
    ry: int,
    color: tuple[int, int, int],
    alpha: int,
    blur: int,
) -> None:
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = center
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(color[0], color[1], color[2], alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(radius=blur))
    img.alpha_composite(layer)


def rounded_mask(width: int, height: int, radius: int) -> Image.Image:
    m = Image.new("L", (width, height), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, width - 1, height - 1), radius=radius, fill=255)
    return m


def make_nine_patch(
    inner: Image.Image,
    stretch_x: tuple[int, int],
    stretch_y: tuple[int, int],
    out_path: Path,
) -> None:
    iw, ih = inner.size
    canvas = Image.new("RGBA", (iw + 2, ih + 2), (0, 0, 0, 0))
    canvas.paste(inner, (1, 1))
    px = canvas.load()
    sx0, sx1 = stretch_x
    sy0, sy1 = stretch_y
    for x in range(sx0, sx1 + 1):
        px[x + 1, 0] = BLACK_OPAQUE
        px[x + 1, ih + 1] = BLACK_OPAQUE
    for y in range(sy0, sy1 + 1):
        px[0, y + 1] = BLACK_OPAQUE
        px[iw + 1, y + 1] = BLACK_OPAQUE
    canvas.save(out_path, format="PNG", optimize=True)


def center_text(
    draw: ImageDraw.ImageDraw,
    w: int,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: tuple[int, ...],
) -> None:
    bb = draw.textbbox((0, 0), text, font=font)
    tw = bb[2] - bb[0]
    draw.text(((w - tw) // 2 - bb[0], y - bb[1]), text, font=font, fill=fill)


def build_supersampled_icon(
    filename: str,
    c_tl: tuple[int, int, int],
    c_br: tuple[int, int, int],
    drawer,
    light_sheen: bool = True,
    edge_alpha: int = 58,
) -> Image.Image:
    """Render icon at 1024x576 (4x supersampled) and downsample via LANCZOS to 256x144."""
    sw, sh = 1024, 576
    card = gradient_rect(sw, sh, c_tl, c_br).convert("RGBA")
    drawer(card, sw, sh)

    if light_sheen:
        sheen = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sheen)
        # Subtle Apple TV upper glass sheen band
        sd.polygon([(0, 0), (sw, 0), (sw, 180), (0, 310)], fill=(255, 255, 255, 16))
        sheen = sheen.filter(ImageFilter.GaussianBlur(radius=36))
        card.alpha_composite(sheen)

    # Subtle 1px-scaled glass edge highlight
    edge = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    ImageDraw.Draw(edge).rounded_rectangle(
        (2, 2, sw - 3, sh - 3),
        radius=94,
        outline=(255, 255, 255, edge_alpha),
        width=6,
    )
    card.alpha_composite(edge)

    masked = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    masked.paste(card, (0, 0), mask=rounded_mask(sw, sh, 96))

    final = masked.resize((256, 144), resample=Image.Resampling.LANCZOS)
    final.save(IMAGES_DIR / filename, format="PNG", optimize=True)
    return final


def frame_official_rgba(raw: Image.Image, crop_fit: bool = False) -> Image.Image:
    """Seamlessly frame an official 4:3 Roku TV icon into a 256x144 16:9 Apple TV squircle."""
    sw, sh = 512, 288
    src = raw.convert("RGBA")
    # If image has transparent borders, flatten onto dark obsidian first
    corners = [src.getpixel((0, 0)), src.getpixel((src.width - 1, 0)), src.getpixel((0, src.height - 1)), src.getpixel((src.width - 1, src.height - 1))]
    if any(c[3] < 220 for c in corners):
        base = Image.new("RGBA", src.size, (14, 16, 22, 255))
        base.alpha_composite(src)
        src = base

    # Trim Roku's outer rounded border/shadow ring so edge extension has ZERO vertical seams
    tx = max(8, int(src.width * 0.055))
    ty = max(6, int(src.height * 0.045))
    src = src.crop((tx, ty, src.width - tx, src.height - ty))

    if crop_fit:
        canvas = ImageOps.fit(src, (sw, sh), method=Image.Resampling.LANCZOS)
    else:
        aspect_w = max(1, round(src.width * sh / src.height))
        if aspect_w >= sw:
            canvas = ImageOps.fit(src, (sw, sh), method=Image.Resampling.LANCZOS)
        else:
            resized = src.resize((aspect_w, sh), resample=Image.Resampling.LANCZOS)
            pad_l = (sw - aspect_w) // 2

            canvas = Image.new("RGBA", (sw, sh), (0, 0, 0, 255))
            rpx = resized.load()
            cpx = canvas.load()
            lx0, lx1 = min(aspect_w - 1, 6), min(aspect_w, 14)
            rx0, rx1 = max(0, aspect_w - 14), max(1, aspect_w - 6)
            for y in range(sh):
                l_samples = [rpx[x, y] for x in range(lx0, max(lx0 + 1, lx1))]
                r_samples = [rpx[x, y] for x in range(rx0, max(rx0 + 1, rx1))]
                lc = tuple(sum(p[ch] for p in l_samples) // len(l_samples) for ch in range(4))
                rc = tuple(sum(p[ch] for p in r_samples) // len(r_samples) for ch in range(4))
                # Over-fill inward by 24px so the 10px edge feather NEVER blends over black
                for x in range(min(sw, pad_l + 24)):
                    cpx[x, y] = lc
                for x in range(max(0, pad_l + aspect_w - 24), sw):
                    cpx[x, y] = rc

            mask = Image.new("L", (aspect_w, sh), 255)
            mpx = mask.load()
            feather = 10
            for i in range(feather):
                val = int(255 * (i + 1) / (feather + 1))
                for y in range(sh):
                    mpx[i, y] = min(mpx[i, y], val)
                    mpx[aspect_w - 1 - i, y] = min(mpx[aspect_w - 1 - i, y], val)
            canvas.paste(resized, (pad_l, 0), mask=mask)

    # Subtle 1px-scaled glass edge highlight
    edge = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    ImageDraw.Draw(edge).rounded_rectangle(
        (1, 1, sw - 2, sh - 2),
        radius=47,
        outline=(255, 255, 255, 58),
        width=3,
    )
    canvas.alpha_composite(edge)

    masked = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    masked.paste(canvas, (0, 0), mask=rounded_mask(sw, sh, 48))
    return masked.resize((256, 144), resample=Image.Resampling.LANCZOS)


def fetch_and_frame_official_icon(
    roku_ip: str,
    app_id: str,
    filename: str,
    crop_fit: bool = False,
) -> Image.Image | None:
    if not roku_ip:
        return None
    url = f"http://{roku_ip}:8060/query/icon/{app_id}"
    try:
        with urllib.request.urlopen(url, timeout=2.5) as resp:
            if resp.status != 200:
                return None
            data = resp.read()
        raw = Image.open(io.BytesIO(data))
        final = frame_official_rgba(raw, crop_fit=crop_fit)
        final.save(IMAGES_DIR / filename, format="PNG", optimize=True)
        return final
    except Exception as exc:
        print(f"  [fallback] Could not fetch official icon for {app_id}: {exc}")
        return None


def overlay_official_icons(icons: dict[str, Image.Image]) -> None:
    roku_ip = os.environ.get("ROKU_ICON_SOURCE", "").strip()
    if not roku_ip:
        print("ROKU_ICON_SOURCE not set — using built-in 4x-supersampled fallback icons.")
        return
    print(f"Pulling official brand logos from http://{roku_ip}:8060/query/icon/<id> ...")
    app_ids = [
        ("12", False),
        ("837", False),
        ("13", False),
        ("551012", False),
        ("278425", False),
        ("229863", False),
        ("22297", False),
        ("151908", False),
        ("609268", False),
        ("773622", False),
    ]
    fetched = 0
    for app_id, crop_fit in app_ids:
        img = fetch_and_frame_official_icon(roku_ip, app_id, f"icon-{app_id}.png", crop_fit=crop_fit)
        if img is not None:
            icons[app_id] = img
            fetched += 1
    print(f"Framed {fetched}/{len(app_ids)} official TV logos into 256x144 16:9 Apple TV squircles.")


def draw_all_icons() -> dict[str, Image.Image]:
    icons: dict[str, Image.Image] = {}

    # 1. Netflix (12) — velvety matte black + geometric crimson N ribbon
    def _netflix(card: Image.Image, w: int, h: int) -> None:
        add_glow(card, (w // 2, int(h * 0.85)), 380, 160, (229, 9, 20), 65, blur=90)
        d = ImageDraw.Draw(card)
        nx0, nx1 = 412, 612
        ny0, ny1 = 104, 472
        bar = 68
        # Subtle drop shadow behind diagonal
        d.rectangle((nx0, ny0, nx0 + bar, ny1), fill=(178, 7, 16, 255))
        d.rectangle((nx1 - bar, ny0, nx1, ny1), fill=(178, 7, 16, 255))
        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).polygon(
            [(nx0 - 10, ny0), (nx0 + bar + 12, ny0), (nx1 + 10, ny1), (nx1 - bar - 12, ny1)],
            fill=(0, 0, 0, 140),
        )
        card.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(radius=14)))
        d = ImageDraw.Draw(card)
        d.polygon([(nx0, ny0), (nx0 + bar, ny0), (nx1, ny1), (nx1 - bar, ny1)], fill=(229, 9, 20, 255))

    icons["12"] = build_supersampled_icon("icon-12.png", (18, 18, 22), (7, 7, 9), _netflix, light_sheen=False, edge_alpha=36)

    # 2. YouTube (837) — crisp white + vivid red rounded play badge
    def _youtube(card: Image.Image, w: int, h: int) -> None:
        d = ImageDraw.Draw(card)
        bx0, by0, bx1, by1 = 296, 140, 728, 436
        d.rounded_rectangle((bx0, by0, bx1, by1), radius=82, fill=(255, 0, 51, 255))
        # Crisp play triangle centered optically
        d.polygon([(466, 222), (594, 288), (466, 354)], fill=WHITE)

    icons["837"] = build_supersampled_icon("icon-837.png", (255, 255, 255), (235, 238, 244), _youtube, light_sheen=False, edge_alpha=120)

    # 3. Prime Video (13) — Prime blue gradient + bold wordmark + curved smile arrow
    def _prime(card: Image.Image, w: int, h: int) -> None:
        add_glow(card, (240, 120), 420, 260, (56, 210, 255), 85, blur=100)
        d = ImageDraw.Draw(card)
        f = load_font(176, bold=True)
        center_text(d, w, 138, "prime", f, WHITE)
        # Signature curved smile arc + subtle arrowhead
        arc_box = (272, 230, 752, 432)
        d.arc(arc_box, start=18, end=162, fill=WHITE, width=22)
        d.polygon([(706, 378), (748, 352), (736, 404)], fill=WHITE)

    icons["13"] = build_supersampled_icon("icon-13.png", (0, 168, 225), (0, 78, 138), _prime)

    # 4. Apple TV (551012) — sleek obsidian metallic + crisp silver-white tv
    def _apple_tv(card: Image.Image, w: int, h: int) -> None:
        add_glow(card, (w // 2, 130), 460, 250, (255, 255, 255), 24, blur=100)
        d = ImageDraw.Draw(card)
        f = load_font(250, bold=True)
        center_text(d, w, 152, "tv", f, (248, 250, 252, 255))

    icons["551012"] = build_supersampled_icon("icon-551012.png", (42, 45, 54), (9, 10, 13), _apple_tv, edge_alpha=68)

    # 5. Crave (278425) — electric cobalt-cyan + bold CRAVE
    def _crave(card: Image.Image, w: int, h: int) -> None:
        add_glow(card, (820, 120), 380, 280, (34, 211, 238), 110, blur=105)
        d = ImageDraw.Draw(card)
        f = load_font(172, bold=True)
        center_text(d, w, 198, "CRAVE", f, WHITE)

    icons["278425"] = build_supersampled_icon("icon-278425.png", (0, 56, 168), (0, 158, 224), _crave)

    # 6. Paramount+ (229863) — night blue + geometric mountain + star arc
    def _paramount(card: Image.Image, w: int, h: int) -> None:
        add_glow(card, (w // 2, 160), 420, 240, (96, 165, 250), 90, blur=100)
        d = ImageDraw.Draw(card)
        # Geometric mountain peak
        d.polygon([(512, 178), (696, 444), (328, 444)], fill=(255, 255, 255, 248))
        d.polygon([(512, 178), (604, 444), (506, 360), (452, 444)], fill=(191, 219, 254, 185))
        # Curved arc of 9 crisp white stars
        cx, cy, r = 512, 344, 228
        for deg in range(192, 349, 19):
            rad = math.radians(deg)
            sx = cx + math.cos(rad) * r
            sy = cy + math.sin(rad) * r
            d.ellipse((sx - 11, sy - 11, sx + 11, sy + 11), fill=WHITE)
        # Subtle plus mark in top-right
        d.rectangle((738, 176, 756, 244), fill=WHITE)
        d.rectangle((712, 200, 782, 218), fill=WHITE)

    icons["229863"] = build_supersampled_icon("icon-229863.png", (0, 82, 204), (0, 26, 77), _paramount)

    # 7. Spotify (22297) — matte charcoal + #1ED760 circle + 3 curved sound waves
    def _spotify(card: Image.Image, w: int, h: int) -> None:
        d = ImageDraw.Draw(card)
        cx, cy, r = w // 2, h // 2, 166
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(30, 215, 96, 255))
        dark = (14, 16, 18, 255)
        for radius, width_px, y_off in [(248, 30, 128), (196, 26, 122), (144, 22, 118)]:
            d.arc((cx - radius, cy - radius + y_off, cx + radius, cy + radius + y_off), start=236, end=306, fill=dark, width=width_px)

    icons["22297"] = build_supersampled_icon("icon-22297.png", (24, 25, 29), (10, 11, 13), _spotify, light_sheen=False, edge_alpha=44)

    # 8. The Roku Channel (151908) — royal violet + bold Roku
    def _roku(card: Image.Image, w: int, h: int) -> None:
        add_glow(card, (280, 140), 400, 240, (192, 132, 252), 75, blur=105)
        d = ImageDraw.Draw(card)
        f = load_font(184, bold=True)
        center_text(d, w, 178, "Roku", f, WHITE)
        sf = load_font(44, bold=True)
        center_text(d, w, 368, "THE CHANNEL", sf, (233, 213, 255, 235))

    icons["151908"] = build_supersampled_icon("icon-151908.png", (108, 45, 199), (56, 14, 126), _roku)

    # 9. TCL Audio (609268) — anodized graphite + crisp equalizer bars
    def _audio(card: Image.Image, w: int, h: int) -> None:
        add_glow(card, (w // 2, h // 2), 360, 180, (56, 189, 248), 55, blur=90)
        d = ImageDraw.Draw(card)
        heights = [96, 196, 286, 224, 148, 260, 182, 92]
        bar_w = 34
        gap = 32
        total_w = len(heights) * bar_w + (len(heights) - 1) * gap
        start_x = (w - total_w) // 2
        for i, bh in enumerate(heights):
            x0 = start_x + i * (bar_w + gap)
            y0 = (h - bh) // 2
            col = (240, 249, 255, 245) if i in (2, 5) else (148, 163, 184, 220)
            d.rounded_rectangle((x0, y0, x0 + bar_w, y0 + bh), radius=17, fill=col)

    icons["609268"] = build_supersampled_icon("icon-609268.png", (42, 47, 56), (17, 20, 26), _audio)

    # 10. Backdrops (773622) — golden-hour alpine dusk
    def _backdrops(card: Image.Image, w: int, h: int) -> None:
        sky = gradient_rect(w, h, (49, 46, 129), (249, 115, 22), vertical_only=True).convert("RGBA")
        card.alpha_composite(sky)
        add_glow(card, (w // 2, int(h * 0.56)), 360, 180, (253, 224, 71), 130, blur=90)
        d = ImageDraw.Draw(card)
        d.polygon([(0, 460), (220, 270), (420, 390), (660, 210), (880, 370), (1024, 320), (1024, 576), (0, 576)], fill=(30, 27, 75, 235))
        d.polygon([(0, 520), (310, 355), (560, 465), (810, 330), (1024, 440), (1024, 576), (0, 576)], fill=(15, 13, 36, 255))

    icons["773622"] = build_supersampled_icon("icon-773622.png", (49, 46, 129), (15, 13, 36), _backdrops)

    # 11-13. HDMI 1, 2, 3 — Apple Space Gray / Titanium metallic glass
    def _make_hdmi(label: str):
        def _draw(card: Image.Image, w: int, h: int) -> None:
            add_glow(card, (w // 2, 130), 380, 210, (255, 255, 255), 34, blur=95)
            d = ImageDraw.Draw(card)
            cx = w // 2
            y0 = 132
            d.polygon(
                [(cx - 142, y0), (cx + 142, y0), (cx + 142, y0 + 82), (cx + 96, y0 + 132), (cx - 96, y0 + 132), (cx - 142, y0 + 82)],
                fill=(255, 255, 255, 28),
                outline=(248, 250, 252, 240),
                width=16,
            )
            for px in range(cx - 88, cx + 92, 38):
                d.rounded_rectangle((px, y0 + 52, px + 18, y0 + 80), radius=4, fill=WHITE)
            f = load_font(92, bold=True)
            center_text(d, w, 344, label, f, (248, 250, 252, 248))

        return _draw

    icons["hdmi1"] = build_supersampled_icon("icon-hdmi1.png", (64, 70, 82), (24, 27, 34), _make_hdmi("HDMI 1"))
    icons["hdmi2"] = build_supersampled_icon("icon-hdmi2.png", (58, 66, 80), (22, 26, 35), _make_hdmi("HDMI 2"))
    icons["hdmi3"] = build_supersampled_icon("icon-hdmi3.png", (54, 62, 78), (20, 24, 34), _make_hdmi("HDMI 3"))

    # 14. HDMI 4 • eARC — sleek soundbar + acoustic arcs
    def _earc(card: Image.Image, w: int, h: int) -> None:
        add_glow(card, (w // 2, 250), 380, 180, (45, 212, 191), 46, blur=95)
        d = ImageDraw.Draw(card)
        cx = w // 2
        # Soundbar body
        d.rounded_rectangle((224, 194, 800, 294), radius=48, fill=(248, 250, 252, 32), outline=(248, 250, 252, 235), width=14)
        # Fine acoustic speaker grille dots
        for gx in range(284, 744, 36):
            d.ellipse((gx - 5, 239, gx + 5, 249), fill=(255, 255, 255, 190))
        # Subtle upward Dolby/eARC sound waves
        for r, op in [(120, 220), (176, 150)]:
            d.arc((cx - r, 212 - r, cx + r, 212 + r), start=226, end=314, fill=(255, 255, 255, op), width=12)
        f = load_font(86, bold=True)
        center_text(d, w, 354, "eARC", f, (248, 250, 252, 245))

    icons["earc"] = build_supersampled_icon("icon-earc.png", (38, 52, 58), (15, 21, 26), _earc)

    # 15. Live TV — midnight slate + concentric broadcast waves
    def _tv(card: Image.Image, w: int, h: int) -> None:
        add_glow(card, (w // 2, 215), 260, 200, (251, 191, 36), 54, blur=90)
        d = ImageDraw.Draw(card)
        cx, cy = w // 2, 224
        d.ellipse((cx - 26, cy - 26, cx + 26, cy + 26), fill=WHITE)
        for r, op in [(74, 235), (128, 175)]:
            d.arc((cx - r, cy - r, cx + r, cy + r), start=140, end=220, fill=(255, 255, 255, op), width=14)
            d.arc((cx - r, cy - r, cx + r, cy + r), start=320, end=40, fill=(255, 255, 255, op), width=14)
        f = load_font(78, bold=True)
        center_text(d, w, 356, "LIVE TV", f, (248, 250, 252, 245))

    icons["tv"] = build_supersampled_icon("icon-tv.png", (42, 48, 66), (17, 22, 34), _tv)

    # 16. Settings — iconic Apple TV brushed aluminum interlocking precision gears
    def _draw_gear(d: ImageDraw.ImageDraw, cx: int, cy: int, outer_r: int, inner_r: int, hole_r: int, teeth: int, col: tuple[int, ...], hole_col: tuple[int, ...]) -> None:
        pts: list[tuple[float, float]] = []
        step = (2 * math.pi) / teeth
        for i in range(teeth):
            a0 = i * step
            pts.append((cx + math.cos(a0 - step * 0.22) * inner_r, cy + math.sin(a0 - step * 0.22) * inner_r))
            pts.append((cx + math.cos(a0 - step * 0.13) * outer_r, cy + math.sin(a0 - step * 0.13) * outer_r))
            pts.append((cx + math.cos(a0 + step * 0.13) * outer_r, cy + math.sin(a0 + step * 0.13) * outer_r))
            pts.append((cx + math.cos(a0 + step * 0.22) * inner_r, cy + math.sin(a0 + step * 0.22) * inner_r))
        d.polygon(pts, fill=col)
        d.ellipse((cx - hole_r, cy - hole_r, cx + hole_r, cy + hole_r), fill=hole_col)

    def _settings(card: Image.Image, w: int, h: int) -> None:
        # Subtle brushed horizontal aluminum feel
        d = ImageDraw.Draw(card)
        for y in range(0, h, 8):
            d.line((0, y, w, y), fill=(255, 255, 255, 10), width=2)
        dark = (58, 63, 72, 255)
        hole = (206, 211, 219, 255)
        # Main large gear + secondary interlocking gear
        _draw_gear(d, 444, 306, 154, 122, 54, 12, dark, hole)
        _draw_gear(d, 648, 198, 96, 74, 34, 8, (76, 82, 92, 255), hole)

    icons["settings"] = build_supersampled_icon("icon-settings.png", (222, 226, 232), (146, 152, 164), _settings, edge_alpha=150)

    # 17-18. Refined dark slate app & placeholder fallbacks
    def _fallback(card: Image.Image, w: int, h: int) -> None:
        add_glow(card, (w // 2, h // 2), 260, 160, (255, 255, 255), 24, blur=90)
        d = ImageDraw.Draw(card)
        d.rounded_rectangle((412, 188, 612, 388), radius=48, fill=(255, 255, 255, 26), outline=(255, 255, 255, 180), width=12)
        d.polygon([(484, 240), (566, 288), (484, 336)], fill=(255, 255, 255, 235))

    icons["app"] = build_supersampled_icon("icon-app.png", (42, 48, 62), (18, 21, 29), _fallback)
    icons["placeholder"] = build_supersampled_icon("icon-placeholder.png", (30, 34, 44), (14, 16, 22), _fallback)

    return icons


def draw_wallpaper_and_surfaces() -> None:
    # 1. Silky ambient wallpaper at 960x540 (2.07 MB VRAM, hardware bilinear upscaled to 1080p)
    bg = gradient_rect(960, 540, (16, 19, 28), (7, 8, 12)).convert("RGBA")
    add_glow(bg, (200, 120), 340, 240, (56, 189, 248), 34, blur=90)
    add_glow(bg, (780, 150), 320, 220, (99, 102, 241), 28, blur=90)
    add_glow(bg, (480, 470), 420, 180, (15, 23, 42), 60, blur=80)
    bg.convert("RGB").save(IMAGES_DIR / "tvos-bg.jpg", format="JPEG", quality=93, progressive=False, subsampling=0)

    # 2. Tiny 96x24 ambient horizon glow tinted dynamically via blendColor
    glow = Image.new("RGBA", (96, 24), (255, 255, 255, 0))
    gpx = glow.load()
    for y in range(24):
        vt = (1.0 - (y / 23.0)) ** 1.45
        for x in range(96):
            ht = abs((x / 95.0) - 0.30)
            h_alpha = max(0.18, 1.0 - (ht ** 1.25) * 1.15)
            gpx[x, y] = (255, 255, 255, int(235 * vt * h_alpha))
    glow.save(IMAGES_DIR / "tvos-ambient-glow.png", format="PNG", optimize=True)

    # 3. 2x64 smooth shelf fade melting Top Shelf cleanly into wallpaper
    fade = Image.new("RGBA", (2, 64), (7, 8, 12, 0))
    fpx = fade.load()
    for y in range(64):
        t = y / 63.0
        a = int((t ** 1.8) * 140)
        fpx[0, y] = (7, 8, 12, a)
        fpx[1, y] = (7, 8, 12, a)
    fade.save(IMAGES_DIR / "tvos-shelf-fade.png", format="PNG", optimize=True)

    # 4. Frosted glass Top Dock capsule (66x66 9-patch)
    dock = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    ImageDraw.Draw(dock).rounded_rectangle((0, 0, 63, 63), radius=26, fill=(255, 255, 255, 22), outline=(255, 255, 255, 52), width=2)
    make_nine_patch(dock, (28, 35), (28, 35), IMAGES_DIR / "tvos-dock-glass.9.png")

    # 5. Crisp 4px pure-white focus ring hugging icon only (74x74 9-patch)
    focus = Image.new("RGBA", (72, 72), (0, 0, 0, 0))
    ImageDraw.Draw(focus).rounded_rectangle((2, 2, 69, 69), radius=25, fill=(0, 0, 0, 0), outline=(255, 255, 255, 245), width=4)
    make_nine_patch(focus, (28, 43), (28, 43), IMAGES_DIR / "tvos-focus.9.png")

    # 6. White rounded Apple TV CTA pill (54x54 9-patch)
    cta = Image.new("RGBA", (52, 52), (0, 0, 0, 0))
    ImageDraw.Draw(cta).rounded_rectangle((1, 1, 50, 50), radius=24, fill=(255, 255, 255, 248))
    make_nine_patch(cta, (25, 26), (25, 26), IMAGES_DIR / "tvos-cta-pill.9.png")

    # 7. Frosted dark right Control Center drawer (74x74 9-patch)
    drawer = Image.new("RGBA", (72, 72), (0, 0, 0, 0))
    ImageDraw.Draw(drawer).rounded_rectangle((1, 1, 70, 70), radius=28, fill=(18, 21, 30, 248), outline=(255, 255, 255, 62), width=2)
    make_nine_patch(drawer, (32, 39), (32, 39), IMAGES_DIR / "tvos-drawer.9.png")

    # 8. Control Center focused white capsule row (54x54 9-patch)
    row_focus = Image.new("RGBA", (52, 52), (0, 0, 0, 0))
    ImageDraw.Draw(row_focus).rounded_rectangle((1, 1, 50, 50), radius=16, fill=(255, 255, 255, 248))
    make_nine_patch(row_focus, (20, 31), (20, 31), IMAGES_DIR / "tvos-row-focus.9.png")

    # 9. Floating frosted toast pill (66x66 9-patch)
    toast = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    ImageDraw.Draw(toast).rounded_rectangle((0, 0, 63, 63), radius=26, fill=(20, 24, 36, 238), outline=(255, 255, 255, 82), width=2)
    make_nine_patch(toast, (28, 35), (28, 35), IMAGES_DIR / "tvos-toast.9.png")

    # 10. Focused-only soft blurred tile drop shadow (74x74 9-patch)
    tsh = Image.new("RGBA", (72, 72), (0, 0, 0, 0))
    ImageDraw.Draw(tsh).rounded_rectangle((12, 14, 59, 60), radius=14, fill=(0, 0, 0, 210))
    tsh = tsh.filter(ImageFilter.GaussianBlur(radius=6))
    make_nine_patch(tsh, (30, 41), (30, 41), IMAGES_DIR / "tvos-tile-shadow.9.png")

    # 11. Subtle frosted dark capsule for unfocused Control Center rows (54x54 9-patch)
    row_bg = Image.new("RGBA", (52, 52), (0, 0, 0, 0))
    ImageDraw.Draw(row_bg).rounded_rectangle((1, 1, 50, 50), radius=16, fill=(255, 255, 255, 20), outline=(255, 255, 255, 32), width=1)
    make_nine_patch(row_bg, (20, 31), (20, 31), IMAGES_DIR / "tvos-row-bg.9.png")

    # 12. 1x1 transparent PNG
    Image.new("RGBA", (1, 1), (0, 0, 0, 0)).save(IMAGES_DIR / "transparent.png", format="PNG")


def draw_manifest_art(icons: dict[str, Image.Image]) -> None:
    def _poster(w: int, h: int, out_path: Path) -> None:
        bg = gradient_rect(w, h, (19, 23, 35), (8, 9, 13)).convert("RGBA")
        add_glow(bg, (int(w * 0.25), int(h * 0.28)), int(w * 0.36), int(h * 0.36), (56, 189, 248), 75, blur=max(12, w // 12))
        add_glow(bg, (int(w * 0.78), int(h * 0.74)), int(w * 0.36), int(h * 0.36), (129, 140, 248), 62, blur=max(12, w // 12))
        d = ImageDraw.Draw(bg)
        # Mini frosted dock + real crisp icons
        dm = int(w * 0.06)
        dy = int(h * 0.26)
        dh = int(h * 0.36)
        d.rounded_rectangle((dm, dy, w - dm, dy + dh), radius=max(8, int(h * 0.05)), fill=(255, 255, 255, 28), outline=(255, 255, 255, 68), width=1)
        pad = max(6, int(w * 0.025))
        gap = max(4, int(w * 0.02))
        tw = ((w - 2 * dm) - 2 * pad - 2 * gap) // 3
        th = int(tw * 144 / 256)
        ty = dy + (dh - th) // 2
        for idx, key in enumerate(("12", "837", "settings")):
            tx = dm + pad + idx * (tw + gap)
            thumb = icons[key].resize((tw, th), resample=Image.Resampling.LANCZOS)
            bg.alpha_composite(thumb, (tx, ty))
            if idx == 0:
                d.rounded_rectangle((tx - 2, ty - 2, tx + tw + 1, ty + th + 1), radius=max(4, int(th * 0.16)), outline=WHITE, width=max(1, w // 220))
        tf = load_font(max(13, int(h * 0.105)), bold=True)
        center_text(d, w, int(h * 0.70), "tv", tf, WHITE)
        bg.save(out_path, format="PNG", optimize=True)

    _poster(540, 405, IMAGES_DIR / "channel-poster_fhd.png")
    _poster(290, 218, IMAGES_DIR / "channel-poster_hd.png")
    _poster(214, 144, IMAGES_DIR / "channel-poster_sd.png")

    def _splash(w: int, h: int, out_path: Path) -> None:
        bg = gradient_rect(w, h, (13, 16, 24), (6, 7, 10)).convert("RGBA")
        add_glow(bg, (w // 2, int(h * 0.48)), int(w * 0.30), int(h * 0.30), (56, 189, 248), 52, blur=max(20, h // 12))
        d = ImageDraw.Draw(bg)
        tf = load_font(max(28, int(h * 0.13)), bold=True)
        center_text(d, w, int(h * 0.42), "tv", tf, WHITE)
        bg.convert("RGB").save(out_path, format="JPEG", quality=92, progressive=False, subsampling=0)

    _splash(1920, 1080, IMAGES_DIR / "splash-screen_fhd.jpg")
    _splash(1280, 720, IMAGES_DIR / "splash-screen_hd.jpg")
    _splash(720, 480, IMAGES_DIR / "splash-screen_sd.jpg")


def render_home_preview(icons: dict[str, Image.Image]) -> None:
    """Render an accurate 1920x1080 composite preview of the tvOS Home Screen to PREVIEW_PATH."""
    PREVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    canvas = Image.open(IMAGES_DIR / "tvos-bg.jpg").convert("RGBA").resize((1920, 1080), resample=Image.Resampling.BILINEAR)

    glow = Image.open(IMAGES_DIR / "tvos-ambient-glow.png").convert("RGBA").resize((1920, 460), resample=Image.Resampling.BILINEAR)
    # Tint glow subtly Netflix-crimson/slate to match focused Netflix hero
    r, g, b, a = glow.split()
    tinted = Image.merge("RGBA", (
        r.point(lambda _: 229),
        g.point(lambda _: 9),
        b.point(lambda _: 20),
        a.point(lambda v: int(v * 0.36)),
    ))
    canvas.alpha_composite(tinted, (0, 0))

    fade = Image.open(IMAGES_DIR / "tvos-shelf-fade.png").convert("RGBA").resize((1920, 470), resample=Image.Resampling.BILINEAR)
    canvas.alpha_composite(fade, (0, 0))

    d = ImageDraw.Draw(canvas)

    # Top Shelf Editorial Spotlight
    d.text((112, 174), "STREAMING", font=load_font(20, bold=True), fill=(255, 255, 255, 150))
    d.text((112, 206), "Netflix", font=load_font(86, bold=True), fill=WHITE)
    d.text((112, 314), "Movies, series and 4K Dolby Vision originals", font=load_font(28), fill=(255, 255, 255, 190))

    # White rounded CTA pill
    d.rounded_rectangle((112, 372, 288, 420), radius=24, fill=(255, 255, 255, 248))
    bb = d.textbbox((0, 0), "Open", font=load_font(24, bold=True))
    d.text((112 + (176 - (bb[2] - bb[0])) // 2, 372 + (48 - (bb[3] - bb[1])) // 2 - bb[1]), "Open", font=load_font(24, bold=True), fill=(11, 12, 16))

    # Frosted Glass Top Dock capsule (alpha-composited properly!)
    dock_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(dock_layer).rounded_rectangle(
        (80, 470, 1840, 696),
        radius=34,
        fill=(255, 255, 255, 22),
        outline=(255, 255, 255, 52),
        width=2,
    )
    canvas.alpha_composite(dock_layer)
    d = ImageDraw.Draw(canvas)

    # 6-column Top Dock sample (HDMI 1 focused + Netflix + YouTube + HDMI 4 • eARC + Apple TV + Settings)
    dock_items = [
        ("hdmi1", "HDMI 1"),
        ("12", "Netflix"),
        ("837", "YouTube"),
        ("earc", "HDMI 4 • eARC"),
        ("551012", "Apple TV"),
        ("settings", "Settings"),
    ]
    for i, (key, title) in enumerate(dock_items):
        x = 112 + i * (256 + 32)
        y = 502
        icon = icons[key]
        if i == 0:
            # Focused tile scales 1.06x with crisp white focus ring hugging icon only
            sw, sh = int(256 * 1.06), int(144 * 1.06)
            sx = x - (sw - 256) // 2
            sy = y - (sh - 144) // 2
            shadow = Image.new("RGBA", (sw + 60, sh + 60), (0, 0, 0, 0))
            ImageDraw.Draw(shadow).rounded_rectangle((28, 36, sw + 32, sh + 34), radius=26, fill=(0, 0, 0, 185))
            shadow = shadow.filter(ImageFilter.GaussianBlur(radius=16))
            canvas.alpha_composite(shadow, (sx - 30, sy - 22))
            scaled = icon.resize((sw, sh), resample=Image.Resampling.LANCZOS)
            canvas.alpha_composite(scaled, (sx, sy))
            d.rounded_rectangle((sx - 5, sy - 5, sx + sw + 4, sy + sh + 4), radius=26, outline=(255, 255, 255, 245), width=4)
            tbb = d.textbbox((0, 0), title, font=load_font(23, bold=True))
            d.text((x + (256 - (tbb[2] - tbb[0])) // 2, y + 158), title, font=load_font(23, bold=True), fill=WHITE)
        else:
            canvas.alpha_composite(icon, (x, y))
    # Preview row below dock (Prime Video, Crave, Paramount+, Spotify, Roku Channel, Backdrops)
    lower_keys = ["13", "278425", "229863", "22297", "151908", "773622"]
    lower_y = 750
    for i, key in enumerate(lower_keys):
        x = 112 + i * (256 + 32)
        canvas.alpha_composite(icons[key], (x, lower_y))

    canvas.convert("RGB").save(PREVIEW_PATH, format="PNG", optimize=True)


def render_doc_screenshots(icons: dict[str, Image.Image], out_dir: Path) -> None:
    """Render anonymized 1920x1080 Pass 4 documentation screenshots using procedural icons."""
    out_dir.mkdir(parents=True, exist_ok=True)

    def _base_home() -> Image.Image:
        canvas = (
            Image.open(IMAGES_DIR / "tvos-bg.jpg")
            .convert("RGBA")
            .resize((1920, 1080), resample=Image.Resampling.BILINEAR)
        )
        glow = (
            Image.open(IMAGES_DIR / "tvos-ambient-glow.png")
            .convert("RGBA")
            .resize((1920, 460), resample=Image.Resampling.BILINEAR)
        )
        r, g, b, a = glow.split()
        tinted = Image.merge(
            "RGBA",
            (
                r.point(lambda _: 56),
                g.point(lambda _: 189),
                b.point(lambda _: 248),
                a.point(lambda v: int(v * 0.36)),
            ),
        )
        canvas.alpha_composite(tinted, (0, 0))
        fade = (
            Image.open(IMAGES_DIR / "tvos-shelf-fade.png")
            .convert("RGBA")
            .resize((1920, 470), resample=Image.Resampling.BILINEAR)
        )
        canvas.alpha_composite(fade, (0, 0))

        d = ImageDraw.Draw(canvas)
        # Editorial Top Shelf (zero top-right status dot, zero Home clock, zero Control Center label)
        d.text((112, 166), "4K HDMI INPUT", font=load_font(20, bold=True), fill=(255, 255, 255, 152))
        d.text((112, 198), "HDMI 1", font=load_font(84, bold=True), fill=WHITE)
        d.text(
            (112, 304),
            "Ultra HD 60Hz input with Auto Low Latency",
            font=load_font(28),
            fill=(255, 255, 255, 190),
        )

        # Single clean white rounded CTA pill
        d.rounded_rectangle((112, 366, 288, 414), radius=24, fill=(255, 255, 255, 248))
        cta_font = load_font(24, bold=True)
        bb = d.textbbox((0, 0), "Switch", font=cta_font)
        d.text(
            (112 + (176 - (bb[2] - bb[0])) // 2 - bb[0], 366 + (48 - (bb[3] - bb[1])) // 2 - bb[1]),
            "Switch",
            font=cta_font,
            fill=(11, 12, 16),
        )

        # Frosted glass 6-column Top Dock
        dock_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(dock_layer).rounded_rectangle(
            (80, 474, 1840, 716),
            radius=34,
            fill=(255, 255, 255, 22),
            outline=(255, 255, 255, 52),
            width=2,
        )
        canvas.alpha_composite(dock_layer)
        d = ImageDraw.Draw(canvas)

        dock_items = [
            ("hdmi1", "HDMI 1"),
            ("12", "Netflix"),
            ("837", "YouTube"),
            ("earc", "HDMI 4 • eARC"),
            ("551012", "Apple TV"),
            ("settings", "Settings"),
        ]
        for i, (key, title) in enumerate(dock_items):
            x = 112 + i * (256 + 32)
            y = 502
            icon = icons[key]
            if i == 0:
                sw, sh = int(256 * 1.06), int(144 * 1.06)
                sx = x - (sw - 256) // 2
                sy = y - (sh - 144) // 2
                shadow = Image.new("RGBA", (sw + 60, sh + 60), (0, 0, 0, 0))
                ImageDraw.Draw(shadow).rounded_rectangle(
                    (28, 36, sw + 32, sh + 34),
                    radius=26,
                    fill=(0, 0, 0, 185),
                )
                shadow = shadow.filter(ImageFilter.GaussianBlur(radius=16))
                canvas.alpha_composite(shadow, (sx - 30, sy - 22))
                scaled = icon.resize((sw, sh), resample=Image.Resampling.LANCZOS)
                canvas.alpha_composite(scaled, (sx, sy))
                d.rounded_rectangle(
                    (sx - 5, sy - 5, sx + sw + 4, sy + sh + 4),
                    radius=26,
                    outline=(255, 255, 255, 245),
                    width=4,
                )
                tf = load_font(23, bold=True)
                tbb = d.textbbox((0, 0), title, font=tf)
                d.text(
                    (x + (256 - (tbb[2] - tbb[0])) // 2 - tbb[0], y + 166 - tbb[1]),
                    title,
                    font=tf,
                    fill=WHITE,
                )
            else:
                canvas.alpha_composite(icon, (x, y))
        return canvas

    def _draw_drawer(
        base: Image.Image,
        title: str,
        rows: list[tuple[str, str, bool, bool]],
        out_path: Path,
    ) -> None:
        canvas = base.copy()
        scrim = Image.new("RGBA", canvas.size, (0, 0, 0, 136))
        canvas.alpha_composite(scrim)

        dx, dy, dw, dh = 1276, 44, 600, 992
        drawer_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        dd = ImageDraw.Draw(drawer_layer)
        dd.rounded_rectangle(
            (dx, dy, dx + dw, dy + dh),
            radius=28,
            fill=(18, 21, 30, 248),
            outline=(255, 255, 255, 62),
            width=2,
        )
        canvas.alpha_composite(drawer_layer)

        title_font = load_font(38, bold=True)
        clock_font = load_font(26)

        row_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        rd = ImageDraw.Draw(row_layer)
        rd.rectangle((dx + 40, dy + 108, dx + 560, dy + 109), fill=(255, 255, 255, 38))
        y = dy + 128
        for _, _, focused, _ in rows:
            rx0, ry0, rx1, ry1 = dx + 40, y, dx + 560, y + 68
            if focused:
                rd.rounded_rectangle((rx0, ry0, rx1, ry1), radius=16, fill=(255, 255, 255, 248))
            else:
                rd.rounded_rectangle(
                    (rx0, ry0, rx1, ry1),
                    radius=16,
                    fill=(255, 255, 255, 20),
                    outline=(255, 255, 255, 32),
                    width=1,
                )
            y += 76
        canvas.alpha_composite(row_layer)

        d = ImageDraw.Draw(canvas, "RGBA")
        d.text((dx + 44, dy + 42), title, font=title_font, fill=WHITE)
        cbb = d.textbbox((0, 0), "12:00 PM", font=clock_font)
        d.text(
            (dx + 556 - (cbb[2] - cbb[0]) - cbb[0], dy + 48),
            "12:00 PM",
            font=clock_font,
            fill=(255, 255, 255, 184),
        )

        row_font = load_font(25, bold=True)
        val_font = load_font(23, bold=True)
        y = dy + 128
        for label, value, focused, is_on in rows:
            rx0, ry0, rx1, ry1 = dx + 40, y, dx + 560, y + 68
            if focused:
                lbl_col = (11, 12, 16, 255)
                val_col = (11, 12, 16, 225)
            else:
                lbl_col = (255, 255, 255, 238)
                val_col = (48, 209, 88, 255) if is_on else (255, 255, 255, 160)

            lbb = d.textbbox((0, 0), label, font=row_font)
            d.text((rx0 + 24 - lbb[0], ry0 + (68 - (lbb[3] - lbb[1])) // 2 - lbb[1]), label, font=row_font, fill=lbl_col)
            vbb = d.textbbox((0, 0), value, font=val_font)
            d.text((rx1 - 24 - (vbb[2] - vbb[0]) - vbb[0], ry0 + (68 - (vbb[3] - vbb[1])) // 2 - vbb[1]), value, font=val_font, fill=val_col)
            y += 76

        canvas.convert("RGB").save(out_path, format="PNG", optimize=True)

    home = _base_home()
    home.convert("RGB").save(out_dir / "home-screen.png", format="PNG", optimize=True)

    _draw_drawer(
        home,
        "Settings",
        [
            ("Home Screen Apps", "5  ›", True, True),
            ("Inputs", "4  ›", False, False),
            ("Remote", "›", False, False),
            ("Network & Sync", "›", False, False),
        ],
        out_dir / "settings-drawer.png",
    )

    _draw_drawer(
        home,
        "Home Apps",
        [
            ("HDMI 1", "ON", True, True),
            ("HDMI 2", "OFF", False, False),
            ("HDMI 4 • eARC", "ON", False, True),
            ("Live TV", "OFF", False, False),
            ("Netflix", "ON", False, True),
            ("YouTube", "ON", False, True),
            ("Prime Video", "OFF", False, False),
            ("Apple TV", "ON", False, True),
            ("Spotify Music", "OFF", False, False),
            ("The Roku Channel", "OFF", False, False),
        ],
        out_dir / "home-apps-toggle.png",
    )


def package_zip() -> tuple[int, int]:
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()

    files: list[Path] = []
    for path in sorted(CHANNEL_DIR.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(CHANNEL_DIR)
        if any(part.startswith(".") for part in rel.parts):
            continue
        files.append(path)

    with zipfile.ZipFile(ZIP_PATH, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in files:
            zf.write(path, arcname=path.relative_to(CHANNEL_DIR).as_posix())

    return len(files), ZIP_PATH.stat().st_size


def main() -> None:
    clean_images_dir()
    icons = draw_all_icons()
    overlay_official_icons(icons)
    draw_wallpaper_and_surfaces()
    draw_manifest_art(icons)
    render_home_preview(icons)
    if os.environ.get("RENDER_DOCS") == "1":
        docs_shots = ROOT / "docs" / "screenshots"
        render_doc_screenshots(icons, docs_shots)
        print(f"Rendered documentation screenshots -> {docs_shots.relative_to(ROOT)}")

    file_count, zip_size = package_zip()
    print(f"Generated {len(list(IMAGES_DIR.glob('*')))} tvOS 18 assets in {IMAGES_DIR.relative_to(ROOT)}")
    print(f"Rendered Home preview -> {PREVIEW_PATH}")
    print(f"Packaged {file_count} files -> {ZIP_PATH.relative_to(ROOT)} ({zip_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
