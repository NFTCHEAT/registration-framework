"""
Facade — простые функции поверх Step Engine для обратной совместимости.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from .engine import run_steps, UA, _get_proxy, _make_password, _parse_proxy, solve_turnstile
from .mail_providers import pick_provider as get_provider


def solve_only(sitekey, url, headless=True, proxy_str=None):
    """Только решить Turnstile."""
    if proxy_str is None:
        proxy_str = _get_proxy()
    result = run_steps("solve", [
        {"type": "turnstile", "sitekey": sitekey, "url": url},
        {"type": "wait", "time": 2000},
        {"type": "script", "js": "() => document.querySelector('textarea[name=\"cf-turnstile-response\"]')?.value || ''",
         "save_as": "token"},
    ], headless=headless, proxy_str=proxy_str)
    token = result.get("token", "")
    if token:
        return {"success": True, "token": token}
    return {"success": True, "token": "injected"}


def register(url, sitekey=None, email=None, password=None,
             headless=True, proxy_str=None, provider_name=None,
             verify_timeout=180, hints=None, auto_detect_fields=True):
    """
    Полный цикл: решение Turnstile → заполнение формы → верификация email.
    """
    if proxy_str is None:
        proxy_str = _get_proxy()

    steps = []

    if email:
        vars_init = {"email": email, "password": password or _make_password()}
    else:
        steps.append({"type": "email_create", "provider": provider_name or ""})
        vars_init = {"password": _make_password()}

    if sitekey:
        steps.append({"type": "turnstile", "sitekey": sitekey})
    else:
        steps.append({"type": "goto", "url": url})

    if auto_detect_fields:
        steps.append({"type": "fill", "value": "{email}"})
        steps.append({"type": "fill", "value": "{password}", "selector": "input[type='password']"})
        steps.append({"type": "wait", "time": 500})
        steps.append({"type": "click", "text": "Create Account"})
        steps.append({"type": "wait", "time": 2000})
    else:
        steps.append({"type": "goto", "url": url})

    steps.append({
        "type": "wait_email",
        "timeout": verify_timeout,
        "hints": hints or [],
    })
    steps.append({"type": "goto", "url": "{verify_link}"})
    steps.append({"type": "wait", "time": 3000})

    result = run_steps("register", steps, vars=vars_init,
                       headless=headless, proxy_str=proxy_str)

    if result.get("success") and result.get("verify_link"):
        result["email_verified"] = True

    return {
        "success": result.get("success", False),
        "error": result.get("error"),
        "email": result.get("email") or vars_init.get("email"),
        "password": vars_init.get("password"),
    }


def register_from_config(service_name, email=None, password=None,
                         headless=True, proxy_str=None, provider_name=None):
    """
    Зарегистрироваться через services_config.py.
    """
    try:
        from services_config import get_service
    except ImportError:
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from services_config import get_service

    cfg = get_service(service_name)
    if not cfg:
        return {"success": False, "error": f"Сервис '{service_name}' не найден"}

    print(f"\n=== {cfg.get('name', service_name)} ===")

    steps = cfg.get("steps", [])
    if not steps:
        return {"success": False, "error": f"Нет steps для '{service_name}'"}

    vars_init = {}
    if email:
        vars_init["email"] = email
    if password:
        vars_init["password"] = password

    # provider из конфига, если не передан явно
    if not provider_name and cfg.get("provider"):
        provider_name = cfg["provider"]

    # если первый шаг не email_create — добавим
    if not email and (not steps or steps[0].get("type") != "email_create"):
        steps = [{"type": "email_create", "provider": provider_name or ""}] + steps

    result = run_steps(service_name, steps, vars=vars_init,
                       headless=headless, proxy_str=proxy_str)

    # post_actions
    post = cfg.get("post_actions", [])
    for action in post:
        action_type = action.get("type", "")
        print(f"  [post] {action_type}...")
        if action_type == "get_api_key":
            if result.get("success"):
                api_steps = [
                    {"type": "goto", "url": action.get("url", "{keys_url}")},
                    {"type": "wait", "time": 3000},
                    {"type": "click", "text": action.get("new_key_button", "New API Key")},
                    {"type": "wait", "time": 2000},
                ]
                if action.get("key_name_field"):
                    api_steps.append({"type": "fill", "selector": f"input[name='{action['key_name_field']}']", "value": "auto-key"})
                api_steps.append({"type": "click", "text": action.get("key_create_button", "Create")})
                api_steps.append({"type": "wait", "time": 3000})
                api_steps.append({"type": "extract_key", "patterns": action.get("patterns", []), "save_as": "api_key"})
                key_result = run_steps(f"{service_name}_key", api_steps, vars=vars_init, headless=headless, proxy_str=proxy_str)
                if key_result.get("api_key"):
                    result["api_key"] = key_result["api_key"]
        elif action_type == "request":
            try:
                import requests
                method = action.get("method", "GET").upper()
                url = action["url"]
                headers = action.get("headers", {})
                body = action.get("body")
                if method == "GET":
                    resp = requests.get(url, headers=headers, timeout=15)
                else:
                    resp = requests.post(url, headers=headers, json=body, timeout=15)
                result[f"post_{action_type}_{action.get('save_as', 'response')}"] = resp.status_code
            except Exception as e:
                print(f"    post request error: {e}")

    return result
