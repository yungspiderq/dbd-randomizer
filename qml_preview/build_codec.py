"""Compact, validated build share codes (DBD4:...) for instant sharing."""
from __future__ import annotations

import base64
import json
import zlib

PREFIX = "DBD4:"
MAX_CODE_LEN = 4096
MAX_INFLATED = 32768


def encode_build(build, *, empty="", no_addons=""):
    if not isinstance(build, dict) or build.get("side") not in ("KILLER", "SURVIVOR"):
        raise ValueError("Сначала создайте билд.")
    side = build["side"]
    char = str(build.get("char") or "").strip()
    if not char:
        raise ValueError("В билде не указан персонаж.")
    raw_skin = build.get("skin")
    skin_id = None
    if isinstance(raw_skin, dict) and type(raw_skin.get("id")) is int and raw_skin["id"] >= 0:
        skin_id = raw_skin["id"]
    payload = {
        "v": 4,
        "s": "K" if side == "KILLER" else "S",
        "c": char,
        "i": "" if build.get("power_or_item") in (None, empty) else str(build.get("power_or_item")),
        "cat": str(build.get("category") or "") if side == "SURVIVOR" else "",
        "a": [
            "" if a in (None, empty, no_addons) else str(a)
            for a in list(build.get("addons") or [])[:2]
        ],
        "p": [
            "" if p in (None, empty) else str(p)
            for p in list(build.get("perks") or [])[:4]
        ],
        "sk": skin_id,
    }
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    compressed = zlib.compress(raw, level=9)
    token = base64.urlsafe_b64encode(compressed).decode("ascii").rstrip("=")
    return PREFIX + token


def decode_build(code, db, core_module):
    if not isinstance(code, str):
        raise ValueError("Некорректный код билда.")
    text = code.strip()
    if not text.startswith(PREFIX):
        raise ValueError("Код должен начинаться с «DBD4:».")
    if len(text) > MAX_CODE_LEN:
        raise ValueError("Код билда слишком длинный.")
    token = text[len(PREFIX):].strip()
    if not token:
        raise ValueError("Пустой код билда.")
    padding = "=" * ((4 - len(token) % 4) % 4)
    try:
        compressed = base64.urlsafe_b64decode((token + padding).encode("ascii"))
        decompressor = zlib.decompressobj()
        inflated = decompressor.decompress(compressed, MAX_INFLATED + 1)
        if len(inflated) > MAX_INFLATED or decompressor.unconsumed_tail:
            raise ValueError("Код билда повреждён или превышает допустимый размер.")
        payload = json.loads(inflated.decode("utf-8"))
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Не удалось прочитать код билда.") from exc

    if not isinstance(payload, dict) or payload.get("v") != 4:
        raise ValueError("Неподдерживаемая версия кода билда.")
    short_side = payload.get("s")
    if short_side not in ("K", "S"):
        raise ValueError("В коде указана неизвестная сторона.")
    side = "KILLER" if short_side == "K" else "SURVIVOR"
    char = payload.get("c")
    if not isinstance(char, str):
        raise ValueError("Некорректное имя персонажа в коде.")

    roster = db["killers"] if side == "KILLER" else db["survivors"]
    if char not in roster:
        raise ValueError(f"Персонаж «{char}» не найден в базе.")

    empty = getattr(core_module, "EMPTY", "—")
    no_addons = getattr(core_module, "NO_ADDONS", "—")

    # Validate perks strictly against this side's DB pool
    valid_perks = set(core_module.all_unique_perks(db, side))
    common_key = "killer_common_perks" if side == "KILLER" else "surv_common_perks"
    valid_perks.update(db.get(common_key, []))
    raw_perks = payload.get("p")
    if not isinstance(raw_perks, list) or len(raw_perks) > 4:
        raise ValueError("Неверный список перков в коде.")
    perks = []
    seen_perks = set()
    for p in raw_perks:
        if p in (None, "", empty):
            perks.append(empty)
            continue
        if not isinstance(p, str) or p not in valid_perks:
            raise ValueError(f"Неизвестный навык в коде: {p}")
        if p in seen_perks:
            raise ValueError("В коде повторяются навыки.")
        seen_perks.add(p)
        perks.append(p)
    while len(perks) < 4:
        perks.append(empty)

    # Validate item/power & addons
    item_raw = payload.get("i") or ""
    cat_raw = payload.get("cat") or ""
    if side == "KILLER":
        kinfo = db["killers"][char]
        power = kinfo.get("power") or empty
        category = ""
        valid_addons = set(kinfo.get("addons") or [])
    else:
        category = ""
        power = empty
        valid_addons = set()
        if item_raw:
            items_db = db.get("survivor_items", {})
            if cat_raw in items_db and item_raw in items_db[cat_raw].get("items", []):
                category = cat_raw
                power = item_raw
                valid_addons = set(items_db[cat_raw].get("addons") or [])
            else:
                for cat, spec in items_db.items():
                    if item_raw in spec.get("items", []):
                        category = cat
                        power = item_raw
                        valid_addons = set(spec.get("addons") or [])
                        break

    raw_addons = payload.get("a")
    if not isinstance(raw_addons, list) or len(raw_addons) > 2:
        raise ValueError("Неверный список аддонов в коде.")
    addons = []
    seen_addons = set()
    for a in raw_addons:
        if a in (None, "", empty, no_addons):
            addons.append(empty)
            continue
        if isinstance(a, str) and a in valid_addons and a not in seen_addons:
            seen_addons.add(a)
            addons.append(a)
        else:
            addons.append(empty)
    while len(addons) < 2:
        addons.append(empty)

    skin = None
    sk = payload.get("sk")
    if type(sk) is int and sk >= 0:
        skins_by_id = getattr(getattr(core_module, "SKINS", None), "SKINS_BY_ID", {}) or {}
        info = skins_by_id.get(sk)
        if isinstance(info, dict):
            skin = {
                "id": sk,
                "name": info.get("name", "?"),
                "display": info.get("name_ru") or info.get("name", "?"),
            }

    return {
        "side": side,
        "char": char,
        "power_or_item": power,
        "category": category,
        "power_is_item": side == "SURVIVOR",
        "addons": addons,
        "perks": perks,
        "forbidden": {},
        "skin": skin,
    }
