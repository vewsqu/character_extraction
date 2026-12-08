# -*- coding: utf-8 -*-
"""
Подход 2: spaCy NER + правила (без обучения).
Доработки относительно baseline:
  1. Фильтр ложных срабатываний: сущность должна содержать существительное/имя собственное,
     начинаться с заглавной буквы и не быть во множественном числе (группы «Дурсли» не размечаем).
  2. Границы: слева добавляем титул/роль («мистер», «кучер»), справа достраиваем имена через дефис
     («Волан-де-Морт»).
  3. Группировка по основе слова (отбрасывая падежные окончания) + запрет слить персонажей разного рода.
  4. Местоимения 3-го лица (он, его, ему…) привязываем к ближайшему подходящему по роду персонажу
     не дальше двух предложений назад.
Логика в improve(doc) не импортирует spaCy — её можно тестировать на заглушках (tests/test_approach2.py).
"""
import json
import re

TITLES = {"мистер", "миссис", "мисс", "мадам", "сэр", "профессор", "доктор", "директор", "дядя", "тётя",
          "тетя", "дядюшка", "тетушка", "кучер", "лакей", "капитан", "господин", "госпожа", "барин",
          "лорд", "леди", "офицер", "судья", "лесничий"}
# поверхностные формы местоимений 3-го лица -> род
PRON = {"он": "Masc", "его": "Masc", "ему": "Masc", "им": "Masc", "нём": "Masc", "нем": "Masc",
        "него": "Masc", "нему": "Masc", "ним": "Masc", "она": "Fem", "её": "Fem", "ее": "Fem",
        "ей": "Fem", "ней": "Fem", "неё": "Fem", "нее": "Fem", "ею": "Fem", "нею": "Fem",
        "оно": "Neut"}
ENDINGS = re.compile(r"(ами|ями|ом|ем|ой|ей|ам|ям|ах|ях|ов|ев|ью|а|я|у|ю|е|ы|и|ь|й|о)$")
MAX_SENT_BACK = 2


def stem(word):
    w = word.lower()
    m = ENDINGS.search(w)
    if m and len(w) - len(m.group()) >= 3:
        return w[:m.start()]
    return w


def _gender(tokens):
    for t in tokens:
        g = t.morph.get("Gender")
        if g:
            return g[0]
    return None


def _plural(tokens):
    return any(t.morph.get("Number") == ["Plur"] for t in tokens)


def collect_mentions(doc):
    mentions = []
    for ent in doc.ents:
        if ent.label_ != "PER":
            continue
        s, e = ent.start, ent.end
        toks = [doc[i] for i in range(s, e)]
        if not any(t.pos_ in ("PROPN", "NOUN") for t in toks):
            continue                      # «Таков», «Лежала», «Врешь»
        if not toks[0].text[:1].isupper():
            continue                      # «блин», «рукою картуз»
        if _plural(toks):
            continue                      # «Дурсли» — группа
        while e + 1 < len(doc) and doc[e].text == "-" and doc[e - 1].whitespace_ == "" and doc[e].whitespace_ == "":
            e += 2                        # Волан-де-Морт
        added = 0
        while s > 0 and added < 2 and (doc[s - 1].text.lower() in TITLES or doc[s - 1].lemma_.lower() in TITLES):
            s -= 1
            added += 1                    # мистер Дурсль, кучер Селифан
        toks = [doc[i] for i in range(s, e)]
        text = "".join(t.text + t.whitespace_ for t in toks).rstrip()
        keys = set()
        for t in toks:
            if t.text.isalpha() and t.text.lower() not in TITLES and t.lemma_.lower() not in TITLES:
                for k in (stem(t.text), t.lemma_.lower()):
                    if len(k) >= 3:
                        keys.add(k)
        mentions.append({"text": text, "start": doc[s].idx, "end": doc[e - 1].idx + len(doc[e - 1].text),
                         "start_tok": s, "end_tok": e, "keys": keys, "gender": _gender(toks)})
    return mentions


def group_mentions(mentions):
    groups = []
    for i, m in enumerate(mentions):
        for g in groups:
            clash = g["gender"] and m["gender"] and g["gender"] != m["gender"]
            if g["keys"] & m["keys"] and not clash:
                g["members"].append(i)
                g["keys"] |= m["keys"]
                g["gender"] = g["gender"] or m["gender"]
                break
        else:
            groups.append({"keys": set(m["keys"]), "gender": m["gender"], "members": [i]})
    return groups


def attach_pronouns(doc, mentions, sent_ids):
    covered = {i for m in mentions for i in range(m["start_tok"], m["end_tok"])}
    links = []  # (индекс токена-местоимения, индекс упоминания-антецедента)
    for i in range(len(doc)):
        t = doc[i]
        want = PRON.get(t.text.lower())
        if want is None or i in covered or t.morph.get("Number") == ["Plur"]:
            continue
        best = fallback = None
        for j in range(len(mentions) - 1, -1, -1):
            m = mentions[j]
            if m["end_tok"] > i:
                continue
            if sent_ids[i] - sent_ids[m["end_tok"] - 1] > MAX_SENT_BACK:
                break
            if m["gender"] == want:
                best = j
                break
            if m["gender"] is None and fallback is None:
                fallback = j
        pick = best if best is not None else fallback
        if pick is not None:
            links.append((i, pick))
    return links


def improve(doc):
    sent_ids, cur = [], 0
    for i, t in enumerate(doc):
        if i > 0 and t.is_sent_start:
            cur += 1
        sent_ids.append(cur)
    mentions = collect_mentions(doc)
    groups = group_mentions(mentions)
    char_of = {idx: gi for gi, g in enumerate(groups) for idx in g["members"]}
    per_group = {gi: [] for gi in range(len(groups))}
    for idx, m in enumerate(mentions):
        per_group[char_of[idx]].append(
            {"text": m["text"], "start": m["start"], "end": m["end"], "type": "name"})
    for tok_i, mention_idx in attach_pronouns(doc, mentions, sent_ids):
        t = doc[tok_i]
        per_group[char_of[mention_idx]].append(
            {"text": t.text, "start": t.idx, "end": t.idx + len(t.text), "type": "pronoun"})
    chars = [sorted(ms, key=lambda x: x["start"]) for ms in per_group.values() if ms]
    chars.sort(key=lambda ms: ms[0]["start"])
    return [{"character_id": i, "mentions": ms} for i, ms in enumerate(chars)]


def run(input_path, output_path, model="ru_core_news_sm"):
    from src import extract_characters  # импорт здесь, чтобы improve() тестировался без spaCy
    with open(input_path, encoding="utf-8") as f:
        text = f.read()
    characters = improve(extract_characters.load_model(model)(text))
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(characters, f, ensure_ascii=False, indent=2)
    n = sum(len(c["mentions"]) for c in characters)
    print(f"[approach2:{model}] {input_path}: упоминаний = {n}, персонажей = {len(characters)} -> {output_path}")
    return characters
