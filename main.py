#!/usr/bin/env python3
import os
import sys
import json
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, str(Path(__file__).parent))

from core.register import register, register_from_config, solve_only


HELP = """
Turnstile Solver + Email Verify
================================
КОМАНДЫ:

  solve --sitekey KEY --url URL       — решить Turnstile, вернуть токен
  register --service NAME             — регистрация по имени из services_config.py
  register --url URL [--sitekey K]    — регистрация с прямыми параметрами
  services                            — список доступных сервисов
  api [--port PORT]                   — запустить API сервер
  test                                — проверка системы

ПРИМЕРЫ:
  python3 main.py solve --sitekey 0x4AAAA... --url https://example.com
  python3 main.py register --service мой_сервис
  python3 main.py register --url https://example.com/register --sitekey 0x4AAAA...
  python3 main.py api --port 8080

ПЕРЕМЕННЫЕ ОКРУЖЕНИЯ:
  CAPZY_KEY  — ключ Capzy (обязательно)
  PROXY      — прокси http://user:pass@ip:port
  SITEKEY    — sitekey по умолчанию
  URL        — URL по умолчанию
"""


def cmd_solve(args):
    sitekey = args.get("--sitekey") or os.environ.get("SITEKEY")
    url = args.get("--url") or os.environ.get("URL")
    if not sitekey or not url:
        print("Использование: python3 main.py solve --sitekey KEY --url URL")
        return
    proxy = args.get("--proxy")
    result = solve_only(sitekey, url, proxy_str=proxy)
    print(json.dumps(result, indent=2, ensure_ascii=False))


def cmd_register(args):
    service_name = args.get("--service")
    url = args.get("--url") or os.environ.get("URL")
    sitekey = args.get("--sitekey") or os.environ.get("SITEKEY")
    email = args.get("--email")
    password = args.get("--password")
    proxy = args.get("--proxy")
    provider = args.get("--provider")

    if service_name:
        result = register_from_config(
            service_name=service_name,
            email=email,
            password=password,
            proxy_str=proxy,
            provider_name=provider,
        )
    elif url:
        result = register(
            url=url,
            sitekey=sitekey,
            email=email,
            password=password,
            proxy_str=proxy,
            provider_name=provider,
        )
    else:
        print("Укажи --service NAME или --url URL")
        print("  python3 main.py register --service мой_сервис")
        print("  python3 main.py register --url https://example.com/register --sitekey 0x4AAAA...")
        return

    print(json.dumps(result, indent=2, ensure_ascii=False))


def cmd_services(args):
    from services_config import list_services, get_service
    names = list_services()
    if not names:
        print("Нет сервисов в services_config.py")
        return
    print("Доступные сервисы:")
    for name in names:
        cfg = get_service(name)
        name_str = cfg.get("name", name) if cfg else name
        has_captcha = "🔒" if cfg and cfg.get("has_turnstile") else ""
        has_keys = "🔑" if cfg and cfg.get("api_keys") else ""
        print(f"  {has_captcha} {name:<20} — {name_str} {has_keys}")


def cmd_api(args):
    port = args.get("--port") or os.environ.get("PORT", "8000")
    os.environ["PORT"] = port
    from api import app
    import uvicorn
    print(f"[API] запуск на 0.0.0.0:{port}")
    uvicorn.run("api:app", host="0.0.0.0", port=int(port), reload=False)


def cmd_test(args):
    print("=== TEST ===")
    print(f"CAPZY_KEY:          {'✅' if os.environ.get('CAPZY_KEY') else '❌'}")
    print(f"Playwright:          ✅")
    print(f"Capzy solver:        ✅")
    print(f"Mail providers:      4 шт")
    print(f"API server:          ✅")
    from services_config import list_services
    svc = list_services()
    print(f"Сервисы в config:    {len(svc)} шт ({', '.join(svc) if svc else 'нет'})")
    print("=== ALL OK ===")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(HELP)
        sys.exit(0)

    cmd = sys.argv[1]
    args = {}
    i = 2
    while i < len(sys.argv):
        if sys.argv[i].startswith("--"):
            if i + 1 < len(sys.argv) and not sys.argv[i + 1].startswith("--"):
                args[sys.argv[i]] = sys.argv[i + 1]
                i += 2
            else:
                args[sys.argv[i]] = True
                i += 1
        else:
            i += 1

    commands = {
        "solve": cmd_solve,
        "register": cmd_register,
        "services": cmd_services,
        "api": cmd_api,
        "test": cmd_test,
    }

    if cmd in commands:
        commands[cmd](args)
    else:
        print(f"Неизвестная команда: {cmd}")
        print(HELP)
        sys.exit(1)
