# -*- coding: utf-8 -*-
"""
Статистика по разметке: сколько единиц, персонажей, упоминаний и каких типов
(имя / местоимение / описание — эвристика, приблизительно).
    python -m src.gold_stats
"""
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRONOUNS = {"он", "она", "оно", "они", "его", "её", "ее", "им", "ими", "их", "ему", "ей", "ним", "ней",
            "нём", "нем", "него", "неё", "нее", "ними", "ней", "ею", "себя", "себе", "собой"}


def mention_type(text, fragment_text):
    low = text.lower().strip()
    if low in PRONOUNS:
        return "местоимение"
    words_in_text = set(re.findall(r"\w+", fragment_text))  # регистр сохраняем
    for tok in re.findall(r"\w+", text):
        # имя = слово с заглавной, строчной формы которого нет в тексте
        if tok[0].isupper() and tok.lower() not in words_in_text:
            return "имя"
    return "описание"


def main():
    types, per_char, n_units, n_chars = Counter(), [], 0, 0
    for g in sorted((ROOT / "data" / "gold").glob("*.json")):
        text = (ROOT / "data" / "texts" / f"{g.stem}.txt").read_text(encoding="utf-8")
        gold = json.loads(g.read_text(encoding="utf-8"))
        n_units += 1
        n_chars += len(gold)
        for c in gold:
            per_char.append(len(c["mentions"]))
            for m in c["mentions"]:
                types[mention_type(m["text"], text)] += 1
    total = sum(types.values())
    print(f"Размеченных единиц: {n_units}, персонажей: {n_chars}, упоминаний: {total}")
    for t, c in types.most_common():
        print(f"  {t}: {c} ({100 * c / max(total, 1):.0f}%)")
    if per_char:
        print(f"Упоминаний на персонажа: среднее {sum(per_char) / len(per_char):.1f}, максимум {max(per_char)}")


if __name__ == "__main__":
    main()
