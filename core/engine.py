"""
╔══════════════════════════════════════════════════════════════╗
║  Step Execution Engine — выполняет шаги регистрации          ║
║                                                              ║
║  Можно вызывать свои функции из custom_functions.py          ║
║  Можно делать условия, циклы, HTTP запросы, JS скрипты       ║
║  Все строки поддерживают переменные: {email} {password} etc  ║
╚══════════════════════════════════════════════════════════════╝

Все типы шагов:
  ─── Браузер ───
  goto             — открыть URL
  fill             — заполнить поле (selector + value)
  click            — кликнуть (selector / text)
  click_js         — кликнуть через JS
  type             — медленно напечатать текст (эмуляция ввода)
  select           — выбрать опцию из <select>
  upload           — загрузить файл
  wait             — пауза (ms)
  wait_selector    — ждать появления элемента
  wait_while       — ждать пока элемент видим
  screenshot       — скриншот
  extract          — извлечь текст/атрибут
  extract_key      — найти API ключ на странице
  extract_cookie   — прочитать cookie
  script           — выполнить JS
  inject           — вставить HTML/JS на страницу
  check_element    — проверить существование элемента → bool
  keyboard         — нажать клавишу (Enter, Tab, Escape...)
  scroll           — прокрутить страницу

  ─── Почта ───
  email_create     — создать email
  wait_email       — ждать письмо, сохранить ссылку в {verify_link}
  wait_code        — ждать письмо, сохранить код в {verification_code}

  ─── Капча ───
  turnstile        — решить Cloudflare Turnstile
  recaptcha        — решить Google reCAPTCHA (v2/v3)
  captcha_mode     — включить/настроить АВТО-режим капчи (ловит любую капчу на странице)

  ─── HTTP ───
  request          — HTTP запрос (GET/POST/PUT/DELETE)
  request_file     — скачать файл

  ─── Логика ───
  if / elif / else — условие (проверяет переменную или селектор)
  switch           — выбор по значению
  loop             — повторить шаги N раз
  break            — прервать цикл
  return           — завершить выполнение
  retry            — повторить шаг при ошибке
  try              — попробовать выполнить, не падать при ошибке

  ─── Данные ───
  random           — сгенерировать случайные данные
  math             — операции с числами/строками
  var_set          — установить переменную
  var_unset        — удалить переменную
  file_read        — прочитать файл
  file_write       — записать файл
  json_parse       — распарсить JSON

  ─── Пользовательские ───
  func             — вызвать функцию из custom_functions.py
  takeover         — приостановить, ждать ручного действия

  ─── Прочее ───
  log              — записать в лог
  save_result      — сохранить результат
"""
import os
import re
import json
import time
import random
import string
import importlib.util
import traceback
from pathlib import Path

import requests as http_requests
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

from .capzy_slover import solve_turnstile
from .mail_providers import pick_provider as get_provider

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/149.0 Safari/537.36"

MOCK_TURNSTILE_JS = """
window.turnstile = {
    render: function(container, params) {
        window.__turnstileCB = params.callback;
        return 'mock-widget';
    },
    getResponse: function() { return ''; },
    reset: function() {},
    remove: function() {},
    ready: function(cb) { if (cb) setTimeout(cb, 0); }
};
"""


# ─── Custom functions loader ─────────────────────────────────

_custom_functions = None


def _load_custom_functions():
    global _custom_functions
    if _custom_functions is not None:
        return _custom_functions
    fp = Path(__file__).parent.parent / "custom_functions.py"
    if not fp.exists():
        _custom_functions = {}
        return _custom_functions
    spec = importlib.util.spec_from_file_location("custom_functions", fp)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as e:
        print(f"[engine] Ошибка загрузки custom_functions.py: {e}")
        _custom_functions = {}
        return _custom_functions
    _custom_functions = {k: v for k, v in vars(mod).items() if callable(v) and not k.startswith("_")}
    return _custom_functions


def _call_custom_function(name, args, vars, log_fn):
    funcs = _load_custom_functions()
    if name not in funcs:
        log_fn(f"    [func] функция '{name}' не найдена в custom_functions.py")
        return None
    try:
        result = funcs[name](args=args, vars=vars, log=log_fn)
        return result
    except Exception as e:
        log_fn(f"    [func] ошибка: {e}")
        return None


# ─── Helpers ─────────────────────────────────────────────────

def _make_password(length=12):
    chars = string.ascii_letters + string.digits
    return "".join(random.choices(chars, k=length)) + "A1!"


def _make_email():
    name = "".join(random.choices(string.ascii_lowercase + string.digits, k=10))
    return f"{name}@tempgmailer.com"


def _random_string(length=8):
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=length))


def _random_number(min_v=100, max_v=9999):
    return str(random.randint(min_v, max_v))


def _random_phone():
    return "+7" + "".join(random.choices(string.digits, k=10))


def _random_name():
    first = ["Alex", "Max", "John", "Jane", "Sam", "Kate", "Mike", "Anna", "David", "Lisa"]
    last = ["Smith", "Jones", "Brown", "Lee", "Wang", "Kim", "Chen", "Patel", "Davis", "Miller"]
    return random.choice(first), random.choice(last)


STRONG_TURNSTILE_JS = """
window.turnstile = window.turnstile || {};
const origRender = window.turnstile.render || function() { return 'mock-widget'; };
window.turnstile.render = function(container, params) {
    window.__turnstileCB = params.callback;
    window.__turnstileToken = null;
    if (params['callback']) {
        const origCb = params['callback'];
        params['callback'] = function(token) {
            window.__turnstileToken = token;
            window.__turnstileCB = function(t) { origCb(t); };
            origCb(token);
        };
    }
    try { return origRender(container, params); } catch(e) { return 'mock-widget'; }
};
window.turnstile.getResponse = function() { return window.__turnstileToken || ''; };
window.turnstile.reset = function() { window.__turnstileToken = null; };
window.turnstile.remove = function() {};
"""


def _inject_token(page, token):
    return page.evaluate("""(token) => {
        if (window.__turnstileCB) {
            try { window.__turnstileCB(token); return 'callback'; } catch(e) {}
        }
        const ta = document.querySelector('textarea[name="cf-turnstile-response"]');
        if (ta) {
            const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set;
            setter.call(ta, token);
            ta.dispatchEvent(new Event('input', { bubbles: true }));
            ta.dispatchEvent(new Event('change', { bubbles: true }));
            return 'textarea';
        }
        const inp = document.querySelector('input[name="cf-turnstile-response"]');
        if (inp) {
            Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(inp, token);
            inp.dispatchEvent(new Event('input', { bubbles: true }));
            inp.dispatchEvent(new Event('change', { bubbles: true }));
            return 'input';
        }
        return 'noop';
    }""", token)


def _intercept_turnstile(page):
    page.route("**/turnstile/v0/api.js**", lambda r: r.fulfill(content_type="application/javascript", body=MOCK_TURNSTILE_JS))
    page.route("**/cdn.jsdelivr.net/npm/turnstile*", lambda r: r.fulfill(content_type="application/javascript", body=MOCK_TURNSTILE_JS))


def _inject_turnstile_override(page):
    page.evaluate(STRONG_TURNSTILE_JS)


def _get_proxy():
    proxy = os.environ.get("PROXY", "")
    proxy_list = os.environ.get("PROXY_LIST", "")
    if proxy_list:
        proxies = [l.strip() for l in proxy_list.strip().split("\n") if l.strip() and not l.strip().startswith("#")]
        if proxies:
            return random.choice(proxies)
    return proxy if proxy else None


def _parse_proxy(proxy_str):
    if not proxy_str:
        return None
    result = {}
    if "://" in proxy_str:
        scheme, rest = proxy_str.split("://", 1)
        result["server"] = f"{scheme}://{rest.split('@')[-1]}" if "@" in rest else proxy_str
        if "@" in rest:
            auth, _ = rest.rsplit("@", 1)
            if ":" in auth:
                result["username"], result["password"] = auth.split(":", 1)
    else:
        result["server"] = f"http://{proxy_str}"
        if "@" in proxy_str:
            auth, host = proxy_str.split("@", 1)
            result["server"] = f"http://{host}"
            if ":" in auth:
                result["username"], result["password"] = auth.split(":", 1)
    return result if "server" in result else None


def _interpolate(text, vars):
    if not isinstance(text, str):
        return text
    result = text
    for k, v in sorted(vars.items(), key=lambda x: -len(x[0])):
        if v is not None:
            result = result.replace("{" + k + "}", str(v))
    return result


def _auto_solve_captcha(page, context, captcha_solved, captcha_needed, vars, log_fn):
    """Автоматически обнаружить и решить капчу на странице."""
    max_solves = vars.get("_captcha_max", captcha_needed or 3)
    if captcha_solved >= max_solves:
        return captcha_solved

    try:
        # Проверяем Turnstile
        has_turnstile = page.evaluate("""() => {
            const ta = document.querySelector('textarea[name="cf-turnstile-response"]');
            if (ta && !ta.value) return 'turnstile_pending';
            if (ta && ta.value) return 'turnstile_done';
            const el = document.querySelector('[data-sitekey]');
            if (el) return 'turnstile_found';
            return 'none';
        }""")

        if has_turnstile == "turnstile_pending" or has_turnstile == "turnstile_found":
            sitekey = page.evaluate("""() => {
                const el = document.querySelector('[data-sitekey]');
                return el ? el.getAttribute('data-sitekey') : (
                    document.querySelector('textarea[name="cf-turnstile-response"]')?.getAttribute('data-sitekey') || ''
                );
            }""") or vars.get("turnstile_sitekey", "")
            if sitekey:
                log_fn(f"    [auto_captcha] Turnstile обнаружен, решаю...")
                _intercept_turnstile(page)
                _inject_turnstile_override(page)
                try:
                    page.wait_for_function("() => window.__turnstileCB !== null", timeout=8000)
                except Exception:
                    pass
                token = solve_turnstile(sitekey, page.url)
                _inject_token(page, token)
                captcha_solved += 1
                log_fn(f"    [auto_captcha] решён #{captcha_solved}")
                page.wait_for_timeout(1000)

        # Проверяем reCAPTCHA
        has_recaptcha = page.evaluate("""() => {
            const el = document.querySelector('#g-recaptcha-response, [name="g-recaptcha-response"]');
            if (el && !el.innerHTML) return 'recaptcha_pending';
            if (el && el.innerHTML) return 'recaptcha_done';
            return 'none';
        }""")
        if has_recaptcha == "recaptcha_pending":
            sitekey = page.evaluate("""() => {
                const el = document.querySelector('[data-sitekey]');
                return el?.getAttribute('data-sitekey') || '';
            }""") or vars.get("recaptcha_sitekey", "")
            if sitekey:
                log_fn(f"    [auto_captcha] reCAPTCHA обнаружен, решаю...")
                token = solve_turnstile(sitekey, page.url, task_type="recaptcha_v2")
                if token:
                    page.evaluate(f"""document.querySelector('#g-recaptcha-response, [name="g-recaptcha-response"]')
                        .innerHTML = '{token}'""")
                    captcha_solved += 1
                    log_fn(f"    [auto_captcha] reCAPTCHA решён #{captcha_solved}")
                page.wait_for_timeout(1000)

    except Exception as e:
        log_fn(f"    [auto_captcha] ошибка: {e}")

    return captcha_solved


# ─── Main engine ─────────────────────────────────────────────

def run_steps(service_name, steps, vars=None, headless=True, proxy_str=None, log_fn=print):
    if vars is None:
        vars = {}
    if proxy_str is None:
        proxy_str = _get_proxy()

    vars.setdefault("email", None)
    vars.setdefault("password", None)

    provider = None
    mail_ctx = None
    results = {}
    step_index = 0

    auto_captcha = vars.get("_auto_captcha", False)
    captcha_solved = 0
    captcha_needed = vars.get("_captcha_count", 0)
    captcha_auto_mode = auto_captcha

    for s in steps:
        if s.get("type") == "turnstile" or s.get("type") == "recaptcha":
            captcha_needed += 1

    with sync_playwright() as pw:
        launch_kwargs = dict(headless=headless)
        proxy = _parse_proxy(proxy_str) if proxy_str else None
        if proxy:
            launch_kwargs["proxy"] = proxy
            log_fn(f"[proxy] {proxy['server']}")

        browser = pw.chromium.launch(**launch_kwargs)
        context = browser.new_context(user_agent=UA, permissions=["clipboard-read", "clipboard-write"])
        page = context.new_page()

        try:
            while step_index < len(steps):
                step = steps[step_index]
                step_type = step.get("type", "")
                log_fn(f"  [{step_index}] {step_type}...")

                # ── Браузерные шаги ─────────────────────────

                if step_type == "goto":
                    url = _interpolate(step["url"], vars)
                    page.goto(url, wait_until="domcontentloaded")
                    try:
                        page.get_by_role("button", name="Allow all").click(timeout=2000)
                    except Exception:
                        pass

                elif step_type == "fill":
                    selector = _interpolate(step.get("selector", ""), vars)
                    value = _interpolate(step.get("value", ""), vars)
                    if selector:
                        page.locator(selector).first.fill(value)
                    elif step.get("role"):
                        page.get_by_role(step["role"], name=step.get("name", "")).fill(value)
                    else:
                        page.get_by_role("textbox").first.fill(value)
                    log_fn(f"    filled ({value[:20]})")

                elif step_type == "type":
                    selector = _interpolate(step.get("selector", ""), vars)
                    value = _interpolate(step.get("value", ""), vars)
                    delay = step.get("delay", 50)
                    el = page.locator(selector).first if selector else page.get_by_role("textbox").first
                    el.click()
                    for char in value:
                        page.keyboard.type(char)
                        time.sleep(delay / 1000)
                    log_fn(f"    typed ({value[:20]})")

                elif step_type == "click":
                    selector = _interpolate(step.get("selector", ""), vars)
                    text = _interpolate(step.get("text", ""), vars)
                    timeout = step.get("timeout", 5000)
                    if selector:
                        page.locator(selector).first.click(timeout=timeout, force=True)
                    elif text:
                        for variant in [text, text.lower(), text.capitalize()]:
                            try:
                                page.get_by_role("button", name=variant).click(timeout=timeout)
                                break
                            except Exception:
                                pass
                        else:
                            page.locator(f"button:has-text('{text}')").first.click(timeout=timeout, force=True)
                    log_fn(f"    clicked")

                elif step_type == "click_js":
                    text = _interpolate(step.get("text", ""), vars)
                    page.evaluate(f"""(txt) => {{
                        const els = document.querySelectorAll('button, a, input[type="submit"], [role="button"]');
                        for (const el of els) {{
                            if (el.textContent.includes(txt)) {{
                                el.dispatchEvent(new MouseEvent('click', {{bubbles:true,cancelable:true,view:window}}));
                                break;
                            }}
                        }}
                    }}""", text)
                    log_fn(f"    clicked (JS)")

                elif step_type == "select":
                    selector = _interpolate(step.get("selector", ""), vars)
                    option = _interpolate(step.get("option", ""), vars)
                    value = _interpolate(step.get("value", ""), vars)
                    el = page.locator(selector).first
                    if option:
                        el.select_option(label=option)
                    elif value:
                        el.select_option(value=value)
                    log_fn(f"    selected")

                elif step_type == "upload":
                    selector = _interpolate(step.get("selector", ""), vars)
                    path = _interpolate(step.get("path", ""), vars)
                    page.locator(selector).first.set_input_files(path)
                    log_fn(f"    uploaded")

                elif step_type == "wait":
                    ms = step.get("time", step.get("ms", 1000))
                    page.wait_for_timeout(ms)

                elif step_type == "wait_selector":
                    selector = _interpolate(step.get("selector", ""), vars)
                    timeout = step.get("timeout", 30000)
                    state = step.get("state", "visible")
                    page.wait_for_selector(selector, timeout=timeout, state=state)
                    log_fn(f"    селектор появился")

                elif step_type == "wait_while":
                    selector = _interpolate(step.get("selector", ""), vars)
                    timeout = step.get("timeout", 10000)
                    try:
                        page.wait_for_selector(selector, timeout=timeout, state="hidden")
                    except Exception:
                        pass
                    log_fn(f"    элемент скрыт")

                elif step_type == "screenshot":
                    path = _interpolate(step.get("path", f"screenshots/{service_name}_{int(time.time())}.png"), vars)
                    Path(path).parent.mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=path, full_page=step.get("full_page", False))
                    log_fn(f"    скриншот: {path}")

                elif step_type == "extract":
                    name = step.get("name", "extracted")
                    selector = _interpolate(step.get("selector", ""), vars)
                    attr = step.get("attr")
                    try:
                        if attr == "href":
                            val = page.locator(selector).first.get_attribute("href") or ""
                        elif attr:
                            val = page.locator(selector).first.get_attribute(attr) or ""
                        else:
                            val = page.locator(selector).first.text_content() or ""
                        vars[name] = val.strip()
                        log_fn(f"    {name} = {val[:50]}")
                    except Exception as e:
                        log_fn(f"    extract error: {e}")

                elif step_type == "extract_key":
                    patterns = [re.compile(p) for p in step.get("patterns", [])]
                    wide = re.compile(r'(?:sk-|rc_|fk-|feather-|key-)[A-Za-z0-9_-]{15,}')
                    save_as = step.get("save_as", "api_key")
                    val = None
                    try:
                        blob = page.evaluate("() => document.body.innerText")
                        for p in patterns + [wide]:
                            m = p.search(blob or "")
                            if m:
                                val = m.group(0)
                                break
                        if not val:
                            text = page.evaluate("""() => {
                                const els = document.querySelectorAll('input, textarea, [class*="key"], [class*="token"]');
                                return Array.from(els).map(e => e.value || e.textContent).join('\\n');
                            }""") or ""
                            for p in patterns + [wide]:
                                m = p.search(text)
                                if m:
                                    val = m.group(0)
                                    break
                    except Exception:
                        pass
                    if val:
                        vars[save_as] = val
                        log_fn(f"    key: {val}")
                    else:
                        log_fn("    key not found")

                elif step_type == "extract_cookie":
                    name = step.get("name", "")
                    save_as = step.get("save_as", name)
                    for c in context.cookies():
                        if c["name"] == name:
                            vars[save_as] = c["value"]
                            log_fn(f"    cookie {name} = {c['value'][:20]}...")
                            break

                elif step_type == "script":
                    js = step["js"]
                    try:
                        result = page.evaluate(js)
                        if step.get("save_as"):
                            vars[step["save_as"]] = result
                        log_fn(f"    JS выполнен")
                    except Exception as e:
                        log_fn(f"    script error: {e}")

                elif step_type == "inject":
                    html = _interpolate(step.get("html", ""), vars)
                    if html:
                        page.evaluate(f"document.body.insertAdjacentHTML('afterbegin', `{html}`)")
                        log_fn(f"    HTML инжектнут")

                elif step_type == "keyboard":
                    key = _interpolate(step.get("key", "Enter"), vars)
                    page.keyboard.press(key)
                    log_fn(f"    нажата клавиша {key}")

                elif step_type == "scroll":
                    x = step.get("x", 0)
                    y = step.get("y", 500)
                    page.evaluate(f"window.scrollTo({x}, {y})")
                    page.wait_for_timeout(300)
                    log_fn(f"    скролл")

                elif step_type == "check_element":
                    selector = _interpolate(step.get("selector", ""), vars)
                    text = _interpolate(step.get("text", ""), vars)
                    save_as = step.get("save_as", "element_exists")
                    timeout = step.get("timeout", 3000)
                    try:
                        if selector:
                            page.wait_for_selector(selector, timeout=timeout)
                        elif text:
                            page.get_by_role("button", name=text).wait_for(timeout=timeout)
                        vars[save_as] = True
                        log_fn(f"    элемент НАЙДЕН → {save_as}=True")
                    except Exception:
                        vars[save_as] = False
                        log_fn(f"    элемент НЕ НАЙДЕН → {save_as}=False")

                # ── Почта ───────────────────────────────────

                elif step_type == "email_create":
                    provider_name = _interpolate(step.get("provider", ""), vars) or None
                    provider = get_provider(provider_name)
                    max_retries = int(step.get("max_retries", 1))
                    email = None
                    for attempt in range(max_retries):
                        if attempt > 0:
                            log_fn(f"    ретраю email ({attempt+1}/{max_retries})...")
                        email, mail_ctx = provider.create()
                        log_fn(f"    email[{attempt+1}]: {email}")
                    vars["email"] = email
                    if "password" not in vars or not vars["password"]:
                        vars["password"] = _make_password()

                elif step_type == "wait_code":
                    if not provider or not mail_ctx:
                        log_fn("    [ERROR] нет почтового контекста")
                        step_index += 1
                        continue
                    timeout = step.get("timeout", 180)
                    save_as = step.get("save_as", "verification_code")
                    max_retries = int(step.get("max_retries", 1))
                    code = None
                    for attempt in range(max_retries):
                        if attempt > 0:
                            log_fn(f"    ретраю wait_code ({attempt+1}/{max_retries})...")
                            email, mail_ctx = provider.create()
                            vars["email"] = email
                            log_fn(f"    новый email: {email}")
                        log_fn(f"    жду код ({timeout}c)...")
                        code = provider.get_code(mail_ctx, timeout=timeout, interval=5)
                        if code:
                            vars[save_as] = code
                            log_fn(f"    код: {code}")
                            break
                        log_fn("    код не пришёл")
                    if not code:
                        raise TimeoutError("verification_code_not_found")

                elif step_type == "wait_email":
                    if not provider or not mail_ctx:
                        log_fn("    [ERROR] нет почтового контекста")
                        step_index += 1
                        continue
                    timeout = step.get("timeout", 180)
                    hints = step.get("hints")
                    max_retries = int(step.get("max_retries", 1))
                    link = None
                    for attempt in range(max_retries):
                        if attempt > 0:
                            log_fn(f"    ретраю wait_email ({attempt+1}/{max_retries})...")
                            email, mail_ctx = provider.create()
                            vars["email"] = email
                            log_fn(f"    новый email: {email}")
                        log_fn(f"    жду письмо ({timeout}c)...")
                        link = provider.wait_for_link(mail_ctx, timeout=timeout, interval=10, hints=hints)
                        if link:
                            vars["verify_link"] = link
                            log_fn(f"    ссылка: {link[:60]}...")
                            break
                        log_fn("    письмо не пришло")
                    if not link:
                        raise TimeoutError("verify_link_not_found")

                # ── Капча ───────────────────────────────────

                elif step_type == "turnstile":
                    sitekey = _interpolate(step.get("sitekey", ""), vars)
                    url = step.get("url")
                    if url:
                        page.goto(_interpolate(url, vars), wait_until="domcontentloaded")
                    _intercept_turnstile(page)
                    _inject_turnstile_override(page)
                    current_url = page.url
                    try:
                        page.wait_for_function("() => window.__turnstileCB !== null", timeout=8000)
                    except Exception:
                        log_fn("    Turnstile CB не найден, ищу data-sitekey...")
                        if not sitekey:
                            sitekey = page.evaluate(
                                "() => document.querySelector('[data-sitekey]')?.getAttribute('data-sitekey') || ''")
                    if not sitekey:
                        raise Exception("Turnstile sitekey не найден")
                    log_fn(f"    решаю Turnstile (sitekey: {sitekey[:20]}...)")
                    token = solve_turnstile(sitekey, current_url)
                    method = _inject_token(page, token)
                    if method == "noop":
                        log_fn("    inject noop, пробую перезагрузить с перехватом...")
                        page.reload(wait_until="domcontentloaded")
                        _intercept_turnstile(page)
                        _inject_turnstile_override(page)
                        try:
                            page.wait_for_function("() => window.__turnstileCB !== null", timeout=8000)
                        except Exception:
                            pass
                        _inject_token(page, token)
                    vars.setdefault("turnstile_token", token)
                    log_fn(f"    токен инжектнут ({method})")

                elif step_type == "recaptcha":
                    sitekey = _interpolate(step.get("sitekey", ""), vars)
                    version = step.get("version", "v2")
                    url = page.url
                    log_fn(f"    решаю reCAPTCHA {version}...")
                    task_type = f"recaptcha_{version}" if version in ("v2", "v3") else "recaptcha_v2"
                    token = solve_turnstile(sitekey, url, task_type=task_type)
                    if token:
                        page.evaluate(f"document.querySelector('#g-recaptcha-response, [name=\"g-recaptcha-response\"]')"
                                      f".innerHTML = '{token}'")
                        if version == "v3":
                            page.evaluate(f"document.querySelector('[name=\"g-recaptcha-response\"]')"
                                          f".innerHTML = '{token}'")
                    vars.setdefault("recaptcha_token", token)
                    log_fn(f"    reCAPTCHA решена")

                # ── HTTP ────────────────────────────────────

                elif step_type == "request":
                    method = step.get("method", "GET").upper()
                    url = _interpolate(step["url"], vars)
                    headers = {k: _interpolate(v, vars) for k, v in step.get("headers", {}).items()}
                    body_raw = step.get("body")
                    body = None
                    if body_raw:
                        if isinstance(body_raw, str):
                            body = _interpolate(body_raw, vars)
                        elif isinstance(body_raw, dict):
                            body = {k: _interpolate(v, vars) if isinstance(v, str) else v for k, v in body_raw.items()}
                    log_fn(f"    {method} {url}")
                    try:
                        if method == "GET":
                            resp = http_requests.get(url, headers=headers, timeout=30)
                        elif method == "POST":
                            resp = http_requests.post(url, headers=headers,
                                                       json=body if isinstance(body, dict) else None,
                                                       data=body if isinstance(body, str) else None, timeout=30)
                        elif method == "PUT":
                            resp = http_requests.put(url, headers=headers, json=body, timeout=30)
                        elif method == "DELETE":
                            resp = http_requests.delete(url, headers=headers, timeout=30)
                        else:
                            resp = http_requests.request(method, url, headers=headers, json=body, timeout=30)
                        log_fn(f"    status: {resp.status_code}")
                        if step.get("save_as"):
                            vars[step["save_as"]] = resp.text
                        if step.get("save_json"):
                            try:
                                vars[step["save_json"]] = resp.json()
                            except Exception:
                                pass
                        results[f"http_{step.get('save_as', step_index)}"] = resp.status_code
                    except Exception as e:
                        log_fn(f"    request error: {e}")
                        if not step.get("optional"):
                            raise

                elif step_type == "request_file":
                    url = _interpolate(step["url"], vars)
                    path = _interpolate(step.get("path", "downloaded_file"), vars)
                    Path(path).parent.mkdir(parents=True, exist_ok=True)
                    resp = http_requests.get(url, timeout=30)
                    with open(path, "wb") as f:
                        f.write(resp.content)
                    log_fn(f"    скачан: {path} ({len(resp.content)}b)")

                # ── Логика ──────────────────────────────────

                elif step_type == "if":
                    vars.pop("_skip_if_block", None)
                    var_name = step.get("var", "")
                    condition_value = step.get("equals", step.get("value", ""))
                    condition_value = _interpolate(str(condition_value), vars)
                    actual_value = str(vars.get(var_name, ""))
                    not_flag = step.get("not", False)

                    condition_met = (actual_value == condition_value)
                    if not_flag:
                        condition_met = not condition_met

                    if step.get("selector"):
                        try:
                            page.wait_for_selector(_interpolate(step["selector"], vars), timeout=3000)
                            condition_met = True
                        except Exception:
                            condition_met = False
                        if step.get("not"):
                            condition_met = not condition_met

                    if condition_met:
                        log_fn(f"    условие ВЫПОЛНЕНО")
                        sub = step.get("then", step.get("steps", []))
                        _exec_list(page, context, sub, vars, log_fn, results)
                        vars["_skip_if_block"] = True
                    else:
                        log_fn(f"    условие НЕ ВЫПОЛНЕНО")

                elif step_type == "elif":
                    skip = vars.get("_skip_if_block", False)
                    if skip:
                        step_index += 1
                        continue
                    var_name = step.get("var", "")
                    condition_value = step.get("equals", step.get("value", ""))
                    condition_value = _interpolate(str(condition_value), vars)
                    actual_value = str(vars.get(var_name, ""))
                    not_flag = step.get("not", False)

                    condition_met = (actual_value == condition_value)
                    if not_flag:
                        condition_met = not condition_met

                    if step.get("selector"):
                        try:
                            page.wait_for_selector(_interpolate(step["selector"], vars), timeout=3000)
                            condition_met = True
                        except Exception:
                            condition_met = False
                        if step.get("not"):
                            condition_met = not condition_met

                    if condition_met:
                        log_fn(f"    условие ВЫПОЛНЕНО")
                        sub = step.get("then", step.get("steps", []))
                        _exec_list(page, context, sub, vars, log_fn, results)
                        vars["_skip_if_block"] = True
                    else:
                        log_fn(f"    условие НЕ ВЫПОЛНЕНО")

                elif step_type == "else":
                    skip = vars.get("_skip_if_block", False)
                    if not skip:
                        sub = step.get("then", step.get("steps", []))
                        _exec_list(page, context, sub, vars, log_fn, results)

                elif step_type == "switch":
                    var_name = step.get("var", "")
                    actual_value = str(vars.get(var_name, ""))
                    cases = step.get("cases", {})
                    matched = False
                    for case_value, case_steps in cases.items():
                        if str(case_value) == actual_value:
                            log_fn(f"    switch → case {case_value}")
                            _exec_list(page, context, case_steps, vars, log_fn, results)
                            matched = True
                            break
                    if not matched and "default" in step:
                        log_fn(f"    switch → default")
                        _exec_list(page, context, step["default"], vars, log_fn, results)

                elif step_type == "loop":
                    count = step.get("count", 1)
                    sub_steps = step.get("steps", [])
                    while_var = step.get("while_var", "")
                    for i in range(count):
                        if while_var and not vars.get(while_var):
                            log_fn(f"    loop остановлен: {while_var} = False")
                            break
                        vars["index"] = str(i)
                        vars["loop_i"] = i
                        log_fn(f"    loop {i+1}/{count}")
                        _exec_list(page, context, sub_steps, vars, log_fn, results)

                elif step_type == "break":
                    log_fn(f"    break")
                    break

                elif step_type == "return":
                    log_fn(f"    return")
                    browser.close()
                    results["success"] = True
                    results["email"] = vars.get("email")
                    results["password"] = vars.get("password")
                    return results

                elif step_type == "retry":
                    max_retries = step.get("max", 3)
                    sub_steps = step.get("steps", [])
                    for attempt in range(max_retries):
                        log_fn(f"    retry {attempt+1}/{max_retries}")
                        try:
                            _exec_list(page, context, sub_steps, vars, log_fn, results)
                            break
                        except Exception as e:
                            log_fn(f"    retry error: {e}")
                            if attempt == max_retries - 1:
                                raise
                            time.sleep(2)

                elif step_type == "try":
                    sub_steps = step.get("steps", [])
                    try:
                        _exec_list(page, context, sub_steps, vars, log_fn, results)
                    except Exception as e:
                        log_fn(f"    try error (ignored): {e}")

                # ── Данные ──────────────────────────────────

                elif step_type == "random":
                    kind = step.get("kind", "string")
                    save_as = step.get("save_as", "random_value")
                    if kind == "email":
                        vars[save_as] = _make_email()
                    elif kind == "password":
                        vars[save_as] = _make_password()
                    elif kind == "number":
                        vars[save_as] = _random_number(step.get("min", 100), step.get("max", 9999))
                    elif kind == "phone":
                        vars[save_as] = _random_phone()
                    elif kind == "name":
                        first, last = _random_name()
                        vars[save_as] = first
                        vars[f"{save_as}_first"] = first
                        vars[f"{save_as}_last"] = last
                    elif kind == "string":
                        length = step.get("length", 8)
                        vars[save_as] = _random_string(length)
                    elif kind == "choice":
                        items = step.get("items", [])
                        vars[save_as] = random.choice(items) if items else ""
                    log_fn(f"    {kind} → {save_as} = {str(vars.get(save_as, ''))[:30]}")

                elif step_type == "math":
                    a = step.get("a", "0")
                    b = step.get("b", "0")
                    op = step.get("op", "add")
                    save_as = step.get("save_as", "result")
                    a_val = _interpolate(str(a), vars)
                    b_val = _interpolate(str(b), vars)
                    try:
                        a_num = float(a_val) if a_val.replace(".", "").replace("-", "").isdigit() else a_val
                        b_num = float(b_val) if b_val.replace(".", "").replace("-", "").isdigit() else b_val
                        if op == "add":
                            result = a_num + b_num
                        elif op == "sub":
                            result = a_num - b_num
                        elif op == "mul":
                            result = a_num * b_num
                        elif op == "div":
                            result = a_num / b_num if b_num != 0 else 0
                        elif op == "concat":
                            result = str(a_num) + str(b_num)
                        else:
                            result = a_num
                        vars[save_as] = str(result)
                        log_fn(f"    {a_val} {op} {b_val} = {result}")
                    except Exception as e:
                        log_fn(f"    math error: {e}")

                elif step_type == "var_set":
                    var_name = step.get("var", "")
                    value = _interpolate(step.get("value", ""), vars)
                    vars[var_name] = value
                    log_fn(f"    {var_name} = {value[:40]}")

                elif step_type == "var_unset":
                    var_name = step.get("var", "")
                    vars.pop(var_name, None)
                    log_fn(f"    {var_name} удалена")

                elif step_type == "file_read":
                    path = _interpolate(step.get("path", ""), vars)
                    save_as = step.get("save_as", "file_content")
                    encoding = step.get("encoding", "utf-8")
                    try:
                        with open(path, "r", encoding=encoding) as f:
                            vars[save_as] = f.read()
                        log_fn(f"    прочитан: {path}")
                    except Exception as e:
                        log_fn(f"    file_read error: {e}")

                elif step_type == "file_write":
                    path = _interpolate(step.get("path", ""), vars)
                    content = _interpolate(step.get("content", ""), vars)
                    mode = step.get("mode", "w")
                    Path(path).parent.mkdir(parents=True, exist_ok=True)
                    with open(path, mode) as f:
                        f.write(content)
                    log_fn(f"    записан: {path}")

                elif step_type == "json_parse":
                    text = _interpolate(step.get("text", ""), vars)
                    save_as = step.get("save_as", "parsed_json")
                    try:
                        vars[save_as] = json.loads(text)
                        log_fn(f"    JSON распарсен")
                    except Exception as e:
                        log_fn(f"    json_parse error: {e}")

                # ── Пользовательские ────────────────────────

                elif step_type == "func":
                    func_name = step.get("name", "")
                    func_args = step.get("args", {})
                    save_as = step.get("save_as")
                    result = _call_custom_function(func_name, func_args, vars, log_fn)
                    if save_as:
                        vars[save_as] = result
                    log_fn(f"    func '{func_name}' → {str(result)[:40] if result else 'None'}")

                elif step_type == "takeover":
                    timeout = step.get("timeout", 300)
                    msg = _interpolate(step.get("message", "Ручное действие"), vars)
                    log_fn(f"    ⏸ {msg} (пауза {timeout}c)")
                    try:
                        page.wait_for_timeout(timeout * 1000)
                    except Exception:
                        pass

                elif step_type == "captcha_mode":
                    enabled = step.get("enabled", step.get("mode", "on")) in ("on", "auto", True)
                    captcha_auto_mode = enabled
                    if "max" in step:
                        vars["_captcha_max"] = step["max"]
                    s = step.get("sitekey", "")
                    if s:
                        vars["turnstile_sitekey"] = s
                    log_fn(f"    авто-капча {'ВКЛ' if enabled else 'ВЫКЛ'}")

                # ── Прочее ──────────────────────────────────

                elif step_type == "log":
                    msg = _interpolate(step.get("message", ""), vars)
                    log_fn(f"    {msg}")

                elif step_type == "save_result":
                    key = step.get("key", "")
                    var_name = step.get("var", "")
                    if key and var_name in vars:
                        results[key] = vars[var_name]

                # Авто-капча: проверяем после каждого шага
                if captcha_auto_mode or step.get("auto_captcha"):
                    captcha_solved = _auto_solve_captcha(page, context, captcha_solved, captcha_needed, vars, log_fn)

                step_index += 1

            browser.close()
            results["success"] = True
            results["email"] = vars.get("email")
            results["password"] = vars.get("password")
            return results

        except Exception as e:
            browser.close()
            results["success"] = False
            results["error"] = str(e)
            results["email"] = vars.get("email")
            results["step"] = step_index
            results["traceback"] = traceback.format_exc()
            return results


def _exec_list(page, context, steps, vars, log_fn, results):
    for step in steps:
        step_type = step.get("type", "")
        if step_type == "fill":
            s = _interpolate(step.get("selector", ""), vars)
            v = _interpolate(step.get("value", ""), vars)
            page.locator(s).first.fill(v)
        elif step_type == "click":
            t = _interpolate(step.get("text", ""), vars)
            try:
                page.get_by_role("button", name=t).click(timeout=3000)
            except Exception:
                page.locator(f"button:has-text('{t}')").first.click(timeout=3000, force=True)
        elif step_type == "wait":
            page.wait_for_timeout(step.get("time", 1000))
        elif step_type == "request":
            method = step.get("method", "GET").upper()
            url = _interpolate(step["url"], vars)
            headers = {k: _interpolate(v, vars) for k, v in step.get("headers", {}).items()}
            body = step.get("body")
            try:
                if method == "GET":
                    http_requests.get(url, headers=headers, timeout=15)
                else:
                    http_requests.post(url, headers=headers, json=body, timeout=15)
            except Exception:
                pass
        elif step_type == "var_set":
            vars[step["var"]] = _interpolate(step.get("value", ""), vars)
        elif step_type == "log":
            log_fn(f"    {_interpolate(step.get('message', ''), vars)}")
        elif step_type == "script":
            try:
                r = page.evaluate(step["js"])
                if step.get("save_as"):
                    vars[step["save_as"]] = r
            except Exception:
                pass
        elif step_type == "screenshot":
            path = _interpolate(step.get("path", f"debug_{int(time.time())}.png"), vars)
            try:
                page.screenshot(path=path)
            except Exception:
                pass
