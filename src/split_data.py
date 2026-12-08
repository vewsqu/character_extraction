# -*- coding: utf-8 -*-
"""
Разделение на train / val / test ПО ГРУППАМ (главам), а не по отдельным единицам —
иначе имена персонажей и сцены «утекают» между частями. Seed и пропорции фиксированы.
Выход: data/splits.json и reports/split_report.md
Запуск: python -m src.split_data
"""
import json
import random
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED = 42
TARGET = {"test": 0.2, "val": 0.2}  # остальное — train


def main():
    units = [json.loads(l) for l in open(ROOT / "data" / "units.jsonl", encoding="utf-8")]
    by_group = {}
    for u in units:
        by_group.setdefault(u["group"], []).append(u["unit_id"])
    groups = sorted(by_group)
    random.Random(SEED).shuffle(groups)

    n = len(units)
    assign, counts = {}, Counter()
    for g in groups:
        if counts["test"] < TARGET["test"] * n:
            part = "test"
        elif counts["val"] < TARGET["val"] * n:
            part = "val"
        else:
            part = "train"
        assign[g] = part
        counts[part] += len(by_group[g])

    splits = {uid: assign[g] for g, ids in by_group.items() for uid in ids}
    # проверка утечки: ни одна группа не должна оказаться в двух частях
    parts_per_group = {}
    for u in units:
        parts_per_group.setdefault(u["group"], set()).add(splits[u["unit_id"]])
    assert all(len(p) == 1 for p in parts_per_group.values()), "УТЕЧКА: группа в нескольких частях!"

    (ROOT / "data" / "splits.json").write_text(json.dumps(splits, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = ["# Разделение выборки", "", f"- seed = {SEED}, делили по группам (главам)",
             "- Проверка утечки: ни одна группа не попала в две части — OK", "",
             "| Часть | Единиц | Доля | Групп |", "|---|---|---|---|"]
    for part in ("train", "val", "test"):
        gs = [g for g, p in assign.items() if p == part]
        lines.append(f"| {part} | {counts[part]} | {100 * counts[part] / n:.0f}% | {len(gs)} |")
    lines += ["", "Тестовая часть откладывается: на ней только финальное сравнение подходов."]
    (ROOT / "reports" / "split_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
