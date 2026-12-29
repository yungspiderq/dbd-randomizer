"""Live OBS Browser Source & Text GDI+ overlay exporter."""
from __future__ import annotations

import base64
import html
import json
from pathlib import Path


def _data_uri(path_str):
    if not path_str:
        return ""
    p = Path(path_str)
    if not p.is_file():
        return ""
    try:
        raw = p.read_bytes()
        if len(raw) > 512_000:
            return ""
        mime = "image/png" if p.suffix.lower() == ".png" else "image/webp" if p.suffix.lower() == ".webp" else "image/jpeg"
        return f"data:{mime};base64," + base64.b64encode(raw).decode("ascii")
    except OSError:
        return ""


def write_obs_files(output_dir, detail, perks, palette, icon_resolver=None):
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    resolve = icon_resolver or (lambda _k: "")

    char = str(detail.get("char") or "")
    side = str(detail.get("side") or "")
    power = str(detail.get("power") or "")
    addons = [a.get("name", "") for a in (detail.get("addonDetails") or []) if a.get("filled")]
    perk_names = [p.get("name", "") for p in (perks or []) if p.get("filled")]
    challenge = str(detail.get("challenge") or "")

    # 1. Plain-text file for OBS Text (GDI+)
    lines = [char]
    if power:
        lines.append(power + (" — " + " / ".join(addons) if addons else ""))
    if perk_names:
        lines.append(" • ".join(perk_names))
    if challenge:
        lines.append("Челлендж: " + challenge)
    (out_dir / "current_build.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 2. Structured JSON for custom stream bots / widgets
    payload = {
        "char": char,
        "side": side,
        "power": power,
        "addons": addons,
        "perks": perk_names,
        "skin": str(detail.get("skin") or ""),
        "challenge": challenge,
    }
    (out_dir / "current_build.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 3. Transparent self-contained Browser Source HTML
    accent = str(palette.get("accent") or "#e63946")
    accent_soft = str(palette.get("accentSoft") or "#ff8fa3")
    bg = str(palette.get("surface") or "#13161e")
    text = str(palette.get("text") or "#f5f6fa")
    muted = str(palette.get("muted") or "#a3acb9")

    perk_cards_html = []
    for p in list(perks or [])[:4]:
        name = html.escape(str(p.get("name") or "—"))
        uri = _data_uri(resolve(p.get("raw", ""))) if p.get("filled") else ""
        icon_tag = f'<img src="{uri}" alt="{name}">' if uri else '<span>+</span>'
        cls = "diamond locked" if p.get("locked") else "diamond"
        perk_cards_html.append(
            f'<div class="perk"><div class="{cls}"><div class="inner">{icon_tag}</div></div>'
            f'<div class="pname">{name}</div></div>'
        )

    role_label = "УБИЙЦА" if side == "KILLER" else "ВЫЖИВШИЙ"
    challenge_html = (
        f'<div class="challenge">Челлендж: {html.escape(challenge)}</div>' if challenge else ""
    )
    doc = f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta http-equiv="refresh" content="2">
<title>DBD Randomizer OBS Overlay</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ background: transparent; font-family: "Segoe UI", system-ui, sans-serif; color: {text}; padding: 12px; }}
  .card {{
    display: inline-block; min-width: 560px; max-width: 720px;
    background: linear-gradient(160deg, {bg}e8, #08090ce8);
    border: 1px solid {accent}88; border-left: 4px solid {accent};
    border-radius: 14px; padding: 14px 18px;
    box-shadow: 0 10px 28px rgba(0,0,0,0.48);
  }}
  .top {{ display: flex; justify-content: space-between; align-items: baseline; gap: 12px; margin-bottom: 12px; }}
  .char {{ font-size: 22px; font-weight: 800; }}
  .role {{ font-size: 10px; font-weight: 700; letter-spacing: 1px; color: {accent_soft}; background: {accent}28; border: 1px solid {accent}88; padding: 3px 9px; border-radius: 999px; }}
  .power {{ font-size: 12px; color: {muted}; margin-top: 2px; }}
  .perks {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; align-items: start; }}
  .perk {{ display: flex; flex-direction: column; align-items: center; text-align: center; gap: 8px; }}
  .diamond {{
    width: 62px; height: 62px; transform: rotate(45deg);
    background: #0b0d12; border: 2px solid {accent};
    display: flex; align-items: center; justify-content: center;
    box-shadow: 0 0 16px {accent}44; margin: 10px 0 6px;
  }}
  .diamond.locked {{ border-color: #f59e0b; box-shadow: 0 0 16px #f59e0b55; }}
  .diamond .inner {{ transform: rotate(-45deg); width: 46px; height: 46px; display: flex; align-items: center; justify-content: center; }}
  .diamond img {{ max-width: 46px; max-height: 46px; object-fit: contain; }}
  .diamond span {{ color: {accent_soft}; font-weight: 700; font-size: 20px; }}
  .pname {{ font-size: 11px; font-weight: 700; line-height: 1.25; text-shadow: 0 1px 4px #000; }}
  .challenge {{ margin-top: 10px; padding-top: 8px; border-top: 1px solid #ffffff1a; font-size: 11px; color: {accent_soft}; }}
</style>
</head>
<body>
  <div class="card">
    <div class="top">
      <div>
        <div class="char">{html.escape(char)}</div>
        <div class="power">{html.escape(power)}{html.escape(" · " + " / ".join(addons) if addons else "")}</div>
      </div>
      <div class="role">{role_label}</div>
    </div>
    <div class="perks">{"".join(perk_cards_html)}</div>
    {challenge_html}
  </div>
</body>
</html>
"""
    overlay_path = out_dir / "overlay.html"
    overlay_path.write_text(doc, encoding="utf-8")
    return overlay_path
