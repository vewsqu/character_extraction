# -*- coding: utf-8 -*-
"""
Анализ ошибок: матрица ошибок + типология + выборка случаев для ручного разбора.

    python -m src.error_analysis                         # лучший подход (improved_lg), 30 случаев
    python -m src.error_analysis --approach baseline --n 30 --seed 1

Вход : data/texts, data/gold, data/predicted/<подход>/
Выход: reports/error_matrix.md   — матрица и сводка по типам ошибок (для отчёта)
       reports/errors_sample.md  — N случаев с контекстом и пустыми полями для ручного разбора
       reports/errors_all.csv    — все ошибки (открывается в Excel)

Типы ошибок определяются автоматически по правилам; «предварительные гипотезы» —
заготовка, которую нужно проверить по контексту и поправить вручную.
"""
import argparse
import csv
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import evaluate  # noqa: E402
from src.approach2 import stem  # noqa: E402
from src.gold_stats import PRONOUNS, mention_type  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

# тип ошибки -> (предварительная гипотеза о причине, вероятный источник)
HYP = {
    "пропуск: местоимение": ("Местоимения NER не размечает; правило привязки не нашло подходящего героя "
                             "в пределах двух предложений или не знает такую форму.", "метод/модель"),
    "пропуск: описательное обозначение": ("Нарицательные существительные («великан», «тётя», «пёс») NER "
                                          "не относит к персонам; часть таких решений — вопрос правил разметки.",
                                          "метод + правила разметки"),
    "пропуск: имя": ("Редкое имя или косвенный падеж не распознан моделью.", "модель"),
    "граница спана": ("Спан модели короче/длиннее разметки: описательные группы, титулы, имена через дефис.",
                      "метод + правила разметки"),
    "группа: местоимение привязано к другому герою": ("Правило «ближайший герой того же рода» ошибается, "
                                                      "когда в сцене несколько героев одного рода.", "метод"),
    "группа: имя в чужой или разбитой группе": ("Однофамильцы или падежные формы одного имени "
                                                "попали в разные группы / в одну группу.", "метод"),
    "ложное: местоимение (в gold не размечено)": ("Местоимение относится к животному, предмету или не "
                                                 "размечено по правилам; возможен пропуск в разметке.",
                                                 "метод/разметка"),
    "ложное: имя, возможно пропущено в gold": ("Такое имя размечено в этом фрагменте в других местах — "
                                              "вероятно, пропуск в разметке.", "разметка"),
    "ложное: не персонаж (место, слово)": ("Модель путает названия мест/организаций и слова с заглавной "
                                          "буквы с именами людей.", "модель"),
}


def context(text, s, e, w=70):
    return (text[max(0, s - w):s] + "[[" + text[s:e] + "]]" + text[e:e + w]).replace("\n", " ")


def pred_is_pronoun(text, meta_type):
    return meta_type == "pronoun" or text.lower().strip() in PRONOUNS


def representative(items, fragment):
    """Имя героя для подписи: первое упоминание-имя, иначе первое по порядку."""
    items = sorted(items)
    for s, e, t in items:
        if t.lower() not in PRONOUNS and mention_type(t, fragment) == "имя":
            return t
    return items[0][2] if items else "?"


def analyze(name, text, gold_chars, pred_chars, errors, matrix, fp_counts):
    gold, pred = evaluate.flatten(gold_chars), evaluate.flatten(pred_chars)
    pred_meta = [m.get("type", "") for c in pred_chars for m in c["mentions"]]
    pairs = evaluate.match(gold, pred, evaluate.overlap)
    p_of_g = dict(pairs)
    matched_pred = set(p_of_g.values())

    c2p, p2c = defaultdict(Counter), defaultdict(Counter)
    for i, j in pairs:
        c2p[gold[i][2]][pred[j][2]] += 1
        p2c[pred[j][2]][gold[i][2]] += 1
    maj_pred = {c: cnt.most_common(1)[0][0] for c, cnt in c2p.items()}
    maj_gold = {p: cnt.most_common(1)[0][0] for p, cnt in p2c.items()}

    g_by_char, p_by_char = defaultdict(list), defaultdict(list)
    for s, e, c, t in gold:
        g_by_char[c].append((s, e, t))
    for s, e, c, t in pred:
        p_by_char[c].append((s, e, t))
    g_rep = {c: representative(v, text) for c, v in g_by_char.items()}
    p_rep = {c: representative(v, text) for c, v in p_by_char.items()}
    gold_stems = {stem(w) for g in gold for w in g[3].replace("-", " ").split() if len(w) >= 3}

    def add(etype, gtype, s, e, extra=""):
        errors.append({"file": name, "type": etype, "mention_type": gtype, "text": text[s:e],
                       "start": s, "end": e, "context": context(text, s, e), "extra": extra})

    for i, (s, e, c, t) in enumerate(gold):
        g_type = mention_type(t, text)
        row = matrix[g_type]
        row["total"] += 1
        if i not in p_of_g:
            row["missed"] += 1
            add({"имя": "пропуск: имя", "местоимение": "пропуск: местоимение"}.get(
                g_type, "пропуск: описательное обозначение"), g_type, s, e, f"герой в gold: {g_rep[c]}")
            continue
        row["found"] += 1
        j = p_of_g[i]
        ps, pe, pc, pt = pred[j]
        if (ps, pe) != (s, e):
            kind = "короче" if (pe - ps) < (e - s) else ("длиннее" if (pe - ps) > (e - s) else "сдвиг")
            add("граница спана", g_type, s, e, f"gold: «{t}» / модель: «{pt}» ({kind})")
        split, merge = pc != maj_pred[c], c != maj_gold[pc]
        if split or merge:
            row["found_bad"] += 1
            et = ("группа: местоимение привязано к другому герою" if g_type == "местоимение"
                  else "группа: имя в чужой или разбитой группе")
            how = " и ".join(x for x in ("разбит" if split else "", "слит с другим" if merge else "") if x)
            add(et, g_type, s, e, f"герой в gold: {g_rep[c]} / группа модели: {p_rep[pc]} ({how})")
        else:
            row["found_ok"] += 1

    for j, (s, e, c, t) in enumerate(pred):
        if j in matched_pred:
            continue
        if pred_is_pronoun(t, pred_meta[j]):
            et = "ложное: местоимение (в gold не размечено)"
        elif {stem(w) for w in t.replace("-", " ").split() if len(w) >= 3} & gold_stems:
            et = "ложное: имя, возможно пропущено в gold"
        else:
            et = "ложное: не персонаж (место, слово)"
        fp_counts[et] += 1
        add(et, "ложное", s, e, f"группа модели: {p_rep[c]}")


def pick(errors, n, seed):
    """Выборка по типам: каждому типу не меньше 3 случаев (если есть), остальное пропорционально."""
    rnd = random.Random(seed)
    by_type = defaultdict(list)
    for e in errors:
        by_type[e["type"]].append(e)
    total = len(errors)
    quota = {t: min(len(v), max(3, round(n * len(v) / total))) for t, v in by_type.items()}
    while sum(quota.values()) > n:
        t = max(quota, key=quota.get)
        if quota[t] <= 3:
            break
        quota[t] -= 1
    chosen = []
    for t, v in by_type.items():
        chosen += rnd.sample(v, quota[t])
    rnd.shuffle(chosen)
    return chosen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--approach", default="improved_lg")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()

    errors, fp_counts = [], Counter()
    matrix = defaultdict(Counter)
    used = 0
    for g in sorted((ROOT / "data" / "gold").glob("*.json")):
        pp = ROOT / "data" / "predicted" / a.approach / g.name
        tp = ROOT / "data" / "texts" / f"{g.stem}.txt"
        if not (pp.exists() and tp.exists()):
            print(f"[пропуск] {g.stem}: нет предсказания или текста")
            continue
        analyze(g.stem, tp.read_text(encoding="utf-8"), json.loads(g.read_text(encoding="utf-8")),
                json.loads(pp.read_text(encoding="utf-8")), errors, matrix, fp_counts)
        used += 1
    if not used:
        sys.exit(f"Нет предсказаний в data/predicted/{a.approach}. Сначала: python run_all.py --approach {a.approach}")

    rows = ["имя", "местоимение", "описание"]
    tot = Counter()
    for r in rows:
        tot.update(matrix[r])
        m = matrix[r]
        assert m["found"] + m["missed"] == m["total"], "ошибка подсчёта"
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)

    md = [f"# Матрица ошибок — подход `{a.approach}`, {used} примеров", "",
          "## 1. Упоминания из разметки: найдены / пропущены / верно ли сгруппированы", "",
          "| Тип упоминания (эвристика) | В gold | Найдено | …из них группа верна | …из них группа неверна | Пропущено | Recall |",
          "|---|---|---|---|---|---|---|"]
    for r, m in [(r, matrix[r]) for r in rows] + [("ИТОГО", tot)]:
        rec = m["found"] / m["total"] if m["total"] else 0
        md.append(f"| {r} | {m['total']} | {m['found']} | {m['found_ok']} | {m['found_bad']} | {m['missed']} | {rec:.2f} |")
    md += ["", "## 2. Ложные срабатывания (найдено моделью, нет в разметке)", "",
           "| Тип | Количество |", "|---|---|"]
    md += [f"| {t} | {c} |" for t, c in fp_counts.most_common()]
    md.append(f"| ИТОГО | {sum(fp_counts.values())} |")

    by_type = Counter(e["type"] for e in errors)
    md += ["", "## 3. Типология ошибок", "",
           "Одно упоминание может дать несколько ошибок (например, и граница, и группа), поэтому сумма "
           "ошибок больше числа проблемных упоминаний.", "",
           "| Тип ошибки | Кол-во | Доля | Предварительная гипотеза (проверьте) | Источник |", "|---|---|---|---|---|"]
    for t, c in by_type.most_common():
        md.append(f"| {t} | {c} | {100 * c / len(errors):.0f}% | {HYP[t][0]} | {HYP[t][1]} |")
    (reports / "error_matrix.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    with open(reports / "errors_all.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["файл", "тип ошибки", "тип упоминания", "текст", "начало", "конец", "контекст", "детали"])
        for e in errors:
            w.writerow([e["file"], e["type"], e["mention_type"], e["text"], e["start"], e["end"],
                        e["context"], e["extra"]])

    sample = pick(errors, a.n, a.seed)
    sm = [f"# Выборка ошибок для ручного разбора ({len(sample)} шт., подход `{a.approach}`)", "",
          "Для каждого случая прочитайте контекст и заполните поля. Нужно разобрать не менее 20.", ""]
    for k, e in enumerate(sample, 1):
        sm += [f"## {k}. {e['type']}  ({e['file']})", f"**Контекст:** …{e['context']}…  ",
               f"**Детали:** {e['extra']}  ",
               f"*Предварительная гипотеза: {HYP[e['type']][0]}*  ",
               "**Согласна с типом:** ☐ да  ☐ нет, тип: ________  ",
               "**Причина (своими словами):** ________  ",
               "**Источник:** ☐ модель  ☐ метод/правила  ☐ данные  ☐ разметка", ""]
    (reports / "errors_sample.md").write_text("\n".join(sm), encoding="utf-8")

    print("\n".join(md))
    print(f"\nВсего ошибок: {len(errors)}. Файлы: reports/error_matrix.md, errors_sample.md ({len(sample)} случаев), errors_all.csv")


if __name__ == "__main__":
    main()
