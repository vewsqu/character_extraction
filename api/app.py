# -*- coding: utf-8 -*-
"""
FastAPI-оболочка над api/service.py.
Запуск: python -m api.run            (настоящая модель)
        python -m api.run --stub     (заглушка, без модели)
Документация (Swagger): http://127.0.0.1:8000/docs
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from api import service


@asynccontextmanager
async def lifespan(app):
    service.warmup()
    yield


app = FastAPI(title="Извлечение персонажей и их упоминаний", version=service.CONTRACT_VERSION,
              lifespan=lifespan)
# учебный проект: разрешаем запросы с любого адреса, чтобы веб-часть могла обращаться из браузера
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class ExtractRequest(BaseModel):
    text: str


@app.post("/extract")
def extract(req: ExtractRequest):
    return service.extract(req.text)


@app.get("/health")
def health():
    return service.health()


@app.exception_handler(service.ApiError)
async def api_error_handler(request: Request, exc: service.ApiError):
    return JSONResponse(status_code=exc.status, content=exc.body())


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    err = service.ApiError(422, "invalid_request", "Тело запроса должно быть JSON вида {\"text\": \"...\"}.")
    return JSONResponse(status_code=err.status, content=err.body())


@app.exception_handler(Exception)
async def unexpected_handler(request: Request, exc: Exception):
    err = service.ApiError(500, "internal_error", "Внутренняя ошибка сервиса.")
    return JSONResponse(status_code=err.status, content=err.body())
