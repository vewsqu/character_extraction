# -*- coding: utf-8 -*-
"""
Прогон baseline на всех размеченных примерах (data/gold/*.json) + метрики + запись в журнал.
В PyCharm: правый клик -> Run 'run_all'. Параметры: Run -> Edit Configurations -> Parameters.
    --split val       только примеры из части val (по splits.json)
    --note "текст"    пометка в журнале экспериментов
"""
import argparse
import csv
import json
import platform
from datetime import datetime
from pathlib import Path

from src import extract_characters, approach2, evaluate

ROOT = Path(__file__).parent
TEXTS, GOLD, PRED = ROOT / "data" / "texts", ROOT / "data" / "gold", ROOT / "data" / "predicted"
LOG = ROOT / "experiments" / "log.csv"
SEED_INFO = "детерминированно (seed не нужен)"
SM, LG = "ru_core_news_sm", "ru_core_news_lg"
APPROACHES = {  # название -> (функция извлечения, модель, описание для журнала)
    "baseline": (lambda i, o: extract_characters.run(i, o), SM, "1: spaCy PER + группировка по слову"),
    "improved": (lambda i, o: approach2.run(i, o, SM), SM, "2: spaCy sm + правила (фильтры, титулы, леммы, местоимения)"),
    "improved_lg": (lambda i, o: approach2.run(i, o, LG), LG, "3: spaCy lg + те же правила"),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["train", "val", "test"])
    ap.add_argument("--approach", choices=list(APPROACHES), default="baseline")
    ap.add_argument("--note", default="")
    a = ap.parse_args()

    names = sorted(p.stem for p in GOLD.glob("*.json"))
    if a.split:
        splits = json.loads((ROOT / "data" / "splits.json").read_text(encoding="utf-8"))
        names = [n for n in names if splits.get(n) == a.split]
    extract, model_name, label = APPROACHES[a.approach]
    pred_dir = PRED / a.approach
    pred_dir.mkdir(parents=True, exist_ok=True)
    results, named = [], []
    for n in names:
        print(f"\n=== {n} ===")
        extract(TEXTS / f"{n}.txt", pred_dir / f"{n}.json")
        r = evaluate.run(GOLD / f"{n}.json", pred_dir / f"{n}.json")
        results.append(r)
        named.append((n, r))
    if not results:
        print("Нет размеченных примеров для запуска.")
        return

    k = len(results)
    avg = {m: sum(r[m] for r in results) / k for m in ("f1_exact", "f1_overlap", "grouping", "p", "r")}
    print(f"\n=== СРЕДНЕЕ по {k} примерам ===")
    print(f"Mention F1 (строго): {avg['f1_exact']:.3f}\nMention F1 (мягко) : {avg['f1_overlap']:.3f}\n"
          f"Precision (мягко)  : {avg['p']:.3f}\nRecall (мягко)     : {avg['r']:.3f}\n"
          f"Grouping accuracy  : {avg['grouping']:.3f}")
    by_src = {}
    for n, r in named:
        by_src.setdefault(n.split("_")[0] if "_" in n else "прочее", []).append(r)
    if len(by_src) > 1:
        print("\n=== По источникам (префикс имени файла до '_') ===")
        for src, rs in sorted(by_src.items()):
            m = lambda key: sum(x[key] for x in rs) / len(rs)
            print(f"{src:10} примеров={len(rs):2}  F1 строго={m('f1_exact'):.3f}  F1 мягко={m('f1_overlap'):.3f}  "
                  f"P={m('p'):.3f}  R={m('r'):.3f}  grouping={m('grouping'):.3f}")

    LOG.parent.mkdir(exist_ok=True)
    info = extract_characters.model_info(model_name)
    new = not LOG.exists()
    with open(LOG, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["время", "подход", "часть", "примеров", "F1_строго", "F1_мягко", "grouping",
                        "spacy", "модель", "python", "seed", "заметка"])
        w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M"), label,
                    a.split or "все размеченные", k, f"{avg['f1_exact']:.3f}", f"{avg['f1_overlap']:.3f}",
                    f"{avg['grouping']:.3f}", info["spacy"], info["model"], platform.python_version(),
                    SEED_INFO, a.note])
    print(f"Запись добавлена в {LOG.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
