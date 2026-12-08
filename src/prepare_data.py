# -*- coding: utf-8 -*-
"""
Нормализация, нарезка на единицы (150-300 слов), дедупликация, статистика.
Вход : data/raw/*.txt   (utf-8 или cp1251 — определяется автоматически)
Выход: data/units.jsonl и reports/data_report.md
Запуск: python -m src.prepare_data
"""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
MIN_WORDS, MAX_WORDS = 150, 300

HEADING = re.compile(r"^(ТОМ|Том|ГЛАВА|Глава)\b.{0,40}$")
VOLUME = re.compile(r"^(ТОМ|Том)\b")


def read_raw(path):
    data = path.read_bytes()
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return data.decode("cp1251"), "cp1251"


def normalize(raw, defects):
    t = raw
    n = t.count("\r\n")
    if n:
        defects["CRLF-переводы строк (Windows)"] += n
    t = t.replace("\r\n", "\n").replace("\r", "\n")
    for ch, name in [("\xa0", "неразрывные пробелы"), ("\u200b", "невидимые символы нулевой ширины"),
                     ("\ufeff", "BOM в начале файла")]:
        n = t.count(ch)
        if n:
            defects[name] += n
            t = t.replace(ch, " " if ch == "\xa0" else "")
    n = len(re.findall(r"\[\d+\]", t))
    if n:
        defects["сноски вида [N] внутри текста"] += n
        t = re.sub(r"\[\d+\]", "", t)
    n = len(re.findall(r"(?m)^[ \t]+(?=\S)", t))
    if n:
        defects["отступы из пробелов в начале строк"] += n
        t = re.sub(r"(?m)^[ \t]+", "", t)
    n = len(re.findall(r" - ", t)) + len(re.findall(r"(?m)^- ", t))
    if n:
        defects["дефис вместо тире (' - ' и '- ' в диалогах)"] += n
        t = t.replace(" - ", " — ")
        t = re.sub(r"(?m)^- ", "— ", t)
    n = len(re.findall(r" {2,}", t))
    if n:
        defects["повторные пробелы"] += n
        t = re.sub(r" {2,}", " ", t)
    lines = t.split("\n")
    n_blank = sum(1 for l in lines if not l.strip())
    if n_blank:
        defects["пустые строки между абзацами"] += n_blank
    lines = [l.strip() for l in lines if l.strip()]
    # служебный текст до первой главы (титул, аннотация)
    for i, l in enumerate(lines):
        if HEADING.match(l) and not VOLUME.match(l) or VOLUME.match(l):
            if i > 0:
                defects["служебный текст до первой главы (строк)"] += i
                lines = lines[i:]
            break
    return lines


def sentences(par):
    parts = re.split(r"(?<=[.!?…])\s+(?=[А-ЯЁA-Z«—\"])", par)
    return [p for p in parts if p]


def to_pieces(par):
    """Абзац как есть, если короткий; иначе режем по предложениям не длиннее MAX_WORDS."""
    if len(par.split()) <= MAX_WORDS:
        return [par]
    pieces, cur = [], []
    for s in sentences(par):
        if cur and len(" ".join(cur + [s]).split()) > MAX_WORDS:
            pieces.append(" ".join(cur))
            cur = []
        cur.append(s)
    if cur:
        pieces.append(" ".join(cur))
    return pieces


def chunk_group(pieces):
    chunks, cur, words = [], [], 0
    for p in pieces:
        w = len(p.split())
        if cur and words + w > MAX_WORDS and words >= MIN_WORDS:
            chunks.append(cur)
            cur, words = [], 0
        cur.append(p)
        words += w
    if cur:
        if words >= MIN_WORDS // 2 or not chunks:
            chunks.append(cur)
        else:
            chunks[-1].extend(cur)
    return ["\n".join(c) for c in chunks]


def build_units(source, lines):
    groups, volume, chapter = {}, "", "начало"
    for l in lines:
        if VOLUME.match(l):
            volume = l
            continue
        if HEADING.match(l):
            chapter = l
            continue
        groups.setdefault(f"{source}|{volume}|{chapter}", []).extend(to_pieces(l))
    units = []
    for g, pieces in groups.items():
        for text in chunk_group(pieces):
            units.append({"source": source, "group": g, "text": text, "n_words": len(text.split())})
    return units


def dedup(units):
    seen, kept, dups = set(), [], 0
    for u in units:
        key = hashlib.md5(re.sub(r"\W+", "", u["text"].lower()).encode()).hexdigest()
        if key in seen:
            dups += 1
            continue
        seen.add(key)
        kept.append(u)
    return kept, dups


def main():
    all_units, defects, encodings = [], Counter(), {}
    for path in sorted(RAW.glob("*.txt")):
        raw, enc = read_raw(path)
        encodings[path.name] = enc
        if enc != "utf-8":
            defects[f"файл не в UTF-8 (cp1251), файлов"] += 1
        lines = normalize(raw, defects)
        all_units += build_units(path.stem, lines)
    total_before = len(all_units)
    units, dups = dedup(all_units)
    for i, u in enumerate(units, 1):
        u["unit_id"] = f"u{i:04d}"
    with open(ROOT / "data" / "units.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for u in units:
            f.write(json.dumps(u, ensure_ascii=False) + "\n")

    words = sorted(u["n_words"] for u in units)
    per_group = Counter(u["group"] for u in units)
    buckets = Counter((w // 50) * 50 for w in words)
    lines = ["# Отчёт о данных", ""]
    lines += [f"- Файлов: {len(encodings)} ({', '.join(f'{k}: {v}' for k, v in encodings.items())})",
              f"- Единиц до дедупликации: {total_before}",
              f"- Дубликатов: {dups} ({100 * dups / max(total_before, 1):.1f}%)",
              f"- Единиц после дедупликации: {len(units)}",
              f"- Слов всего: {sum(words)}",
              f"- Длина единицы (слов): min={words[0]}, median={median(words)}, mean={mean(words):.0f}, "
              f"p90={words[int(0.9 * (len(words) - 1))]}, max={words[-1]}", "",
              "## Найденные дефекты", "", "| Дефект | Сколько |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in defects.most_common()]
    lines += ["", "## Распределение длин (слов)", "", "| Интервал | Единиц |", "|---|---|"]
    lines += [f"| {b}-{b + 49} | {c} |" for b, c in sorted(buckets.items())]
    lines += ["", "## Единиц по группам (главам)", "", "| Группа | Единиц |", "|---|---|"]
    lines += [f"| {g} | {c} |" for g, c in per_group.items()]
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "data_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
