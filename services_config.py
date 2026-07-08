"""
╔══════════════════════════════════════════════════════════════════╗
║   УНИВЕРСАЛЬНЫЙ КОНФИГ РЕГИСТРАЦИИ                              ║
║                                                                  ║
║   Добавь сюда любой сервис — и всё заработает:                   ║
║   - Telegram: /farm имя_сервиса                                 ║
║   - CLI:      python3 main.py register --service имя_сервиса    ║
║                                                                  ║
║   Шаги: goto / fill / click / turnstile / wait_email             ║
║          request / loop / if/else / extract_key / func           ║
║          random / var_set / screenshot / script и ещё 30+        ║
║                                                                  ║
║   Переменные: {email} {password} {verify_link} {token}           ║
║               {index} {random_email} {random_phone} и любые свои ║
╚══════════════════════════════════════════════════════════════════╝
"""

# ══════════════════════════════════════════════════════════════
#  ТВОЙ СЕРВИС — просто раскомментируй и заполни
# ══════════════════════════════════════════════════════════════
#
#  Как найти sitekey Turnstile:
#    1. Открой страницу регистрации
#    2. Нажми Ctrl+U (просмотр кода)
#    3. Найди "data-sitekey" или "cf-turnstile"
#    4. Скопируй значение (начинается с "0x4AAAA...")
#
#  Как подобрать селекторы:
#    - Оставь пустым — авто-детект найдёт поля сам
#    - Если не сработало: DevTools → Inspect → Copy selector
#
#  Запуск:
#    bash start.sh register мой_сервис
#    python3 main.py register --service мой_сервис
#    Telegram: /farm мой_сервис
# ══════════════════════════════════════════════════════════════

SERVICES = {

    # ═══════════════════════════════════════════
    #  1. Стандарт: Turnstile + верификация + API ключ
    # ═══════════════════════════════════════════
    # "мой_сервис": {
    #     "name": "Мой Сервис",
    #     "icon": "🔑",
    #     "provider": "tempgmailer",
    #     "steps": [
    #         {"type": "email_create"},
    #         {"type": "goto", "url": "https://example.com/register"},
    #         {"type": "turnstile", "sitekey": "0x4AAAA..."},
    #         {"type": "fill", "selector": "input[type='email']", "value": "{email}"},
    #         {"type": "fill", "selector": "input[type='password']", "value": "{password}"},
    #         {"type": "click", "text": "Register"},
    #         {"type": "wait", "time": 2000},
    #         {"type": "wait_email", "timeout": 180},
    #         {"type": "goto", "url": "{verify_link}"},
    #         {"type": "wait", "time": 2000},
    #     ],
    #     "post_actions": [
    #         {"type": "get_api_key", "url": "https://example.com/keys",
    #          "new_key_button": "Create Key",
    #          "patterns": [r"sk-[A-Za-z0-9]{20,}"]},
    #     ],
    # },

    # ═══════════════════════════════════════════
    #  2. Капча ВЕЗДЕ — авто-режим (сам найдёт и решит)
    #     Неважно где и сколько капч — движок сам их ловит
    # ═══════════════════════════════════════════
    # "auto_captcha": {
    #     "name": "Captcha Anywhere",
    #     "icon": "🤖",
    #     "provider": "tempgmailer",
    #     "steps": [
    #         {"type": "email_create"},
    #         {"type": "captcha_mode", "enabled": "on", "max": 5},
    #         {"type": "goto", "url": "https://example.com/register"},
    #         {"type": "fill", "selector": "input[type='email']", "value": "{email}"},
    #         {"type": "fill", "selector": "input[type='password']", "value": "{password}"},
    #         {"type": "click", "text": "Continue"},
    #         {"type": "wait", "time": 3000},
    #         {"type": "fill", "selector": "input[name='phone']", "value": "{random_phone}"},
    #         {"type": "click", "text": "Next"},
    #         {"type": "wait", "time": 2000},
    #         {"type": "click", "text": "Register"},
    #         {"type": "wait", "time": 2000},
    #         {"type": "wait_email", "timeout": 180},
    #         {"type": "goto", "url": "{verify_link}"},
    #     ],
    # },

    # ═══════════════════════════════════════════
    #  3. Много-этапная регистрация (3 страницы)
    #     После каждого шага — проверка капчи
    # ═══════════════════════════════════════════
    # "multi_stage": {
    #     "name": "Multi-Stage Registration",
    #     "icon": "📝",
    #     "provider": "mailtm",
    #     "steps": [
    #         {"type": "email_create"},
    #         {"type": "captcha_mode", "enabled": "on", "max": 3},
    #         {"type": "goto", "url": "https://example.com/register"},
    #         {"type": "fill", "selector": "input[type='email']", "value": "{email}"},
    #         {"type": "fill", "selector": "input[type='password']", "value": "{password}"},
    #         {"type": "click", "text": "Step 1"},
    #         {"type": "wait", "time": 2000},
    #         {"type": "fill", "selector": "input[name='name']", "value": "{random_name_first} {random_name_last}"},
    #         {"type": "fill", "selector": "input[name='phone']", "value": "{random_phone}"},
    #         {"type": "click", "text": "Step 2"},
    #         {"type": "wait", "time": 2000},
    #         {"type": "click", "text": "Complete"},
    #         {"type": "wait", "time": 2000},
    #         {"type": "wait_email", "timeout": 180},
    #     ],
    # },

    # ═══════════════════════════════════════════
    #  4. reCAPTCHA + извлечение токена + API
    # ═══════════════════════════════════════════
    # "api_service": {
    #     "name": "API Service",
    #     "icon": "🔑",
    #     "provider": "tempgmailer",
    #     "steps": [
    #         {"type": "email_create"},
    #         {"type": "goto", "url": "https://api.example.com/signup"},
    #         {"type": "recaptcha", "sitekey": "6Lc...", "version": "v2"},
    #         {"type": "fill", "selector": "#email", "value": "{email}"},
    #         {"type": "fill", "selector": "#password", "value": "{password}"},
    #         {"type": "click", "text": "Create Account"},
    #         {"type": "wait", "time": 2000},
    #         {"type": "wait_email", "timeout": 180},
    #         {"type": "goto", "url": "{verify_link}"},
    #         {"type": "wait", "time": 2000},
    #         {"type": "script",
    #          "js": "() => localStorage.getItem('token') || ''",
    #          "save_as": "auth_token"},
    #         {"type": "request", "method": "POST",
    #          "url": "https://api.example.com/v1/api-keys",
    #          "headers": {"Authorization": "Bearer {auth_token}"},
    #          "body": {"name": "auto"},
    #          "save_json": "api_response"},
    #     ],
    # },

    # ═══════════════════════════════════════════
    #  5. С условиями и кастомными функциями
    # ═══════════════════════════════════════════
    # "custom": {
    #     "name": "Custom Logic",
    #     "icon": "⚙️",
    #     "provider": "tempgmailer",
    #     "steps": [
    #         {"type": "email_create"},
    #         {"type": "goto", "url": "https://example.com/register"},
    #         {"type": "fill", "selector": "input[type='email']", "value": "{email}"},
    #         {"type": "fill", "selector": "input[type='password']", "value": "{password}"},
    #         {"type": "click", "text": "Continue"},
    #         {"type": "wait", "time": 2000},
    #         {"type": "check_element", "selector": ".captcha", "save_as": "has_captcha"},
    #         {"type": "if", "var": "has_captcha", "equals": "True",
    #          "then": [{"type": "turnstile", "sitekey": "0x4AAAA..."},
    #                   {"type": "click", "text": "Continue"}]},
    #         {"type": "func", "name": "generate_profile",
    #          "args": {"country": "US"}, "save_as": "profile"},
    #         {"type": "fill", "selector": "input[name='name']", "value": "{profile_full_name}"},
    #         {"type": "click", "text": "Complete"},
    #         {"type": "wait", "time": 2000},
    #         {"type": "wait_email", "timeout": 180},
    #         {"type": "goto", "url": "{verify_link}"},
    #     ],
    # },
    #
    # ═══════════════════════════════════════════
    #  6. TempMailLOL + код подтверждения (без ссылки)
    # ═══════════════════════════════════════════
    # "code_service": {
    #     "name": "Сервис с кодом",
    #     "icon": "📱",
    #     "provider": "tempmail_lol",
    #     "steps": [
    #         {"type": "email_create", "provider": "tempmail_lol"},
    #         {"type": "request", "method": "POST",
    #          "url": "https://api.example.com/send_code",
    #          "body": {"email": "{email}"},
    #          "save_json": "send_result"},
    #         {"type": "if", "var": "send_result.success", "equals": "False",
    #          "then": [
    #              {"type": "email_create", "provider": "tempmail_lol"},
    #              {"type": "request", "method": "POST",
    #               "url": "https://api.example.com/send_code",
    #               "body": {"email": "{email}"}}]},
    #         {"type": "wait_code", "timeout": 180, "save_as": "code"},
    #         {"type": "request", "method": "POST",
    #          "url": "https://api.example.com/verify",
    #          "body": {"email": "{email}", "code": "{code}"},
    #          "save_json": "auth"},
    #         {"type": "save_result", "key": "token", "var": "auth.token"},
    #     ],
    # },
    #
    # ═══════════════════════════════════════════
    #  7. TonX — регистрация через Telegram Mini App
    #     (t.me/tonx_app_bot/tonex — подтверждение по коду)
    # ═══════════════════════════════════════════
    # "tonx": {
    #     "name": "TonX",
    #     "icon": "💎",
    #     "provider": "tempmail_lol",
    #     "steps": [
    #         {"type": "email_create", "provider": "tempmail_lol", "max_retries": 3},
    #         {"type": "goto", "url": "https://t.me/tonx_app_bot/tonex"},
    #         {"type": "wait", "time": 3000},
    #         {"type": "click", "selector": ".btn-primary, button:has-text('Start'), a:has-text('Open')"},
    #         {"type": "wait", "time": 2000},
    #         {"type": "fill", "selector": "input[type='email'], input[name='email']", "value": "{email}"},
    #         {"type": "turnstile"},
    #         {"type": "click", "text": "Send Code, Register, Continue"},
    #         {"type": "wait_code", "timeout": 180, "max_retries": 2},
    #         {"type": "fill", "selector": "input[type='text'], input[name='code']", "value": "{verification_code}"},
    #         {"type": "click", "text": "Verify, Confirm"},
    #         {"type": "wait", "time": 2000},
    #     ],
    # },
}


def get_service(name):
    return SERVICES.get(name)


def list_services():
    return list(SERVICES.keys())
