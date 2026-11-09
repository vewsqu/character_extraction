# -*- coding: utf-8 -*-
"""
evaluate_overlap_notebook.py

Как evaluate_notebook.py, но mention-level метрика считается по ПЕРЕСЕЧЕНИЮ
спанов, а не по точному посимвольному совпадению. Это честнее: если gold
говорит "кучер Селифан" (12-25), а модель нашла "Селифан" (18-25) - это
пересекающиеся спаны, значит, персонаж найден, просто с другой границей.

Печатает ОБЕ метрики - строгую (exact) и мягкую (overlap) - для сравнения.

Использование:
    from evaluate_overlap_notebook import run
    run("gold2.json", "predicted2.json")
"""

import json


def load(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def flatten_mentions(characters):
    flat = []
    for char in characters:
        for m in char["mentions"]:
            flat.append((m["start"], m["end"], char["character_id"], m["text"]))
    return flat


def spans_exact(a, b):
    return a[0] == b[0] and a[1] == b[1]


def spans_overlap(a, b):
    """True, если спаны a и b пересекаются хотя бы одним символом."""
    return a[0] < b[1] and b[0] < a[1]


def compute_f1(gold_flat, pred_flat, match_fn):
    matched_gold = set()
    matched_pred = set()
    for i, g in enumerate(gold_flat):
        for j, p in enumerate(pred_flat):
            if j in matched_pred:
                continue
            if match_fn(g, p):
                matched_gold.add(i)
                matched_pred.add(j)
                break

    tp = len(matched_gold)
    fn = len(gold_flat) - tp
    fp = len(pred_flat) - len(matched_pred)

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    return {
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
        "tp": tp, "fp": fp, "fn": fn,
    }, matched_gold, matched_pred


def run(gold_path, pred_path):
    gold = load(gold_path)
    pred = load(pred_path)

    gold_flat = flatten_mentions(gold)
    pred_flat = flatten_mentions(pred)

    exact, _, _ = compute_f1(gold_flat, pred_flat, spans_exact)
    overlap, matched_gold, matched_pred = compute_f1(gold_flat, pred_flat, spans_overlap)

    print("=== СТРОГАЯ метрика (точное совпадение границ) ===")
    print(f"Precision: {exact['precision']}  Recall: {exact['recall']}  F1: {exact['f1']}")
    print(f"(TP={exact['tp']}, FP={exact['fp']}, FN={exact['fn']})")
    print()
    print("=== МЯГКАЯ метрика (пересечение спанов) ===")
    print(f"Precision: {overlap['precision']}  Recall: {overlap['recall']}  F1: {overlap['f1']}")
    print(f"(TP={overlap['tp']}, FP={overlap['fp']}, FN={overlap['fn']})")
    print()

    # покажем, что именно не нашлось (false negatives) - полезно для карточки
    not_found = [g for i, g in enumerate(gold_flat) if i not in matched_gold]
    print(f"=== Пропущено моделью (первые 15 из {len(not_found)}) ===")
    for g in not_found[:15]:
        print(f"  '{g[3]}' [{g[0]}:{g[1]}]")

    # покажем ложные срабатывания (false positives)
    false_pos = [p for j, p in enumerate(pred_flat) if j not in matched_pred]
    print()
    print(f"=== Ложные срабатывания модели (всего {len(false_pos)}) ===")
    for p in false_pos:
        print(f"  '{p[3]}' [{p[0]}:{p[1]}]")

    return exact, overlap
