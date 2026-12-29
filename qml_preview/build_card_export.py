"""Export a 1200x640 Entity/Bloodweb PNG build card ready for Discord/Telegram."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import re

from PIL import Image, ImageDraw, ImageFont

WIDTH = 1200
HEIGHT = 640


def _hex_rgb(value, fallback=(20, 24, 32)):
    s = str(value or "").strip().lstrip("#")
    if len(s) != 6:
        return fallback
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except ValueError:
        return fallback


def _rgba(value, alpha):
    r, g, b = _hex_rgb(value)
    return (r, g, b, max(0, min(255, int(alpha))))


def _load_font(size, bold=False):
    candidates = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
        if bold else
        [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    )
    for path in candidates:
        p = Path(path)
        if p.is_file():
            try:
                return ImageFont.truetype(str(p), size)
            except OSError:
                continue
    return ImageFont.load_default()


def _wrap(draw, text, font, max_width, max_lines=2):
    words = str(text or "").split()
    if not words:
        return [""]
    lines = []
    cur = words[0]
    for w in words[1:]:
        trial = cur + " " + w
        bbox = draw.textbbox((0, 0), trial, font=font)
        if bbox[2] - bbox[0] <= max_width:
            cur = trial
        else:
            lines.append(cur)
            cur = w
            if len(lines) == max_lines - 1:
                break
    lines.append(cur)
    # Trim ellipsis if overflowed
    while draw.textbbox((0, 0), lines[-1], font=font)[2] > max_width and len(lines[-1]) > 2:
        lines[-1] = lines[-1][:-2].rstrip() + "…"
    return lines[:max_lines]


def _paste_icon(canvas, path_str, box, pad=6):
    if not path_str:
        return False
    p = Path(path_str)
    if not p.is_file():
        return False
    try:
        with Image.open(p) as raw:
            im = raw.convert("RGBA")
            x0, y0, x1, y1 = box
            tw = max(1, (x1 - x0) - pad * 2)
            th = max(1, (y1 - y0) - pad * 2)
            im.thumbnail((tw, th), Image.Resampling.LANCZOS)
            px = x0 + (x1 - x0 - im.width) // 2
            py = y0 + (y1 - y0 - im.height) // 2
            canvas.alpha_composite(im, (px, py))
            return True
    except Exception:
        return False


def _mix(bg_hex, fg_hex, ratio):
    br, bg, bb = _hex_rgb(bg_hex)
    fr, fg, fb = _hex_rgb(fg_hex)
    return (
        int(br * (1.0 - ratio) + fr * ratio),
        int(bg * (1.0 - ratio) + fg * ratio),
        int(bb * (1.0 - ratio) + fb * ratio),
        255,
    )


def _draw_radial_glow(canvas, cx, cy, radius, hex_color, max_alpha=75):
    size = radius * 2
    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(glow)
    r, g, b = _hex_rgb(hex_color)
    steps = 18
    for i in range(steps, 0, -1):
        frac = i / steps
        rad = int(radius * frac)
        alpha = int(max_alpha * ((1.0 - frac) ** 1.6))
        if alpha <= 0:
            continue
        d.ellipse((radius - rad, radius - rad, radius + rad, radius + rad),
                  fill=(r, g, b, alpha))
    canvas.alpha_composite(glow, (cx - radius, cy - radius))


def _slug(name):
    cleaned = re.sub(r"[^0-9A-Za-zА-Яа-яЁё_-]+", "_", str(name or "build")).strip("_")
    return cleaned[:40] or "build"


def render_build_card(detail, perks, palette, icon_resolver=None, analysis=None, output_dir=None):
    bg = _hex_rgb(palette.get("background", "#08090c"))
    surface = _hex_rgb(palette.get("surface", "#13161e"))
    surface_hi = _hex_rgb(palette.get("surfaceHi", "#1d2230"))
    stroke = palette.get("stroke", "#2c3242")
    text_rgb = _hex_rgb(palette.get("text", "#f5f6fa"))
    muted_rgb = _hex_rgb(palette.get("muted", "#a3acb9"))
    accent = palette.get("accent", "#e63946")
    accent_soft = palette.get("accentSoft", "#ff8fa3")

    canvas = Image.new("RGBA", (WIDTH, HEIGHT), bg + (255,))
    draw = ImageDraw.Draw(canvas)

    # Vertical obsidian gradient
    for y in range(HEIGHT):
        t = y / HEIGHT
        r = int(surface_hi[0] * (1 - t) * 0.65 + bg[0] * (0.35 + t * 0.65))
        g = int(surface_hi[1] * (1 - t) * 0.65 + bg[1] * (0.35 + t * 0.65))
        b = int(surface_hi[2] * (1 - t) * 0.65 + bg[2] * (0.35 + t * 0.65))
        draw.line([(0, y), (WIDTH, y)], fill=(r, g, b, 255))

    # Entity atmospheric glow halos + diagonal slashes
    _draw_radial_glow(canvas, 175, 160, 260, accent, max_alpha=95)
    _draw_radial_glow(canvas, WIDTH - 140, 80, 240, accent_soft, max_alpha=45)
    slash_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    sd = ImageDraw.Draw(slash_layer)
    for i in range(5):
        sx = WIDTH - 60 - i * 48
        sd.line([(sx, 0), (sx - 180, 290)], fill=_rgba(accent_soft, 22), width=2)
    canvas.alpha_composite(slash_layer)
    draw = ImageDraw.Draw(canvas)

    # Outer accent rim & top strip
    draw.rectangle([0, 0, WIDTH, 5], fill=_hex_rgb(accent) + (255,))
    draw.rounded_rectangle([24, 24, WIDTH - 24, HEIGHT - 24], radius=20,
                           outline=_rgba(accent, 110), width=2)

    f_role = _load_font(15, bold=True)
    f_title = _load_font(42, bold=True)
    f_label = _load_font(13, bold=True)
    f_body = _load_font(20, bold=True)
    f_perk = _load_font(19, bold=True)
    f_small = _load_font(15, bold=False)

    resolve = icon_resolver or (lambda _k: "")

    # Left Hero Frame
    portrait_box = (56, 62, 228, 234)
    draw.rounded_rectangle(portrait_box, radius=18,
                           fill=surface + (255,), outline=_rgba(accent, 210), width=3)
    if not _paste_icon(canvas, resolve(detail.get("char", "")), portrait_box, pad=8):
        draw.text((142, 148), "DBD", fill=_rgba(accent_soft, 210), font=_load_font(28, True), anchor="mm")

    bg_hex = palette.get("background", "#08090c")
    # Role pill
    side = detail.get("side", "SURVIVOR")
    role_text = "УБИЙЦА" if side == "KILLER" else "ВЫЖИВШИЙ"
    pill_w = int(draw.textlength(role_text, font=f_role)) + 40
    draw.rounded_rectangle([258, 62, 258 + pill_w, 96], radius=17,
                           fill=_mix(bg_hex, accent, 0.22), outline=_mix(bg_hex, accent, 0.78), width=2)
    draw.ellipse([272, 75, 280, 83], fill=_hex_rgb(accent) + (255,))
    draw.text((288, 79), role_text, fill=_hex_rgb(accent_soft) + (255,), font=f_role, anchor="lm")

    # Title
    char_name = str(detail.get("char") or "Персонаж")
    title_lines = _wrap(draw, char_name, f_title, 490, max_lines=1)
    draw.text((258, 134), title_lines[0], fill=text_rgb + (255,), font=f_title, anchor="lm")

    # Power / Item sub-card
    draw.rounded_rectangle([258, 168, 700, 234], radius=12,
                           fill=(10, 12, 18, 195), outline=_rgba(stroke, 220), width=2)
    p_icon_box = (268, 176, 320, 226)
    draw.rounded_rectangle(p_icon_box, radius=9,
                           fill=surface + (255,), outline=_rgba(accent, 140), width=1)
    if not _paste_icon(canvas, resolve(detail.get("power", "")), p_icon_box, pad=4):
        draw.text((294, 201), "ITEM", fill=muted_rgb + (255,), font=_load_font(10, True), anchor="mm")
    p_lbl = "СПОСОБНОСТЬ" if side == "KILLER" else "ПРЕДМЕТ"
    draw.text((334, 187), p_lbl, fill=muted_rgb + (255,), font=f_label, anchor="lm")
    power_txt = _wrap(draw, detail.get("power") or "Не выбрано", f_body, 350, max_lines=1)[0]
    draw.text((334, 212), power_txt, fill=text_rgb + (255,), font=f_body, anchor="lm")

    # Right Add-ons stack
    addons = list(detail.get("addonDetails") or [])
    for idx in range(2):
        ay = 62 + idx * 88
        draw.rounded_rectangle([728, ay, WIDTH - 56, ay + 78], radius=12,
                               fill=surface + (235,), outline=_rgba(stroke, 220), width=2)
        ainfo = addons[idx] if idx < len(addons) else {"name": "Нет аддона", "raw": "", "filled": False}
        abox = (740, ay + 10, 798, ay + 68)
        draw.rounded_rectangle(abox, radius=10,
                               fill=bg + (255,), outline=_rgba(accent if ainfo.get("filled") else stroke, 160), width=2)
        if not (ainfo.get("filled") and _paste_icon(canvas, resolve(ainfo.get("raw", "")), abox, pad=4)):
            draw.text((769, ay + 39), "ADD", fill=muted_rgb + (255,), font=_load_font(11, True), anchor="mm")
        draw.text((814, ay + 24), f"АДДОН {idx + 1}", fill=muted_rgb + (255,), font=f_label, anchor="lm")
        aname = _wrap(draw, ainfo.get("name") or "Нет аддона", f_body, 300, max_lines=1)[0]
        draw.text((814, ay + 50), aname, fill=text_rgb + (255,), font=f_body, anchor="lm")

    # Subtle divider above perks
    draw.line([(56, 268), (WIDTH - 56, 268)], fill=_rgba(accent, 110), width=2)
    draw.text((56, 286), "НАВЫКИ · 4 СЛОТА", fill=muted_rgb + (255,), font=f_label, anchor="lm")
    if detail.get("hasSkin"):
        skin_line = f"ВНЕШНОСТЬ: {detail.get('skin')}"
        skin_line = _wrap(draw, skin_line, f_label, 520, max_lines=1)[0]
        draw.text((WIDTH - 56, 286), skin_line, fill=_hex_rgb(accent_soft) + (255,), font=f_label, anchor="rm")

    # 4 Rotated DBD Perk Diamonds
    slot_w = 258
    gap = 18
    start_x = 56
    card_top = 308
    card_bot = 550
    for i in range(4):
        cx0 = start_x + i * (slot_w + gap)
        cx1 = cx0 + slot_w
        pinfo = perks[i] if i < len(perks) else {"name": "—", "raw": "", "filled": False, "locked": False}
        locked = bool(pinfo.get("locked"))
        rim = "#f59e0b" if locked else accent
        draw.rounded_rectangle([cx0, card_top, cx1, card_bot], radius=16,
                               fill=surface + (245,), outline=_rgba(rim, 220 if locked else 150), width=3 if locked else 2)
        mid_x = (cx0 + cx1) // 2
        mid_y = card_top + 96
        rad = 66
        _draw_radial_glow(canvas, mid_x, mid_y, 82, rim, max_alpha=68)
        draw = ImageDraw.Draw(canvas)
        pts = [(mid_x, mid_y - rad), (mid_x + rad, mid_y), (mid_x, mid_y + rad), (mid_x - rad, mid_y)]
        draw.polygon(pts, fill=bg + (255,), outline=_hex_rgb(rim) + (255,), width=3)
        irad = rad - 8
        ipts = [(mid_x, mid_y - irad), (mid_x + irad, mid_y), (mid_x, mid_y + irad), (mid_x - irad, mid_y)]
        draw.polygon(ipts, outline=_rgba("#fde68a" if locked else accent_soft, 90), width=1)
        icon_box = (mid_x - 46, mid_y - 46, mid_x + 46, mid_y + 46)
        if not (pinfo.get("filled") and _paste_icon(canvas, resolve(pinfo.get("raw", "")), icon_box, pad=2)):
            draw.line([(mid_x, mid_y - 18), (mid_x, mid_y + 18)], fill=_hex_rgb(accent_soft) + (255,), width=3)
            draw.line([(mid_x - 18, mid_y), (mid_x + 18, mid_y)], fill=_hex_rgb(accent_soft) + (255,), width=3)
        pname_lines = _wrap(draw, pinfo.get("name") or "—", f_perk, slot_w - 28, max_lines=2)
        for li, line in enumerate(pname_lines):
            ly = card_top + 186 + li * 23
            draw.text((mid_x, ly), line, fill=text_rgb + (255,), font=f_perk, anchor="mm")

    # Footer: Profile groups / Challenge / Watermark
    footer_parts = []
    if isinstance(analysis, dict):
        groups = [f"{g['name']} ×{g['count']}" for g in (analysis.get("groups") or [])[:3]]
        if groups:
            footer_parts.append("Профиль: " + " · ".join(groups))
        syn_n = len(analysis.get("synergies") or [])
        if syn_n:
            footer_parts.append(f"Синергий: {syn_n}")
    if detail.get("challenge"):
        footer_parts.append("Испытание: " + str(detail["challenge"]))
    footer_left = "  |  ".join(footer_parts) or "Entity / Bloodweb Build Card"
    footer_left = _wrap(draw, footer_left, f_small, 790, max_lines=1)[0]
    draw.text((56, 586), footer_left, fill=muted_rgb + (255,), font=f_small, anchor="lm")
    draw.text((WIDTH - 56, 586), "DBD Randomizer v4.1 · Loadout Studio",
              fill=_hex_rgb(accent_soft) + (255,), font=_load_font(15, True), anchor="rm")

    out_dir = Path(output_dir) if output_dir else Path.cwd() / "exports"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = out_dir / f"dbd_build_{_slug(char_name)}_{stamp}.png"
    canvas.convert("RGB").save(str(out_path), format="PNG", optimize=True)
    return out_path
