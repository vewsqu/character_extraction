# -*- coding: utf-8 -*-
"""Метрики: mention-level P/R/F1 (строго и по пересечению) и grouping accuracy."""
import json


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def flatten(characters):
    return [
        (m["start"], m["end"], c["character_id"], m["text"])
        for c in characters
        for m in c["mentions"]
    ]


def exact(a, b):
    return a[0] == b[0] and a[1] == b[1]


def overlap(a, b):
    return a[0] < b[1] and b[0] < a[1]


def match(gold, pred, fn):
    """Жадно сопоставляет gold и pred. Возвращает список пар индексов."""
    used = set()
    pairs = []
    for i, g in enumerate(gold):
        for j, p in enumerate(pred):
            if j not in used and fn(g, p):
                used.add(j)
                pairs.append((i, j))
                break
    return pairs


def prf(n_gold, n_pred, tp):
    p = tp / n_pred if n_pred else 0.0
    r = tp / n_gold if n_gold else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return round(p, 3), round(r, 3), round(f, 3)


def grouping_accuracy(gold, pred, pairs):
    """Доля gold-персонажей, все найденные упоминания которых попали в ОДНУ pred-группу."""
    by_gold = {}
    for i, j in pairs:
        by_gold.setdefault(gold[i][2], set()).add(pred[j][2])
    if not by_gold:
        return 0.0
    ok = sum(1 for s in by_gold.values() if len(s) == 1)
    return round(ok / len(by_gold), 3)


def run(gold_path, pred_path, verbose=True):
    gold = flatten(load(gold_path))
    pred = flatten(load(pred_path))

    pairs_exact = match(gold, pred, exact)
    pairs_overlap = match(gold, pred, overlap)
    p_e, r_e, f_e = prf(len(gold), len(pred), len(pairs_exact))
    p_o, r_o, f_o = prf(len(gold), len(pred), len(pairs_overlap))
    g_acc = grouping_accuracy(gold, pred, pairs_overlap)

    if verbose:
        print(f"Gold: {len(gold)} упоминаний, Pred: {len(pred)}")
        print(f"СТРОГО   (точные границы): P={p_e} R={r_e} F1={f_e}")
        print(f"МЯГКО    (пересечение)   : P={p_o} R={r_o} F1={f_o}")
        print(f"Grouping accuracy        : {g_acc}")
        found_g = {i for i, _ in pairs_overlap}
        found_p = {j for _, j in pairs_overlap}
        missed = [g for i, g in enumerate(gold) if i not in found_g]
        fps = [p for j, p in enumerate(pred) if j not in found_p]
        print(f"Пропущено ({len(missed)}): " + ", ".join(f"'{m[3]}'" for m in missed[:12]) + (" ..." if len(missed) > 12 else ""))
        print(f"Ложные срабатывания ({len(fps)}): " + ", ".join(f"'{p[3]}'" for p in fps))
    return {"f1_exact": f_e, "f1_overlap": f_o, "p": p_o, "r": r_o, "grouping": g_acc}
