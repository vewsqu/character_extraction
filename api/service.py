# -*- coding: utf-8 -*-
"""
Сервисный слой API: вся логика контракта (проверки, коды ошибок, формат ответа).
Не зависит от FastAPI — поэтому тестируется отдельно (tests/test_service.py).

Режимы:
  USE_STUB=1  — заглушка: простая эвристика без модели (для разработки веб-части)
  иначе       — настоящий подход 2 (spaCy + правила) на модели CHAR_MODEL (по умолчанию ru_core_news_lg)
"""
import os
import re
import time

CONTRACT_VERSION = "1.0"
MAX_CHARS = 20000            # ограничение длины текста (в символах)
MIN_CYRILLIC_SHARE = 0.5     # доля кириллицы среди букв, ниже — «не русский текст»
MODEL = os.environ.get("CHAR_MODEL", "ru_core_news_lg")


def use_stub():
    return os.environ.get("USE_STUB", "0") == "1"


class ApiError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message

    def body(self):
        return {"error": {"code": self.code, "message": self.message}}


def validate(text):
    if not isinstance(text, str):
        raise ApiError(422, "invalid_request", "Поле text обязательно и должно быть строкой.")
    if not text.strip():
        raise ApiError(422, "empty_text", "Текст пустой: передайте непустой текст на русском языке.")
    if len(text) > MAX_CHARS:
        raise ApiError(413, "text_too_long",
                       f"Текст слишком длинный: {len(text)} символов, максимум {MAX_CHARS}.")
    letters = [c for c in text if c.isalpha()]
    cyr = sum(1 for c in letters if "\u0400" <= c <= "\u04ff")
    if not letters or cyr / len(letters) < MIN_CYRILLIC_SHARE:
        raise ApiError(422, "unsupported_language",
                       "Поддерживается только русский текст (кириллица должна составлять не менее 50% букв).")


# ---------- заглушка ----------
_CAP = re.compile(r"[А-ЯЁ][а-яё]{2,}")


def _stub_extract(text):
    """Имена = слова с заглавной буквы не в начале предложения; одинаковые слова — один персонаж."""
    groups = {}
    for m in _CAP.finditer(text):
        prev = text[:m.start()].rstrip()
        if not prev or prev[-1] in ".!?…:;—-«\"'":
            continue
        groups.setdefault(m.group().lower(), []).append(
            {"text": m.group(), "start": m.start(), "end": m.end(), "type": "name"})
    chars = sorted(groups.values(), key=lambda ms: ms[0]["start"])
    return [{"character_id": i, "mentions": ms} for i, ms in enumerate(chars)]


# ---------- настоящий подход ----------
def _real_extract(text):
    from src import approach2, extract_characters
    try:
        nlp = extract_characters.load_model(MODEL)
    except SystemExit:
        raise ApiError(503, "model_unavailable",
                       f"Модель {MODEL} не установлена. Выполните: python -m spacy download {MODEL}")
    return approach2.improve(nlp(text))


def warmup():
    """Загрузить модель заранее (при старте сервера), чтобы первый запрос не был медленным."""
    if not use_stub():
        _real_extract("Это проверка.")


def _label(mentions):
    for m in mentions:
        if m["type"] == "name":
            return m["text"]
    return mentions[0]["text"]


def extract(text):
    validate(text)
    t0 = time.perf_counter()
    stub = use_stub()
    chars = _stub_extract(text) if stub else _real_extract(text)
    for c in chars:
        c["name"] = _label(c["mentions"])
    return {
        "characters": [{"character_id": c["character_id"], "name": c["name"], "mentions": c["mentions"]}
                       for c in chars],
        "meta": {"contract_version": CONTRACT_VERSION, "model": "stub" if stub else MODEL,
                 "text_length": len(text), "elapsed_ms": round((time.perf_counter() - t0) * 1000)},
    }


def health():
    return {"status": "ok", "mode": "stub" if use_stub() else "model",
            "model": "stub" if use_stub() else MODEL, "contract_version": CONTRACT_VERSION,
            "max_chars": MAX_CHARS}
