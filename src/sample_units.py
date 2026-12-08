# -*- coding: utf-8 -*-
"""
Два режима.
1) Выборка единиц для разметки (по умолчанию 20 из части val, разные главы):
     python -m src.sample_units --n 20 --split val --seed 42
   Создаёт data/annotation/<unit_id>.txt (чистый текст, который вы размечаете).
   Уже существующие файлы НЕ перезаписываются.
2) Проверка глазами 10 случайных единиц из всех данных:
     python -m src.sample_units --eyeball 10 --seed 7
   Печатает единицы и создаёт шаблон reports/eyeball.md для заметок.
"""
import argparse
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_units():
    return [json.loads(l) for l in open(ROOT / "data" / "units.jsonl", encoding="utf-8")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--split", default="val", choices=["train", "val", "test"])
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--eyeball", type=int, default=0)
    a = ap.parse_args()
    units = load_units()
    rnd = random.Random(a.seed)

    if a.eyeball:
        pick = rnd.sample(units, a.eyeball)
        rows = ["# Просмотр 10 случайных единиц глазами", "",
                "Для каждой: что нашли (мусор, обрывы, склейки, странные символы)?", ""]
        for u in pick:
            print(f"\n===== {u['unit_id']} | {u['group']} | {u['n_words']} слов =====\n{u['text']}")
            rows += [f"## {u['unit_id']} ({u['group']})", "Что нашли: ", ""]
        (ROOT / "reports" / "eyeball.md").write_text("\n".join(rows), encoding="utf-8")
        print("\nШаблон заметок: reports/eyeball.md")
        return

    splits = json.loads((ROOT / "data" / "splits.json").read_text(encoding="utf-8"))
    pool = [u for u in units if splits[u["unit_id"]] == a.split]
    by_group = {}
    for u in pool:
        by_group.setdefault(u["group"], []).append(u)
    for g in by_group.values():
        rnd.shuffle(g)
    order = list(by_group)
    rnd.shuffle(order)
    picked = []
    while len(picked) < a.n and any(by_group.values()):  # по кругу по главам — для разнообразия
        for g in order:
            if by_group[g] and len(picked) < a.n:
                picked.append(by_group[g].pop())
    out = ROOT / "data" / "annotation"
    out.mkdir(parents=True, exist_ok=True)
    for u in picked:
        path = out / f"{u['unit_id']}.txt"
        if path.exists():
            print(f"[пропуск, уже есть] {path.name}")
            continue
        path.write_text(u["text"] + "\n", encoding="utf-8", newline="\n")
        print(f"[создан] {path.name}  ({u['group'].split('|', 1)[1]}, {u['n_words']} слов)")


if __name__ == "__main__":
    main()
