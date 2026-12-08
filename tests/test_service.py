# -*- coding: utf-8 -*-
"""
Проверка контракта: python -m tests.test_service           (заглушка, spaCy не нужен)
                    python -m tests.test_service --real    (настоящая модель)
"""
import os
import sys

if "--real" not in sys.argv:
    os.environ["USE_STUB"] = "1"

from api import service  # noqa: E402
from api.service import ApiError  # noqa: E402

TEXT = "Гарри посмотрел на Хагрида. Он улыбнулся. Хагрид кивнул, и Гарри пошёл дальше."


def expect_error(text, status, code):
    try:
        service.extract(text)
    except ApiError as e:
        assert (e.status, e.code) == (status, code), (e.status, e.code, text[:30] if isinstance(text, str) else text)
        assert set(e.body()) == {"error"} and set(e.body()["error"]) == {"code", "message"}
        return
    raise AssertionError(f"ожидалась ошибка {code} для {text!r}")


def check_shape(text, res):
    assert set(res) == {"characters", "meta"}
    assert set(res["meta"]) == {"contract_version", "model", "text_length", "elapsed_ms"}
    assert res["meta"]["text_length"] == len(text)
    starts = []
    for i, c in enumerate(res["characters"]):
        assert set(c) == {"character_id", "name", "mentions"} and c["character_id"] == i and c["name"]
        assert c["mentions"], "у персонажа нет упоминаний"
        starts.append(c["mentions"][0]["start"])
        for m in c["mentions"]:
            assert set(m) == {"text", "start", "end", "type"}
            assert m["type"] in ("name", "pronoun")
            assert text[m["start"]:m["end"]] == m["text"], (m, text[m["start"]:m["end"]])
    assert starts == sorted(starts)


def test_empty_and_invalid():
    for t in ("", "   ", "\n\t "):
        expect_error(t, 422, "empty_text")
    for t in (None, 123, ["текст"]):
        expect_error(t, 422, "invalid_request")


def test_too_long_and_limit_is_inclusive():
    expect_error("а" * (service.MAX_CHARS + 1), 413, "text_too_long")
    check_shape("а" * service.MAX_CHARS, service.extract("а" * service.MAX_CHARS))


def test_language():
    expect_error("Harry looked at Hagrid. He smiled.", 422, "unsupported_language")
    expect_error("12345 67890 !!!", 422, "unsupported_language")
    mixed = "Гарри сказал: «Hello, Hagrid, how are you?» и пошёл дальше по коридору."
    check_shape(mixed, service.extract(mixed))      # кириллицы больше половины букв — принимается


def test_normal_text_shape_and_offsets():
    check_shape(TEXT, service.extract(TEXT))


def test_offsets_with_emoji_and_crlf():
    t = "Привет 😀 всем.\r\nГарри пошёл к Хагриду."
    check_shape(t, service.extract(t))


def test_no_characters_is_not_an_error():
    t = "Шёл дождь, и все молчали."
    check_shape(t, service.extract(t))   # пустой список персонажей — нормальный ответ 200


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
    print("Режим:", "настоящая модель" if "--real" in sys.argv else "заглушка")
