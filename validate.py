#!/usr/bin/env python3
"""
Проверка конфигов, шагов и импортов.
Запуск: python3 validate.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

ALLOWED_STEPS = {
    "goto", "fill", "click", "click_js", "type", "select", "upload",
    "wait", "wait_selector", "wait_while", "screenshot", "extract",
    "extract_key", "extract_cookie", "script", "inject", "keyboard",
    "scroll", "check_element",
    "email_create", "wait_email",
    "turnstile", "recaptcha",
    "request", "request_file",
    "if", "elif", "else", "switch", "loop", "break", "return",
    "retry", "try",
    "random", "math", "var_set", "var_unset",
    "file_read", "file_write", "json_parse",
    "func", "takeover",
    "log", "save_result",
}


def check_imports():
    errors = []
    try:
        from core.engine import run_steps
        print("  ✅ core.engine.run_steps")
    except Exception as e:
        errors.append(f"core.engine: {e}")

    try:
        from core.capzy_slover import solve_turnstile
        print("  ✅ core.capzy_slover.solve_turnstile")
    except Exception as e:
        errors.append(f"core.capzy_slover: {e}")

    try:
        from core.mail_providers import pick_provider, PROVIDERS
        print(f"  ✅ core.mail_providers ({len(PROVIDERS)} providers)")
    except Exception as e:
        errors.append(f"core.mail_providers: {e}")

    try:
        from custom_functions import generate_profile, decode_token, check_response
        print("  ✅ custom_functions")
    except Exception as e:
        errors.append(f"custom_functions: {e}")

    return errors


def check_services():
    from services_config import SERVICES

    errors = []
    for name, cfg in SERVICES.items():
        svc_name = cfg.get("name", name)
        steps = cfg.get("steps", [])

        if not steps:
            errors.append(f"  ❌ {name} ({svc_name}): нет steps")
            continue

        print(f"\n  📋 {name} ({svc_name}) — {len(steps)} шагов:")

        for i, step in enumerate(steps):
            step_type = step.get("type", "")
            issues = []

            if not step_type:
                issues.append("нет type")

            if step_type not in ALLOWED_STEPS:
                issues.append(f"неизвестный тип '{step_type}'")

            if step_type == "goto" and "url" not in step:
                issues.append("нет url")
            if step_type == "fill" and "value" not in step:
                issues.append("нет value")
            if step_type == "turnstile" and "sitekey" not in step:
                issues.append("нет sitekey")
            if step_type == "request" and "url" not in step:
                issues.append("нет url")
            if step_type == "if" and not step.get("var") and not step.get("selector"):
                issues.append("нет var или selector")
            if step_type == "wait_email" and "timeout" not in step:
                pass  # timeout опционален

            if issues:
                print(f"    [{i}] {step_type} ⚠️ {', '.join(issues)}")
                errors.append(f"    ❌ {name} шаг [{i}] {step_type}: {', '.join(issues)}")
            else:
                print(f"    [{i}] ✅ {step_type}")

        # post_actions
        post = cfg.get("post_actions", [])
        for i, action in enumerate(post):
            atype = action.get("type", "")
            if atype not in ("get_api_key", "request"):
                print(f"    [post {i}] ⚠️ неизвестный тип '{atype}'")
                errors.append(f"    ❌ {name} post [{i}]: неизвестный тип '{atype}'")
            else:
                print(f"    [post {i}] ✅ {atype}")

    return errors


def check_engine_steps():
    """Проверить, что в engine реализованы все шаги из списка."""
    import inspect
    from core.engine import run_steps
    src = inspect.getsource(run_steps)

    missing = []
    for step in ALLOWED_STEPS:
        # ищем в исходнике "elif step_type == \"{step}\""
        pattern = f'step_type == \\"{step}\\"'
        if pattern in src:
            continue
        pattern2 = f'step_type in (\"{step}\"'
        if pattern2 in src:
            continue
        missing.append(step)

    return missing


if __name__ == "__main__":
    print("=" * 50)
    print("  ВАЛИДАЦИЯ ПРОЕКТА")
    print("=" * 50)

    print("\n📦 Импорты:")
    imp_errors = check_imports()

    print("\n📋 Сервисы:")
    svc_errors = check_services()

    print("\n🔧 Шаги в engine:")
    missing = check_engine_steps()
    if missing:
        for m in missing:
            print(f"  ❌ {m} — отсутствует в run_steps")
    else:
        print("  ✅ все шаги реализованы")

    print("\n" + "=" * 50)
    all_errors = imp_errors + svc_errors
    if all_errors:
        print(f"\n❌ НАЙДЕНО {len(all_errors)} ПРОБЛЕМ:")
        for e in all_errors:
            print(f"  {e}")
        sys.exit(1)
    else:
        print("\n✅ ВСЁ ОК — проект готов к использованию")
