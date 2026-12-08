# -*- coding: utf-8 -*-
"""
Замер времени работы.   python -m api.benchmark        (настоящая модель)
                        python -m api.benchmark --stub (заглушка)
Печатает: время загрузки модели, время обработки одного фрагмента (медиана по 5 запускам)
и самого длинного допустимого текста (MAX_CHARS).
"""
import os
import statistics
import sys
import time
from pathlib import Path

if "--stub" in sys.argv:
    os.environ["USE_STUB"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from api import service  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def main():
    files = sorted((ROOT / "data" / "texts").glob("*.txt"))
    if not files:
        sys.exit("Нет файлов в data/texts")
    fragment = files[0].read_text(encoding="utf-8")
    long_text = ""
    for f in files:
        long_text += f.read_text(encoding="utf-8") + "\n"
        if len(long_text) >= service.MAX_CHARS:
            break
    long_text = long_text[:service.MAX_CHARS]

    t = time.perf_counter()
    service.warmup()
    print(f"Режим: {'заглушка' if service.use_stub() else service.MODEL}")
    print(f"Загрузка модели: {time.perf_counter() - t:.2f} с")
    for label, text in (("фрагмент", fragment), ("максимальный текст", long_text)):
        times = []
        for _ in range(5):
            t = time.perf_counter()
            service.extract(text)
            times.append((time.perf_counter() - t) * 1000)
        print(f"{label}: {len(text)} символов, медиана {statistics.median(times):.0f} мс "
              f"(мин {min(times):.0f}, макс {max(times):.0f})")


if __name__ == "__main__":
    main()
