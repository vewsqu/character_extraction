# -*- coding: utf-8 -*-
"""
Согласие двух разметок одного текста.

Режим 1 (без папок) — сравнить два конкретных файла:
    python -m src.agreement "data\\annotation\\ex1.txt" "data\\annotation\\ex1  (1).txt"
Режим 2 — сравнить все одноимённые файлы из data/annotation_A и data/annotation_B:
    python -m src.agreement

Если тексты одинаковые (скобки не в счёт), считается F1 одной разметки относительно другой
по позициям (строго и по пересечению). Если тексты различаются, позиции сравнить нельзя:
скрипт покажет первое место расхождения и даст грубую оценку по набору упомянутых слов.
"""
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.annotate_tools import parse  # noqa: E402
from src import evaluate  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def normalize_markup(s):
    """Игнорируем различия, не связанные с разметкой: отступы, повторные пробелы, тире/дефис."""
    s = s.replace("\r\n", "\n")
    s = re.sub(r"(?m)^[ \t]+|[ \t]+$", "", s)
    s = re.sub(r" {2,}", " ", s)
    return s.replace("—", "-").replace("–", "-").strip()


def compare(path_a, path_b):
    ta, ga = parse(normalize_markup(Path(path_a).read_text(encoding="utf-8")), str(path_a))
    tb, gb = parse(normalize_markup(Path(path_b).read_text(encoding="utf-8")), str(path_b))
    fa, fb = evaluate.flatten(ga), evaluate.flatten(gb)
    print(f"A: {path_a} — упоминаний {len(fa)}, персонажей {len(ga)}")
    print(f"B: {path_b} — упоминаний {len(fb)}, персонажей {len(gb)}")
    if ta == tb:
        pe = evaluate.match(fa, fb, evaluate.exact)
        po = evaluate.match(fa, fb, evaluate.overlap)
        f_e = evaluate.prf(len(fa), len(fb), len(pe))[2]
        f_o = evaluate.prf(len(fa), len(fb), len(po))[2]
        print(f"Тексты совпадают. Согласие по позициям: F1 строго={f_e}, F1 по пересечению={f_o}")
        only_a = [fa[i][3] for i in range(len(fa)) if i not in {p[0] for p in po}]
        only_b = [fb[j][3] for j in range(len(fb)) if j not in {p[1] for p in po}]
        print(f"Есть только в A ({len(only_a)}): {only_a[:15]}")
        print(f"Есть только в B ({len(only_b)}): {only_b[:15]}")
        return f_e, f_o
    i = next((k for k in range(min(len(ta), len(tb))) if ta[k] != tb[k]), min(len(ta), len(tb)))
    print("Тексты РАЗЛИЧАЮТСЯ даже после выравнивания пробелов и тире (изменены слова вне скобок), позиции сравнить нельзя.")
    print(f"  первое расхождение на символе {i}:")
    print(f"  A: ...{ta[max(0, i - 25):i + 25]!r}")
    print(f"  B: ...{tb[max(0, i - 25):i + 25]!r}")
    ca = Counter(m[3].lower() for m in fa)
    cb = Counter(m[3].lower() for m in fb)
    common = sum((ca & cb).values())
    p, r = (common / len(fb) if fb else 0), (common / len(fa) if fa else 0)
    f = 2 * p * r / (p + r) if p + r else 0
    print(f"Грубая оценка по набору слов-упоминаний (без позиций): F1≈{f:.3f}")
    return None


def main():
    args = sys.argv[1:]
    if len(args) == 2:
        compare(args[0], args[1])
        return
    a_dir, b_dir = ROOT / "data" / "annotation_A", ROOT / "data" / "annotation_B"
    scores = []
    for pa in sorted(a_dir.glob("*.txt")):
        pb = b_dir / pa.name
        if pb.exists():
            print(f"\n=== {pa.name} ===")
            r = compare(pa, pb)
            if r:
                scores.append(r)
    if scores:
        print(f"\nСреднее согласие: строго={sum(s[0] for s in scores) / len(scores):.3f}, "
              f"по пересечению={sum(s[1] for s in scores) / len(scores):.3f}")
    elif not args:
        print("Нет общих файлов в data/annotation_A и data/annotation_B. "
              "Либо создайте папки, либо запустите: python -m src.agreement ФАЙЛ_A ФАЙЛ_B")


if __name__ == "__main__":
    main()
