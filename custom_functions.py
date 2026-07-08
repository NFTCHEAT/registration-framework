"""
╔══════════════════════════════════════════════════════════════╗
║  ТВОИ КАСТОМНЫЕ ФУНКЦИИ                                      ║
║                                                              ║
║  Определи здесь любую функцию — и вызывай её из шагов:       ║
║  {"type": "func", "name": "my_function",                     ║
║   "args": {...}, "save_as": "result"}                        ║
║                                                              ║
║  Функция получает:                                           ║
║    args  — словарь параметров из шага                        ║
║    vars  — все переменные (можно читать и менять)            ║
║    log   — функция для логирования                           ║
║                                                              ║
║  Функция может вернуть любое значение — оно попадёт в vars   ║
╚══════════════════════════════════════════════════════════════╝
"""
import random
import string
import json
import re
import hashlib


def generate_profile(args, vars, log):
    """
    Сгенерировать профиль: имя, фамилию, телефон, адрес.
    Пример шага:
      {"type": "func", "name": "generate_profile",
       "args": {"country": "US"}, "save_as": "profile"}
    """
    country = args.get("country", "US")
    age = args.get("age", "25")

    first_names = {
        "US": ["John", "Jane", "Mike", "Anna", "David", "Sarah", "Alex", "Emma", "Chris", "Lisa"],
        "RU": ["Александр", "Мария", "Дмитрий", "Анна", "Сергей", "Елена"],
    }
    last_names = {
        "US": ["Smith", "Johnson", "Brown", "Lee", "Wang", "Kim", "Davis", "Miller", "Wilson", "Moore"],
        "RU": ["Иванов", "Петров", "Сидоров", "Кузнецов", "Смирнова"],
    }

    first = random.choice(first_names.get(country, first_names["US"]))
    last = random.choice(last_names.get(country, last_names["US"]))

    phone = f"+1{random.randint(200,999)}{random.randint(100,999)}{random.randint(1000,9999)}"

    if age == "random":
        age = str(random.randint(18, 65))

    log(f"    [func] профиль: {first} {last}, {age} лет")

    # Можно менять vars напрямую
    vars["profile_first"] = first
    vars["profile_last"] = last
    vars["profile_phone"] = phone
    vars["profile_age"] = age

    return {
        "first": first,
        "last": last,
        "phone": phone,
        "age": age,
        "full_name": f"{first} {last}",
        "country": country,
    }


def decode_token(args, vars, log):
    """
    Декодировать JWT токен и извлечь данные.
    Пример:
      {"type": "func", "name": "decode_token",
       "args": {"token_var": "auth_token"}, "save_as": "token_data"}
    """
    token_var = args.get("token_var", "auth_token")
    token = vars.get(token_var, "")

    if not token:
        log("    [func] токен пустой")
        return None

    try:
        parts = token.split(".")
        if len(parts) == 3:
            payload = parts[1]
            payload += "=" * (4 - len(payload) % 4)
            decoded = json.loads(base64_decode(payload))
            log(f"    [func] JWT payload: {json.dumps(decoded)[:100]}")
            return decoded
    except Exception as e:
        log(f"    [func] ошибка декодирования: {e}")
    return None


def base64_decode(s):
    import base64
    return base64.b64decode(s).decode("utf-8")


def check_response(args, vars, log):
    """
    Проверить ответ API на наличие ключа/ошибки.
    Пример:
      {"type": "func", "name": "check_response",
       "args": {"response_var": "api_response", "key_path": "key"}, "save_as": "api_key"}
    """
    response_var = args.get("response_var", "api_response")
    key_path = args.get("key_path", "key")
    default = args.get("default", "")

    data = vars.get(response_var, {})

    if isinstance(data, str):
        try:
            data = json.loads(data)
        except Exception:
            pass

    if isinstance(data, dict):
        result = data
        for part in key_path.split("."):
            if isinstance(result, dict):
                result = result.get(part, {})
            else:
                result = default
                break
        if result and not isinstance(result, dict):
            log(f"    [func] найден: {key_path} = {str(result)[:40]}")
            return result

    log(f"    [func] {key_path} не найден в ответе")
    return default


def proxy_rotator(args, vars, log):
    """
    Получить прокси из списка (циклически).
    Пример:
      {"type": "func", "name": "proxy_rotator",
       "args": {"list_var": "proxy_list"}, "save_as": "proxy"}
    """
    list_var = args.get("list_var", "proxy_list")
    proxies = vars.get(list_var, "")

    if isinstance(proxies, str):
        proxies = [p.strip() for p in proxies.split("\n") if p.strip()]

    if not proxies:
        log("    [func] список прокси пуст")
        return None

    idx = vars.get("_proxy_index", 0)
    proxy = proxies[idx % len(proxies)]
    vars["_proxy_index"] = idx + 1

    log(f"    [func] прокси #{idx}: {proxy[:30]}...")
    return proxy


def generate_referral(args, vars, log):
    """
    Сгенерировать реферальный код.
    """
    prefix = args.get("prefix", "REF")
    length = args.get("length", 8)
    code = prefix + "".join(random.choices(string.ascii_uppercase + string.digits, k=length))
    log(f"    [func] реф. код: {code}")
    return code


def process_account(args, vars, log):
    """
    Финальная обработка аккаунта: сохранение в файл, отправка, и т.д.
    Пример:
      {"type": "func", "name": "process_account",
       "args": {"format": "csv", "file": "accounts.txt"}}
    """
    email = vars.get("email", "?")
    password = vars.get("password", "?")
    api_key = vars.get("api_key", "")
    service = vars.get("_service_name", "unknown")

    line = f"{service} | {email}:{password}"
    if api_key:
        line += f" | {api_key}"

    filepath = args.get("file", "accounts.txt")

    try:
        with open(filepath, "a") as f:
            f.write(line + "\n")
        log(f"    [func] сохранён в {filepath}")
    except Exception as e:
        log(f"    [func] ошибка сохранения: {e}")

    return {"saved": True, "line": line}
