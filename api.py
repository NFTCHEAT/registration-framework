import os
import sys
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, str(Path(__file__).parent))

from fastapi import FastAPI
from pydantic import BaseModel, Field
import uvicorn

from core.register import solve_only, register, register_from_config

app = FastAPI(
    title="Turnstile Solver + Email Verify API",
    description="Решение Cloudflare Turnstile + регистрация + верификация email",
    version="1.0.0",
)


class SolveRequest(BaseModel):
    sitekey: str = Field(..., description="Cloudflare Turnstile sitekey")
    url: str = Field(..., description="URL страницы с капчей")
    proxy: str | None = Field(None, description="Прокси")


class RegisterRequest(BaseModel):
    url: str = Field(..., description="URL страницы регистрации")
    sitekey: str | None = Field(None, description="Turnstile sitekey")
    email: str | None = Field(None, description="Email (auto если None)")
    password: str | None = Field(None, description="Пароль (генерация если None)")
    proxy: str | None = Field(None, description="Прокси")
    provider: str | None = Field(None, description="Провайдер почты: tempgmailer, tempgmail, mailtm, dustmail")
    verify_timeout: int = Field(180, description="Таймаут письма (сек)")
    verify_hints: list[str] | None = Field(None, description="Ключевые слова для ссылки")


class ServiceRegisterRequest(BaseModel):
    service: str = Field(..., description="Имя сервиса из services_config.py")
    email: str | None = Field(None, description="Email (None = авто)")
    password: str | None = Field(None, description="Пароль (None = авто)")
    proxy: str | None = Field(None, description="Прокси")
    provider: str | None = Field(None, description="Провайдер почты")


@app.get("/")
def root():
    from services_config import list_services
    return {
        "endpoints": {
            "GET  /": "эта страница",
            "POST /solve": "только решить Turnstile",
            "POST /register": "полная регистрация (прямые параметры)",
            "POST /register-service": "регистрация через services_config.py",
        },
        "services": list_services(),
    }


@app.post("/solve")
def solve_endpoint(req: SolveRequest):
    try:
        return solve_only(sitekey=req.sitekey, url=req.url, proxy_str=req.proxy)
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.post("/register")
def register_endpoint(req: RegisterRequest):
    try:
        return register(
            url=req.url, sitekey=req.sitekey,
            email=req.email, password=req.password,
            proxy_str=req.proxy, provider_name=req.provider,
            verify_timeout=req.verify_timeout, hints=req.verify_hints,
        )
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.post("/register-service")
def register_service_endpoint(req: ServiceRegisterRequest):
    try:
        return register_from_config(
            service_name=req.service,
            email=req.email, password=req.password,
            proxy_str=req.proxy, provider_name=req.provider,
        )
    except Exception as e:
        return {"success": False, "error": str(e)}


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    host = os.environ.get("HOST", "0.0.0.0")
    print(f"[API] http://{host}:{port}")
    uvicorn.run("api:app", host=host, port=port, reload=False)
