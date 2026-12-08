# -*- coding: utf-8 -*-
"""
Проверка логики подхода 2 на искусственных документах (без spaCy).
Запуск: python -m tests.test_approach2
Это проверка правил, а не качества на реальной модели.
"""
import re

from src.approach2 import improve


class Morph(dict):
    def get(self, key, default=None):
        v = dict.get(self, key)
        return [v] if v else (default if default is not None else [])


class Tok:
    def __init__(self, text, idx, ws, pos, lemma, morph, sent_start):
        self.text, self.idx, self.whitespace_ = text, idx, ws
        self.pos_, self.lemma_, self.morph, self.is_sent_start = pos, lemma, morph, sent_start


class Span:
    def __init__(self, start, end):
        self.start, self.end, self.label_ = start, end, "PER"


class Doc:
    def __init__(self, toks):
        self.toks = toks
        self.ents = []

    def __getitem__(self, i):
        return self.toks[i]

    def __len__(self):
        return len(self.toks)

    def __iter__(self):
        return iter(self.toks)


# мини-словарь: слово -> (pos, лемма, морфология)
LEX = {
    "Мистер": ("NOUN", "мистер", {}), "Мистера": ("NOUN", "мистер", {}), "Мисс": ("NOUN", "мисс", {}),
    "Дурсль": ("PROPN", "дурсль", {"Gender": "Masc"}), "Дурсля": ("PROPN", "дурсль", {"Gender": "Masc"}),
    "Фигг": ("PROPN", "фигг", {"Gender": "Fem"}),
    "Гарри": ("PROPN", "гарри", {"Gender": "Masc"}), "Гермиона": ("PROPN", "гермиона", {"Gender": "Fem"}),
    "Волан": ("PROPN", "волан", {"Gender": "Masc"}), "Морт": ("PROPN", "морт", {}), "де": ("PROPN", "де", {}),
    "Дурсли": ("PROPN", "дурсль", {"Number": "Plur"}), "Таков": ("ADJ", "таков", {}),
    "Лежала": ("VERB", "лежать", {}), "блин": ("NOUN", "блин", {}),
    "Он": ("PRON", "он", {}), "он": ("PRON", "он", {}), "его": ("PRON", "он", {}), "Она": ("PRON", "она", {}),
    "они": ("PRON", "они", {"Number": "Plur"}),
}


def make_doc(text, ent_words):
    """ent_words: список (слово-начало, длина в токенах) — какие участки считать сущностями PER."""
    toks, pos = [], 0
    prev_end_sent = True
    for m in re.finditer(r"[\w]+|[^\w\s]", text):
        w = m.group()
        ws = " " if m.end() < len(text) and text[m.end()] == " " else ""
        p, l, mo = LEX.get(w, ("X", w.lower(), {}))
        toks.append(Tok(w, m.start(), ws, p, l, Morph(mo), prev_end_sent))
        prev_end_sent = w in ".!?"
    doc = Doc(toks)
    used = 0
    for word, n in ent_words:
        i = next(k for k in range(used, len(toks)) if toks[k].text == word)
        doc.ents.append(Span(i, i + n))
        used = i + n
    return doc


def flat(chars):
    return [[(m["text"], m["type"]) for m in c["mentions"]] for c in chars]


def test_titles_grouping_pronouns():
    doc = make_doc("Мистер Дурсль вышел. Он сел в машину. Мисс Фигг видела его. Она улыбнулась.",
                   [("Дурсль", 1), ("Фигг", 1)])
    chars = improve(doc)
    out = flat(chars)
    assert out[0] == [("Мистер Дурсль", "name"), ("Он", "pronoun"), ("его", "pronoun")], out
    assert out[1] == [("Мисс Фигг", "name"), ("Она", "pronoun")], out


def test_hyphen_name_extended():
    doc = make_doc("Волан-де-Морт вернулся.", [("Волан", 1)])
    assert flat(improve(doc)) == [[("Волан-де-Морт", "name")]]


def test_filters():
    doc = make_doc("Таков был блин. Лежала Дурсли.", [("Таков", 1), ("блин", 1), ("Лежала", 1), ("Дурсли", 1)])
    assert improve(doc) == []


def test_gender_blocks_wrong_antecedent_and_merge():
    doc = make_doc("Гарри видел Гермиона. Она ушла. Он остался.", [("Гарри", 1), ("Гермиона", 1)])
    out = flat(improve(doc))
    assert out[0] == [("Гарри", "name"), ("Он", "pronoun")], out
    assert out[1] == [("Гермиона", "name"), ("Она", "pronoun")], out


def test_case_forms_grouped_and_plural_pronoun_skipped():
    doc = make_doc("Мистер Дурсль встал. Они ушли. Мистера Дурсля ждали.", [("Дурсль", 1), ("Дурсля", 1)])
    out = flat(improve(doc))
    assert len(out) == 1 and [t for _, t in out[0]] == ["name", "name"], out


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
