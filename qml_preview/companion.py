"""Offline build analysis and complete searchable catalog over the existing DB.

Rules are curated, not win-rate predictions. Unclassified perks remain neutral.
"""
from collections import Counter
from itertools import combinations

from perk_cards import perk_info

GROUPS = {
    "SURVIVOR": {
        "Истощение": ("Спринтер", "Гибкость", "Ловкое приземление", "Крепкий орешек", "На волю", "Драматургия", "Ударный забег", "Крушитель"),
        "Погоня": ("Уникальная возможность", "Потанцуй со мной", "Устойчивость", "Закалка", "Крушитель", "Запасной игрок", "Решающий удар"),
        "Ремонт": ("Дежавю", "Прояви себя", "Устойчивость", "Потенциальная энергия", "Техник", "Полная сосредоточенность", "Выдержка"),
        "Лечение": ("Познания в ботанике", "Сам себе доктор", "Сострадание", "Эмпатическая связь", "Мы справимся", "Отчаянные меры", "Самоучка", "Дар: круг исцеления", "Дар: экспонента", "Кровавый договор", "Второе дыхание"),
        "Скрытность": ("Быстрый и тихий", "Железная воля", "Городской бег", "Легковес", "Искажение", "Дар: уход в тень", "Спокойствие духа", "Легкоступ"),
        "Спасение": ("Общая травма", "Одолженное время", "Нянька", "Освобождение", "Решающий удар", "Ради людей", "Мы будем жить вечно", "Несокрушимый", "Запасной игрок", "Второе дыхание"),
        "Финал": ("Адреналин", "Надежда", "Проснись", "Никто не остался позади", "Оставленный позади"),
        "Предметы": ("Лучший подарок на свете", "Строим на века", "Уроки улиц", "Туз в рукаве", "Мародерское чутье", "Аптекарь"),
        "Информация": ("Связь", "Сострадание", "Тревога", "Кровные узы", "Уникальная возможность", "Дар: освещение", "Детективное чутье"),
    },
    "KILLER": {
        "Контроль генераторов": ("Смешные дела", "Смешливый шут", "Чертик из табакерки", "Порча: погибель", "Секущий крюк: резонанс боли", "Мрачные объятья", "Безжалостный шторм", "Соленое море", "Угасающий свет", "Танатофобия", "Вмешательство скверны", "Выброс", "Подрыв", "Перегрузка", "Мертвая хватка", "Разлад", "Секущий крюк: щербатый компас", "Порча: пентименто"),
        "Поиск": ("Барбекю и чили", "Зов медсестры", "Шепоты", "Сумеречные шпионы", "Явление мрака", "Секущий крюк: пучина ярости", "Наблюдение", "Преследователь-убийца", "Порча: игрушка", "Выбор за тобой"),
        "Погоня": ("Розыгрыш", "Оставьте лучшее напоследок", "Поиграть со своей жертвой", "Растворение", "Оглушительный гром", "Ярость духа", "Стойкий", "Безумное упорство", "Порча: благоволение крови", "Порча: контроль толпы"),
        "Лечение": ("Клоунофобия", "Небрежный мясник", "Зов медсестры", "Танатофобия", "Секущий крюк: дар боли", "Тлетворное касание"),
        "Финал": ("Череда убийств", "Порча: никому не скрыться от смерти", "Помни меня", "Кровавый смотритель", "Ненависть", "Выхода нет"),
    },
}
PAIRS = {
    "SURVIVOR": (
        ("Сам себе доктор", "Познания в ботанике", "Самолечение получает поддержку от навыка на скорость лечения."),
        ("Мы справимся", "Сострадание", "После спасения можно быстро лечить раненых союзников, которых помогает найти аура."),
        ("Быстрый и тихий", "Потанцуй со мной", "Быстрое преодоление препятствия может одновременно скрыть звук и следы."),
        ("Надежда", "Адреналин", "Оба навыка помогают в финальной фазе матча."),
        ("Строим на века", "Уроки улиц", "Восстановление зарядов и экономия предметов поддерживают длительное использование."),
        ("Уникальная возможность", "Потанцуй со мной", "Маршрут к окнам и палетам идеально сочетается со скрытием следов после прыжка."),
        ("Дежавю", "Прояви себя", "Ускоренный выбор трёх генераторов и бонус скорости ремонта в команде."),
    ),
    "KILLER": (
        ("Небрежный мясник", "Зов медсестры", "Замедление лечения обычными атаками увеличивает окно для обнаружения лечащихся выживших."),
        ("Мрачные объятья", "Секущий крюк: резонанс боли", "Оба навыка вознаграждают подвешивание разных выживших и создают давление на генераторы."),
        ("Наблюдение", "Порча: погибель", "Автоматическая регрессия может помогать отслеживать возобновление ремонта."),
        ("Стойкий", "Ярость духа", "Сокращённое оглушение и мгновенное разрушение палеты превращают стан в бесплатный удар."),
        ("Порча: игрушка", "Порча: пентименто", "Очищенные тотемы забвения превращаются в топливо для замедления ремонта через «Пентименто»."),
        ("Преследователь-убийца", "Барбекю и чили", "Удлиняет показ аур после подвешивания и даёт ранний старт в начале матча."),
        ("Выхода нет", "Кровавый смотритель", "Блокировка рычагов ворот затягивает эндгейм и упрощает активацию «Кровавого смотрителя»."),
        ("Соленое море", "Перегрузка", "Двойное наказание за попытки выживших спасти сильно повреждённый генератор."),
    ),
}
ARCHETYPES = {
    "KILLER": (
        {"key": "any", "label": "Любой", "groups": ()},
        {"key": "gen_control", "label": "Ген-контроль", "groups": ("Контроль генераторов",)},
        {"key": "chase", "label": "Погоня", "groups": ("Погоня",)},
        {"key": "info", "label": "Ауры и поиск", "groups": ("Поиск",)},
        {"key": "anti_heal", "label": "Анти-хил", "groups": ("Лечение",)},
        {"key": "hex", "label": "Порчи", "groups": ("__HEX__",)},
        {"key": "endgame", "label": "Эндгейм", "groups": ("Финал",)},
    ),
    "SURVIVOR": (
        {"key": "any", "label": "Любой", "groups": ()},
        {"key": "gen_rush", "label": "Генраш", "groups": ("Ремонт",)},
        {"key": "chase", "label": "Лупинг", "groups": ("Истощение", "Погоня")},
        {"key": "medic", "label": "Медик", "groups": ("Лечение", "Спасение")},
        {"key": "stealth", "label": "Стелс и инфо", "groups": ("Скрытность", "Информация")},
        {"key": "endgame", "label": "Финал / Вещи", "groups": ("Финал", "Предметы")},
    ),
}


def archetype_perks(db, side, archetype_key):
    """Return sorted valid perk names in ``db`` belonging to an archetype."""
    if not archetype_key or archetype_key == "any" or side not in ARCHETYPES:
        return []
    spec = next((a for a in ARCHETYPES[side] if a["key"] == archetype_key), None)
    if not spec:
        return []
    chars = db.get("killers" if side == "KILLER" else "survivors", {})
    common = db.get("killer_common_perks" if side == "KILLER" else "surv_common_perks", [])
    valid = set(common)
    for info in chars.values():
        valid.update(info.get("perks", []) if isinstance(info, dict) else info)
    wanted = set()
    for group in spec["groups"]:
        if group == "__HEX__":
            wanted.update(n for n in valid if n.startswith("Порча:"))
        else:
            wanted.update(GROUPS.get(side, {}).get(group, ()))
    return sorted(n for n in wanted if n in valid)


def key(value):
    return " ".join("".join(c if c.isalnum() else " " for c in str(value or "").casefold().replace("ё", "е")).split())


def tags(side, name):
    found = [group for group, names in GROUPS.get(side, {}).items() if name in names]
    if side == "KILLER" and str(name or "").startswith("Порча:") and "Порчи" not in found:
        found.append("Порчи")
    if side == "SURVIVOR" and str(name or "").startswith("Дар:") and "Дары" not in found:
        found.append("Дары")
    return found


def analyze(db, build, empty=()):
    b = build or {}
    side = b.get("side", "")
    names = [n for n in b.get("perks", []) if n and n not in empty]
    counts = Counter(t for n in names for t in tags(side, n))
    warnings, synergy = [], []
    if len(names) != len(set(names)):
        warnings.append("В билде повторяются навыки.")
    if b and len(names) < 4:
        warnings.append("Заполнено меньше четырёх слотов навыков.")
    for n in names:
        if not perk_info(db, side, n)["found"]:
            warnings.append("Навык отсутствует в каталоге этой стороны: " + n)
    if side == "SURVIVOR" and counts["Истощение"] > 1:
        warnings.append("Несколько навыков истощения: общее состояние может помешать использовать их подряд. Это не делает комбинацию автоматически плохой.")
    for a, c, note in PAIRS.get(side, ()):
        if a in names and c in names:
            synergy.append(a + " + " + c + " — " + note)
    if side == "SURVIVOR" and "Без сожаления" in names:
        for n in ("Сам себе доктор", "Внутренняя сила"):
            if n in names:
                warnings.append(n + " не поможет восстановить здоровье при «Без сожаления».")
    if side == "KILLER" and "Порча: погибель" in names and "Чертик из табакерки" in names:
        warnings.append("Пока «Погибель» активна, её автоматическая регрессия ограничивает ручное повреждение генераторов для «Чертика из табакерки».")
    pool = db.get("killers", {}).get(b.get("char"), {}).get("addons", []) if side == "KILLER" else db.get("survivor_items", {}).get(b.get("category"), {}).get("addons", [])
    for addon in b.get("addons", []):
        if addon and addon not in empty and addon not in pool:
            warnings.append("Аддон не найден в пуле выбранного персонажа или предмета: " + addon)
    return {"hasBuild": bool(b), "character": b.get("char", ""), "filled": len(names),
            "classified": sum(bool(tags(side, n)) for n in names),
            "groups": [{"name": n, "count": v} for n, v in counts.most_common()],
            "perks": [{"name": n, "tags": ", ".join(tags(side, n)) or "Нет ручной классификации"} for n in names],
            "synergies": synergy, "warnings": warnings}


def catalog(db, side, kind, query="", page=0, size=30, playable=lambda names: names):
    if side not in ("KILLER", "SURVIVOR"):
        return {"rows": [], "total": 0, "page": 0, "pages": 1}
    chars = db.get("killers" if side == "KILLER" else "survivors", {})
    rows = []
    def add(name, owner="", category="", detail="", icon=None):
        rows.append({"name": name, "owner": owner, "category": category,
                     "detail": detail, "icon": icon or name, "kind": kind, "side": side})
    if kind == "characters":
        for name, info in chars.items():
            perks = info.get("perks", []) if isinstance(info, dict) else info
            power = info.get("power", "") if isinstance(info, dict) else ""
            add(name, "", power, ("Сила: " + power + "\n" if power else "") + "Навыки: " + ", ".join(perks))
    elif kind == "perks":
        common = db.get("killer_common_perks" if side == "KILLER" else "surv_common_perks", [])
        names = set(common)
        for info in chars.values():
            names.update(info.get("perks", []) if isinstance(info, dict) else info)
        for name in names:
            info = perk_info(db, side, name)
            add(name, info["owner"], info["kind"], info["description"])
    elif kind == "addons":
        pools = chars if side == "KILLER" else db.get("survivor_items", {})
        for owner, info in pools.items():
            for name in set(playable(info.get("addons", []))):
                add(name, owner if side == "KILLER" else "", "" if side == "KILLER" else owner)
    elif kind == "items" and side == "SURVIVOR":
        for category, info in db.get("survivor_items", {}).items():
            for name in info.get("items", []):
                add(name, "", category, "Категория: " + category + "\nСовместимых аддонов: " + str(len(info.get("addons", []))))
    needle = key(query)
    rows = [r for r in rows if not needle or needle in key(" ".join((r["name"], r["owner"], r["category"])))]
    rows.sort(key=lambda r: (key(r["name"]), key(r["owner"]), key(r["category"])))
    total = len(rows)
    pages = max(1, (total + size - 1) // size)
    page = max(0, min(int(page), pages - 1))
    return {"rows": rows[page * size:(page + 1) * size], "total": total, "page": page, "pages": pages}
