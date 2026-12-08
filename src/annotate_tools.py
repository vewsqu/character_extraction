# -*- coding: utf-8 -*-
"""
Разметка прямо в тексте. В файлах data/annotation/NAME.txt вы оборачиваете каждое
упоминание в фигурные скобки с номером персонажа:

    В бричке сидел {1|господин}. Въезд {1|его} не произвёл шума. {2|Слуга} выбежал...

Номер — любой номер персонажа в пределах ЭТОГО файла (1, 2, 3...). Один персонаж = один номер.
Команда сборки превращает разметку в data/texts/NAME.txt (чистый текст) и
data/gold/NAME.json (спаны со смещениями — их считать вручную не нужно).

    python -m src.annotate_tools            # собрать всё из data/annotation
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARK = re.compile(r"\{(\d+)\|([^{}|]+)\}")


def parse(markup, name="?"):
    clean, pos, mentions = [], 0, {}
    stripped = MARK.sub("", markup)
    if "{" in stripped or "}" in stripped or "|" in stripped:
        i = min(stripped.find(c) for c in "{}|" if c in stripped)
        raise ValueError(f"{name}: непарная или неверная скобка около: ...{stripped[max(0, i - 30):i + 30]!r}")
    out_len = 0
    for m in MARK.finditer(markup):
        before = markup[pos:m.start()]
        clean.append(before)
        out_len += len(before)
        text = m.group(2)
        mentions.setdefault(int(m.group(1)), []).append(
            {"text": text, "start": out_len, "end": out_len + len(text), "type": "PER"})
        clean.append(text)
        out_len += len(text)
        pos = m.end()
    clean.append(markup[pos:])
    gold = [{"character_id": cid - 1, "mentions": ms} for cid, ms in sorted(mentions.items())]
    return "".join(clean), gold


def to_markup(text, gold):
    spans = sorted(((m["start"], m["end"], c["character_id"] + 1) for c in gold for m in c["mentions"]))
    out, pos = [], 0
    for s, e, cid in spans:
        out.append(text[pos:s])
        out.append("{%d|%s}" % (cid, text[s:e]))
        pos = e
    out.append(text[pos:])
    return "".join(out)


def build():
    ann = ROOT / "data" / "annotation"
    (ROOT / "data" / "texts").mkdir(exist_ok=True)
    (ROOT / "data" / "gold").mkdir(exist_ok=True)
    ok = 0
    for path in sorted(ann.glob("*.txt")):
        try:
            text, gold = parse(path.read_text(encoding="utf-8"), path.name)
        except ValueError as e:
            print("ОШИБКА:", e)
            continue
        if not gold:
            print(f"{path.name}: ещё не размечен (нет скобок {{N|...}}) — пропускаю")
            continue
        (ROOT / "data" / "texts" / path.name).write_text(text, encoding="utf-8", newline="\n")
        (ROOT / "data" / "gold" / f"{path.stem}.json").write_text(
            json.dumps(gold, ensure_ascii=False, indent=2), encoding="utf-8")
        n = sum(len(c["mentions"]) for c in gold)
        print(f"{path.name}: персонажей {len(gold)}, упоминаний {n}")
        ok += 1
    print(f"Собрано файлов: {ok}")


if __name__ == "__main__":
    build()
