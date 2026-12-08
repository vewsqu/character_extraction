# -*- coding: utf-8 -*-
"""Запуск сервера. В PyCharm: Run этого файла; для заглушки добавьте параметр --stub."""
import os
import sys

import uvicorn

if "--stub" in sys.argv:
    os.environ["USE_STUB"] = "1"

if __name__ == "__main__":
    uvicorn.run("api.app:app", host="127.0.0.1", port=8000)
