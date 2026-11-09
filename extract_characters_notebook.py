# -*- coding: utf-8 -*-
"""
extract_characters_notebook.py

Версия для запуска в Jupyter / Colab — прямо в ячейке, без командной строки.

Использование в ячейке:

    from extract_characters_notebook import run
    run("chehov1.txt", "chehov1_predicted.json")

Или просто скопируйте код ниже в ячейку целиком и в конце вызовите run(...).
"""

import json
import spacy

_nlp = None  # модель загружаем один раз и кэшируем


def load_model():
    global _nlp
    if _nlp is None:
        try:
            _nlp = spacy.load("ru_core_news_sm")
        except OSError:
            print(
                "Модель ru_core_news_sm не найдена.\n"
                "Установите её командой в ячейке:\n"
                "    !python -m spacy download ru_core_news_sm"
            )
            raise
    return _nlp


def extract_mentions(text):
    nlp = load_model()
    doc = nlp(text)
    mentions = []
    for ent in doc.ents:
        if ent.label_ == "PER":
            mentions.append(
                {
                    "text": ent.text,
                    "start": ent.start_char,
                    "end": ent.end_char,
                    "type": "PER",
                }
            )
    return mentions


def normalize(s):
    return s.lower().strip()


def same_character(name_a, name_b):
    a, b = normalize(name_a), normalize(name_b)
    if a == b:
        return True
    words_a = set(a.split())
    words_b = set(b.split())
    common = words_a & words_b
    for word in common:
        if len(word) >= 3:
            return True
    return False


def group_mentions(mentions):
    characters = []
    for m in mentions:
        placed = False
        for char in characters:
            if any(same_character(m["text"], existing_name) for existing_name in char["names"]):
                char["mentions"].append(m)
                char["names"].add(m["text"])
                placed = True
                break
        if not placed:
            characters.append({"names": {m["text"]}, "mentions": [m]})

    result = []
    for i, char in enumerate(characters):
        char["mentions"].sort(key=lambda x: x["start"])
        result.append({"character_id": i, "mentions": char["mentions"]})
    return result


def run(input_path, output_path):
    """Главная функция: читает input_path, сохраняет результат в output_path."""
    with open(input_path, "r", encoding="utf-8") as f:
        text = f.read()

    mentions = extract_mentions(text)
    characters = group_mentions(mentions)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(characters, f, ensure_ascii=False, indent=2)

    print(f"Найдено сырых упоминаний (PER): {len(mentions)}")
    print(f"Сгруппировано персонажей: {len(characters)}")
    print(f"Результат сохранён в {output_path}")

    return characters


def run_on_text(text):
    """
    Альтернатива: если текст уже лежит в переменной (не в файле),
    можно передать его сразу, без сохранения в файл.
    Возвращает список персонажей (без сохранения в JSON).
    """
    mentions = extract_mentions(text)
    characters = group_mentions(mentions)
    print(f"Найдено сырых упоминаний (PER): {len(mentions)}")
    print(f"Сгруппировано персонажей: {len(characters)}")
    return characters
