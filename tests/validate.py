#!/usr/bin/env python3
"""Static, asset, VRAM, 9-patch, blocklist & packaging validator for TCL 5-Series S535 Side Launcher."""

from __future__ import annotations

from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
CHANNEL_DIR = ROOT / "channel"
ZIP_PATH = ROOT / "dist" / "roku-side-launcher-tcl535.zip"

MAX_RUNTIME_VRAM_BYTES = int(5.60 * 1024 * 1024)

REQUIRED_MANIFEST_KEYS = {
    "title",
    "major_version",
    "minor_version",
    "build_version",
    "ui_resolutions",
    "mm_icon_focus_fhd",
    "mm_icon_focus_hd",
    "mm_icon_focus_sd",
    "splash_screen_fhd",
    "splash_screen_hd",
    "splash_screen_sd",
}

EXPECTED_MANIFEST_IMAGES = {
    "images/channel-poster_fhd.png": ((540, 405), "PNG"),
    "images/channel-poster_hd.png": ((290, 218), "PNG"),
    "images/channel-poster_sd.png": ((214, 144), "PNG"),
    "images/splash-screen_fhd.jpg": ((1920, 1080), "JPEG"),
    "images/splash-screen_hd.jpg": ((1280, 720), "JPEG"),
    "images/splash-screen_sd.jpg": ((720, 480), "JPEG"),
}

EXPECTED_RUNTIME_IMAGES = {
    "images/tvos-bg.jpg": ((960, 540), "JPEG"),
    "images/tvos-ambient-glow.png": ((96, 24), "PNG"),
    "images/tvos-shelf-fade.png": ((2, 64), "PNG"),
    "images/tvos-dock-glass.9.png": ((66, 66), "PNG"),
    "images/tvos-focus.9.png": ((74, 74), "PNG"),
    "images/tvos-cta-pill.9.png": ((54, 54), "PNG"),
    "images/tvos-drawer.9.png": ((74, 74), "PNG"),
    "images/tvos-row-focus.9.png": ((54, 54), "PNG"),
    "images/tvos-row-bg.9.png": ((54, 54), "PNG"),
    "images/tvos-tile-shadow.9.png": ((74, 74), "PNG"),
    "images/tvos-toast.9.png": ((66, 66), "PNG"),
    "images/transparent.png": ((1, 1), "PNG"),
}

EXPECTED_ICONS = [
    "icon-12.png",
    "icon-837.png",
    "icon-13.png",
    "icon-551012.png",
    "icon-278425.png",
    "icon-229863.png",
    "icon-22297.png",
    "icon-151908.png",
    "icon-609268.png",
    "icon-773622.png",
    "icon-hdmi1.png",
    "icon-hdmi2.png",
    "icon-hdmi3.png",
    "icon-earc.png",
    "icon-tv.png",
    "icon-settings.png",
    "icon-app.png",
    "icon-placeholder.png",
]

VALID_EASE_FUNCTIONS = {
    "linear",
    "inQuad",
    "outQuad",
    "inOutQuad",
    "inCubic",
    "outCubic",
    "inOutCubic",
    "inQuartic",
    "outQuartic",
    "inOutQuartic",
    "inQuintic",
    "outQuintic",
    "inOutQuintic",
    "inExpo",
    "outExpo",
    "inOutExpo",
    "piecewise",
}


def strip_brs_comments_and_strings(line: str) -> str:
    out: list[str] = []
    in_str = False
    i = 0
    while i < len(line):
        ch = line[i]
        if in_str:
            if ch == '"':
                if i + 1 < len(line) and line[i + 1] == '"':
                    i += 2
                    continue
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            i += 1
            continue
        if ch == "'":
            break
        out.append(ch)
        i += 1
    return "".join(out)


def check_manifest(errors: list[str]) -> dict[str, str]:
    manifest_path = CHANNEL_DIR / "manifest"
    if not manifest_path.is_file():
        errors.append("Missing channel/manifest")
        return {}

    entries: dict[str, str] = {}
    for lineno, raw in enumerate(manifest_path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        if "=" not in line:
            errors.append(f"manifest:{lineno}: invalid line (expected key=value): {raw!r}")
            continue
        key, val = line.split("=", 1)
        entries[key.strip()] = val.strip()

    missing = REQUIRED_MANIFEST_KEYS - set(entries.keys())
    if missing:
        errors.append(f"manifest missing required keys: {sorted(missing)}")

    if entries.get("ui_resolutions") != "fhd":
        errors.append(f"manifest ui_resolutions must be 'fhd', got {entries.get('ui_resolutions')!r}")

    for key, val in entries.items():
        if val.startswith("pkg:/"):
            target = CHANNEL_DIR / val[len("pkg:/"):]
            if not target.is_file():
                errors.append(f"manifest {key}={val} does not exist at {target}")

    return entries


def verify_nine_patch(img: Image.Image, rel: str, errors: list[str]) -> None:
    rgba = img.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()
    black = (0, 0, 0, 255)
    top_black = [x for x in range(1, w - 1) if px[x, 0] == black]
    left_black = [y for y in range(1, h - 1) if px[0, y] == black]
    if not top_black:
        errors.append(f"channel/{rel}: missing black 9-patch stretch pixels on top border")
    if not left_black:
        errors.append(f"channel/{rel}: missing black 9-patch stretch pixels on left border")
    for cx, cy in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]:
        if px[cx, cy][3] != 0:
            errors.append(f"channel/{rel}: 9-patch corner ({cx},{cy}) must be transparent")


def check_images(errors: list[str]) -> int:
    for rel, (expected_size, expected_fmt) in EXPECTED_MANIFEST_IMAGES.items():
        path = CHANNEL_DIR / rel
        if not path.is_file():
            errors.append(f"Missing manifest image asset: channel/{rel}")
            continue
        with Image.open(path) as img:
            if img.size != expected_size:
                errors.append(f"channel/{rel}: expected size {expected_size}, got {img.size}")
            if img.format != expected_fmt:
                errors.append(f"channel/{rel}: expected format {expected_fmt}, got {img.format}")
            if expected_fmt == "JPEG" and img.info.get("progressive"):
                errors.append(f"channel/{rel}: must be non-progressive baseline JPEG for Roku compatibility")

    runtime_vram = 0
    for rel, (expected_size, expected_fmt) in EXPECTED_RUNTIME_IMAGES.items():
        path = CHANNEL_DIR / rel
        if not path.is_file():
            errors.append(f"Missing runtime image asset: channel/{rel}")
            continue
        with Image.open(path) as img:
            if img.size != expected_size:
                errors.append(f"channel/{rel}: expected size {expected_size}, got {img.size}")
            if img.format != expected_fmt:
                errors.append(f"channel/{rel}: expected format {expected_fmt}, got {img.format}")
            if expected_fmt == "JPEG" and img.info.get("progressive"):
                errors.append(f"channel/{rel}: must be non-progressive baseline JPEG")
            if rel.endswith(".9.png"):
                verify_nine_patch(img, rel, errors)
            runtime_vram += img.size[0] * img.size[1] * 4

    images_dir = CHANNEL_DIR / "images"
    for icon_name in EXPECTED_ICONS:
        icon_path = images_dir / icon_name
        if not icon_path.is_file():
            errors.append(f"Missing icon asset: channel/images/{icon_name}")
            continue
        with Image.open(icon_path) as img:
            if img.size != (256, 144) or img.format != "PNG":
                errors.append(f"channel/images/{icon_name}: expected 256x144 PNG, got {img.size} {img.format}")
            runtime_vram += img.size[0] * img.size[1] * 4

    for icon in sorted(images_dir.glob("icon-*.png")):
        with Image.open(icon) as img:
            if img.size != (256, 144) or img.format != "PNG":
                errors.append(f"{icon.relative_to(ROOT)}: expected 256x144 PNG, got {img.size} {img.format}")

    if runtime_vram >= MAX_RUNTIME_VRAM_BYTES:
        errors.append(
            f"Runtime UI RGBA VRAM ({runtime_vram / 1024 / 1024:.2f} MB) exceeds 5.60 MB budget"
        )
    return runtime_vram


def check_components_and_brs(errors: list[str]) -> None:
    comp_dir = CHANNEL_DIR / "components"
    for obsolete in ("RailItem.xml", "RailItem.brs", "NavTabItem.xml", "NavTabItem.brs"):
        if (comp_dir / obsolete).exists():
            errors.append(f"Obsolete file still present: channel/components/{obsolete}")

    xml_files = sorted(comp_dir.glob("*.xml"))
    if not xml_files:
        errors.append("No component XML files found in channel/components/")
        return

    interpolator_tags = {
        "FloatFieldInterpolator",
        "Vector2DFieldInterpolator",
        "ColorFieldInterpolator",
    }

    for xml_path in xml_files:
        try:
            tree = ET.parse(xml_path)
            root = tree.getroot()
        except ET.ParseError as exc:
            errors.append(f"{xml_path.relative_to(ROOT)}: XML parse error: {exc}")
            continue

        if root.tag != "component":
            errors.append(f"{xml_path.relative_to(ROOT)}: root tag must be <component>, got <{root.tag}>")
            continue
        if not root.attrib.get("name") or not root.attrib.get("extends"):
            errors.append(f"{xml_path.relative_to(ROOT)}: <component> missing name or extends attribute")

        xml_ids: set[str] = set()
        for elem in root.iter():
            eid = elem.attrib.get("id")
            if eid:
                xml_ids.add(eid)
            if elem.tag == "Animation" and "easeFunction" in elem.attrib:
                ease = elem.attrib["easeFunction"]
                if ease not in VALID_EASE_FUNCTIONS:
                    errors.append(
                        f"{xml_path.relative_to(ROOT)}: <Animation> invalid easeFunction={ease!r}"
                    )
            if elem.tag in interpolator_tags:
                for bad_attr in ("node", "field"):
                    if bad_attr in elem.attrib:
                        errors.append(
                            f"{xml_path.relative_to(ROOT)}: <{elem.tag}> uses invalid attr '{bad_attr}=' (use fieldToInterp=)"
                        )
            for attr_name, attr_val in elem.attrib.items():
                if attr_val.startswith("pkg:/"):
                    asset = CHANNEL_DIR / attr_val[len("pkg:/"):]
                    if not asset.is_file():
                        errors.append(
                            f"{xml_path.relative_to(ROOT)}: {attr_name}={attr_val} target missing"
                        )

        if xml_path.name == "LauncherTile.xml":
            if list(root.iter("Animation")):
                errors.append("LauncherTile.xml must contain zero <Animation> nodes for locked 60fps performance")
            tile_icon = next((e for e in root.iter("Poster") if e.attrib.get("id") == "tileIcon"), None)
            if tile_icon is None or not tile_icon.attrib.get("loadWidth") or not tile_icon.attrib.get("loadHeight"):
                errors.append("LauncherTile.xml tileIcon must set loadWidth and loadHeight")

        brs_path = xml_path.with_suffix(".brs")
        if brs_path.is_file():
            brs_text = brs_path.read_text(encoding="utf-8")
            for match in re.finditer(r'm\.top\.findNode\(\s*"([^"]+)"\s*\)', brs_text):
                node_id = match.group(1)
                if node_id not in xml_ids:
                    errors.append(
                        f"{brs_path.relative_to(ROOT)}: findNode({node_id!r}) not found in {xml_path.name}"
                    )

    for brs_path in sorted(CHANNEL_DIR.rglob("*.brs")):
        rel = brs_path.relative_to(ROOT)
        text = brs_path.read_text(encoding="utf-8")
        is_task = brs_path.name.endswith("Task.brs")

        for lineno, raw in enumerate(text.splitlines(), start=1):
            code = strip_brs_comments_and_strings(raw)
            if not is_task:
                if "roUrlTransfer" in raw:
                    errors.append(f"{rel}:{lineno}: roUrlTransfer must only be used inside *Task.brs")
                if "roRegistrySection" in raw:
                    errors.append(f"{rel}:{lineno}: roRegistrySection must only be used inside *Task.brs")
            if re.search(r"\.selectedItem\b", code):
                errors.append(f"{rel}:{lineno}: use 'itemSelected' instead of 'selectedItem'")
            if re.search(r"\bfor\s+each\s+tab\b|\btab\s*=", code, re.IGNORECASE):
                errors.append(f"{rel}:{lineno}: 'tab' is a reserved BrightScript keyword (use 'navTab')")

        counts = {
            "sub": 0,
            "end sub": 0,
            "function": 0,
            "end function": 0,
            "for": 0,
            "end for": 0,
            "while": 0,
            "end while": 0,
        }
        for raw in text.splitlines():
            code = strip_brs_comments_and_strings(raw).strip().lower()
            if not code:
                continue
            if re.match(r"^end\s+sub\b", code):
                counts["end sub"] += 1
            elif re.match(r"^sub\b", code):
                counts["sub"] += 1
            elif re.match(r"^end\s+function\b", code):
                counts["end function"] += 1
            elif re.match(r"^function\b", code):
                counts["function"] += 1
            elif re.match(r"^end\s+for\b", code):
                counts["end for"] += 1
            elif re.match(r"^for\b", code):
                counts["for"] += 1
            elif re.match(r"^end\s+while\b", code):
                counts["end while"] += 1
            elif re.match(r"^while\b", code):
                counts["while"] += 1

        for opener, closer in [
            ("sub", "end sub"),
            ("function", "end function"),
            ("for", "end for"),
            ("while", "end while"),
        ]:
            if counts[opener] != counts[closer]:
                errors.append(
                    f"{rel}: unbalanced {opener}/{closer} ({counts[opener]} vs {counts[closer]})"
                )


def check_blocklists(errors: list[str]) -> None:
    expected = {
        "blocklist/roku-update-blocklist.txt": ["sw\\.roku\\.com", "softwareupdate.roku.com"],
        "blocklist/adguard-roku-updates.txt": ["sw.roku.com", "softwareupdate.roku.com"],
    }
    for rel, needles in expected.items():
        path = ROOT / rel
        if not path.is_file():
            errors.append(f"Missing blocklist file: {rel}")
            continue
        text = path.read_text(encoding="utf-8")
        for needle in needles:
            if needle not in text:
                errors.append(f"{rel}: missing expected entry containing {needle!r}")


def check_zip(errors: list[str]) -> None:
    if not ZIP_PATH.is_file():
        errors.append(f"Missing package zip: {ZIP_PATH.relative_to(ROOT)}")
        return

    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        names = zf.namelist()
        if "manifest" not in names:
            errors.append("zip archive does not contain 'manifest' at exact root")
        for name in names:
            if name.startswith("channel/"):
                errors.append(f"zip archive contains unexpected channel/ prefix: {name}")
            if "RailItem" in name or "NavTabItem" in name:
                errors.append(f"zip archive contains obsolete file: {name}")
            parts = Path(name).parts
            if any(p.startswith(".") for p in parts):
                errors.append(f"zip archive contains hidden/junk file: {name}")

        expected = sorted(
            p.relative_to(CHANNEL_DIR).as_posix()
            for p in CHANNEL_DIR.rglob("*")
            if p.is_file() and not any(part.startswith(".") for part in p.relative_to(CHANNEL_DIR).parts)
        )
        missing_in_zip = set(expected) - set(names)
        if missing_in_zip:
            errors.append(f"zip missing channel files: {sorted(missing_in_zip)}")


def main() -> int:
    errors: list[str] = []
    check_manifest(errors)
    runtime_vram = check_images(errors)
    check_components_and_brs(errors)
    check_blocklists(errors)
    check_zip(errors)

    if errors:
        print(f"VALIDATION FAILED ({len(errors)} issue(s)):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print("ALL VALIDATION CHECKS PASSED:")
    print("  - manifest keys, ui_resolutions=fhd, and pkg:/ asset paths OK")
    print(f"  - tvOS 18 assets, 9-patch borders, baseline JPEGs & VRAM budget OK ({runtime_vram / 1024 / 1024:.2f} MB < 5.60 MB)")
    print("  - LauncherTile zero-animation + loadWidth/loadHeight OK")
    print("  - SceneGraph XML, interpolators, findNode() IDs & reserved-keyword guard OK")
    print("  - BrightScript block balance & Task-thread isolation OK")
    print("  - Roku OS update blocklists (Pi-hole & AdGuard Home) OK")
    print("  - dist/roku-side-launcher-tcl535.zip root layout & no stale files OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
