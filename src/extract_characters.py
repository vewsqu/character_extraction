# -*- coding: utf-8 -*-
"""Baseline: spaCy NER (PER) + группировка упоминаний по общему слову."""
import json
import spacy

_models = {}


def load_model(name="ru_core_news_sm"):
    if name not in _models:
        try:
            _models[name] = spacy.load(name)
        except OSError:
            raise SystemExit(
                "Модель не найдена. Выполните в терминале PyCharm:\n"
                f"    python -m spacy download {name}"
            )
    return _models[name]


def extract_mentions(text):
    doc = load_model()(text)
    return [
        {"text": e.text, "start": e.start_char, "end": e.end_char, "type": "PER"}
        for e in doc.ents
        if e.label_ == "PER"
    ]


def same_character(a, b):
    a, b = a.lower().strip(), b.lower().strip()
    if a == b:
        return True
    return any(len(w) >= 3 for w in set(a.split()) & set(b.split()))


def group_mentions(mentions):
    groups = []
    for m in mentions:
        for g in groups:
            if any(same_character(m["text"], n) for n in g["names"]):
                g["mentions"].append(m)
                g["names"].add(m["text"])
                break
        else:
            groups.append({"names": {m["text"]}, "mentions": [m]})
    result = []
    for i, g in enumerate(groups):
        g["mentions"].sort(key=lambda x: x["start"])
        result.append({"character_id": i, "mentions": g["mentions"]})
    return result


def run(input_path, output_path):
    with open(input_path, encoding="utf-8") as f:
        text = f.read()
    mentions = extract_mentions(text)
    characters = group_mentions(mentions)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(characters, f, ensure_ascii=False, indent=2)
    print(f"[extract] {input_path}: упоминаний PER = {len(mentions)}, "
          f"персонажей = {len(characters)} -> {output_path}")
    return characters


def model_info(name="ru_core_news_sm"):
    nlp = load_model(name)
    return {"spacy": spacy.__version__, "model": f"{name} {nlp.meta.get('version', '?')}"}
