#!/usr/bin/env python3
"""
Telegram бот для управления регистрациями.
Команды:
  /start     — главное меню
  /services  — список сервисов
  /farm N NAME — зарегистрировать N аккаунтов
  /keys      — все собранные API ключи
  /logs      — последние логи
  /config NAME — информация о сервисе
  /provider NAME PROVIDER — сменить провайдера
  /proxy PROXY — установить прокси
  /status    — состояние бота
"""
import json
import os
import sys
import time
import threading
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

sys.path.insert(0, str(Path(__file__).parent))

import telebot
from telebot import types

from core.register import register_from_config
from core.engine import _get_proxy

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
OWNER_ID = os.environ.get("OWNER_ID", "")

KEYS_FILE = Path(__file__).parent / "keys.txt"
LOGS_FILE = Path(__file__).parent / "bot_logs.txt"

bot = telebot.TeleBot(BOT_TOKEN)

# подменяемый провайдер для сервисов
PROVIDER_OVERRIDE = {}
PROXY_OVERRIDE = None
farm_running = False
farm_stop = False


def log(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    try:
        with open(LOGS_FILE, "a") as f:
            f.write(line + "\n")
    except Exception:
        pass


def save_key(service, email, key):
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {service} | {email} | {key}\n"
    with open(KEYS_FILE, "a") as f:
        f.write(line)


def read_keys():
    if not KEYS_FILE.exists():
        return "Нет ключей"
    return KEYS_FILE.read_text().strip() or "Нет ключей"


def read_logs(n=20):
    if not LOGS_FILE.exists():
        return "Нет логов"
    lines = LOGS_FILE.read_text().strip().split("\n")
    return "\n".join(lines[-n:])


def owner_only(func):
    def wrapper(message, *args, **kwargs):
        if OWNER_ID and str(message.from_user.id) != str(OWNER_ID):
            bot.reply_to(message, "⛔ Нет доступа")
            return
        return func(message, *args, **kwargs)
    return wrapper


def main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        types.KeyboardButton("📋 Список сервисов"),
        types.KeyboardButton("🚀 Зафармить"),
        types.KeyboardButton("🔑 Ключи"),
        types.KeyboardButton("📝 Логи"),
        types.KeyboardButton("ℹ️ Статус"),
        types.KeyboardButton("❌ Стоп"),
    )
    return markup


@bot.message_handler(commands=["start"])
def cmd_start(message):
    bot.send_message(
        message.chat.id,
        "🤖 *Turnstile Farmer Bot*\n\n"
        "Управление автоматической регистрацией\n\n"
        "/services — список сервисов\n"
        "/farm 5 SERVICE_NAME — зафармить 5 акков\n"
        "/keys — все ключи\n"
        "/logs — логи\n"
        "/config SERVICE_NAME — конфиг сервиса\n"
        "/provider SERVICE_NAME mailtm — сменить провайдера\n"
        "/proxy http://user:pass@ip:port — установить прокси\n"
        "/status — состояние\n"
        "/stop — остановить фарм\n"
        "/start — это меню",
        parse_mode="Markdown",
        reply_markup=main_menu(),
    )


@bot.message_handler(commands=["services"])
def cmd_services(message):
    from services_config import list_services, get_service
    names = list_services()
    if not names:
        bot.send_message(message.chat.id, "❌ Нет сервисов в services_config.py")
        return
    lines = ["📋 *Доступные сервисы:*"]
    for name in names:
        cfg = get_service(name)
        icon = cfg.get("icon", "🔧") if cfg else "🔧"
        name_str = cfg.get("name", name) if cfg else name
        has_keys = "🔑" if cfg and cfg.get("post_actions") else ""
        prov = PROVIDER_OVERRIDE.get(name) or (cfg.get("provider", "tempgmailer") if cfg else "tempgmailer")
        lines.append(f"  {icon} `{name}` — {name_str} {has_keys} (📧 {prov})")
    lines.append(f"\nИтого: {len(names)} сервисов")
    bot.send_message(message.chat.id, "\n".join(lines), parse_mode="Markdown")


@bot.message_handler(commands=["farm"])
def cmd_farm(message):
    global farm_running, farm_stop
    parts = message.text.split()
    if len(parts) < 2:
        bot.reply_to(message, "Использование: /farm N SERVICE_NAME\nНапример: /farm 5 имя_сервиса")
        return

    try:
        if parts[1].isdigit():
            count = int(parts[1])
            service_name = parts[2] if len(parts) > 2 else None
        else:
            count = 1
            service_name = parts[1]
    except (IndexError, ValueError):
        bot.reply_to(message, "Формат: /farm N SERVICE_NAME")
        return

    if not service_name:
        bot.reply_to(message, "Укажи имя сервиса. /services — список")
        return

    from services_config import get_service
    cfg = get_service(service_name)
    if not cfg:
        bot.reply_to(message, f"❌ Сервис '{service_name}' не найден")
        return

    if farm_running:
        bot.reply_to(message, "⚠️ Уже идёт фарм. Дождись конца или отправь /stop")
        return

    farm_stop = False
    farm_running = True
    msg = bot.send_message(message.chat.id,
                           f"🚀 Запускаю фарм {count}x `{service_name}`\n"
                           f"Провайдер: {PROVIDER_OVERRIDE.get(service_name, cfg.get('provider', 'tempgmailer'))}",
                           parse_mode="Markdown")

    def farm_thread():
        global farm_running, farm_stop
        results = []
        for i in range(count):
            if farm_stop:
                log(f"[farm] остановлен по запросу ({i}/{count})")
                break

            log(f"[farm] {service_name} {i+1}/{count}")
            try:
                proxy = PROXY_OVERRIDE or _get_proxy()
                result = register_from_config(
                    service_name=service_name,
                    proxy_str=proxy,
                    provider_name=PROVIDER_OVERRIDE.get(service_name),
                )
                results.append(result)
                status = "✅" if result.get("success") else "❌"
                err = result.get("error", "")
                email = result.get("email", "?")
                log(f"[farm] {status} {email} {err}")
                if result.get("api_key"):
                    save_key(service_name, email, result["api_key"])

                bot.send_message(
                    message.chat.id,
                    f"{status} `{service_name}` #{i+1}/{count}\n"
                    f"📧 {email}\n"
                    f"{'🔑 `' + result.get('api_key', '') + '`' if result.get('api_key') else ''}"
                    f"{'❌ ' + err if err else ''}"
                    f"\n{'='*20}",
                    parse_mode="Markdown",
                )
            except Exception as e:
                log(f"[farm] error: {e}")
                bot.send_message(message.chat.id, f"❌ Ошибка: {e}")

            if i < count - 1 and not farm_stop:
                time.sleep(5)

        farm_running = False
        success = sum(1 for r in results if r.get("success"))
        total = len(results)
        summary = (
            f"🏁 *Фарм завершён*\n"
            f"Сервис: `{service_name}`\n"
            f"Успешно: {success}/{total}\n"
            f"Ключи: {sum(1 for r in results if r.get('api_key'))}"
        )
        bot.send_message(message.chat.id, summary, parse_mode="Markdown")

    thread = threading.Thread(target=farm_thread, daemon=True)
    thread.start()


@bot.message_handler(commands=["stop"])
def cmd_stop(message):
    global farm_stop, farm_running
    if farm_running:
        farm_stop = True
        bot.reply_to(message, "⏹ Останавливаю фарм (после текущего)...")
    else:
        bot.reply_to(message, "Фарм не запущен")


@bot.message_handler(commands=["keys"])
def cmd_keys(message):
    keys = read_keys()
    if len(keys) > 4000:
        keys = keys[-4000:]
    bot.reply_to(message, f"🔑 *Ключи:*\n```\n{keys}\n```", parse_mode="Markdown")


@bot.message_handler(commands=["logs"])
def cmd_logs(message):
    logs = read_logs(30)
    if len(logs) > 4000:
        logs = logs[-4000:]
    bot.reply_to(message, f"📝 *Логи:*\n```\n{logs}\n```", parse_mode="Markdown")


@bot.message_handler(commands=["status"])
def cmd_status(message):
    global farm_running
    from services_config import list_services
    proxy = PROXY_OVERRIDE or os.environ.get("PROXY", "не установлен")
    if proxy and len(proxy) > 50:
        proxy = proxy[:50] + "..."
    bot.send_message(
        message.chat.id,
        f"ℹ️ *Статус*\n"
        f"Бот: {'✅' if BOT_TOKEN else '❌'} активен\n"
        f"Capzy: {'✅' if os.environ.get('CAPZY_KEY') else '❌'}\n"
        f"Сервисов: {len(list_services())}\n"
        f"Фарм: {'🏃' if farm_running else '⏹'} {'работает' if farm_running else 'стоит'}\n"
        f"Прокси: `{proxy}`",
        parse_mode="Markdown",
    )


@bot.message_handler(commands=["config"])
def cmd_config(message):
    parts = message.text.split()
    if len(parts) < 2:
        bot.reply_to(message, "Использование: /config SERVICE_NAME")
        return
    from services_config import get_service
    cfg = get_service(parts[1])
    if not cfg:
        bot.reply_to(message, f"❌ Сервис '{parts[1]}' не найден")
        return
    text = (
        f"📋 *{cfg.get('name', parts[1])}*\n"
        f"Провайдер: {PROVIDER_OVERRIDE.get(parts[1], cfg.get('provider', 'tempgmailer'))}\n"
        f"Шагов: {len(cfg.get('steps', []))}\n"
        f"Пост-действий: {len(cfg.get('post_actions', []))}\n"
    )
    bot.send_message(message.chat.id, text, parse_mode="Markdown")


@bot.message_handler(commands=["provider"])
def cmd_provider(message):
    parts = message.text.split()
    if len(parts) < 3:
        bot.reply_to(message, "Использование: /provider SERVICE_NAME PROVIDER\n"
                     "Провайдеры: tempgmailer, tempgmail, mailtm, dustmail")
        return
    from services_config import get_service
    cfg = get_service(parts[1])
    if not cfg:
        bot.reply_to(message, f"❌ Сервис '{parts[1]}' не найден")
        return
    PROVIDER_OVERRIDE[parts[1]] = parts[2]
    bot.reply_to(message, f"✅ Для `{parts[1]}` установлен провайдер `{parts[2]}`", parse_mode="Markdown")


@bot.message_handler(commands=["proxy"])
def cmd_proxy(message):
    global PROXY_OVERRIDE
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        PROXY_OVERRIDE = None
        bot.reply_to(message, "✅ Прокси сброшен, используется системный")
        return
    PROXY_OVERRIDE = parts[1]
    bot.reply_to(message, f"✅ Прокси установлен: `{parts[1][:50]}...`", parse_mode="Markdown")


@bot.message_handler(func=lambda m: m.text == "📋 Список сервисов")
def menu_services(message):
    cmd_services(message)


@bot.message_handler(func=lambda m: m.text == "🚀 Зафармить")
def menu_farm_prompt(message):
    bot.send_message(message.chat.id,
                     "Напиши: `/farm 5 SERVICE_NAME`\n"
                     "Где 5 — количество, SERVICE_NAME — имя сервиса",
                     parse_mode="Markdown")


@bot.message_handler(func=lambda m: m.text == "🔑 Ключи")
def menu_keys(message):
    cmd_keys(message)


@bot.message_handler(func=lambda m: m.text == "📝 Логи")
def menu_logs(message):
    cmd_logs(message)


@bot.message_handler(func=lambda m: m.text == "ℹ️ Статус")
def menu_status(message):
    cmd_status(message)


@bot.message_handler(func=lambda m: m.text == "❌ Стоп")
def menu_stop(message):
    cmd_stop(message)


@bot.message_handler(func=lambda m: True)
def fallback(message):
    text = message.text.strip()
    if text.startswith("/farm"):
        cmd_farm(message)
    elif text.startswith("/config"):
        cmd_config(message)
    elif text.startswith("/provider"):
        cmd_provider(message)
    elif text.startswith("/proxy"):
        cmd_proxy(message)
    else:
        bot.reply_to(message, "Используй кнопки меню или команды:\n"
                     "/start /services /farm /keys /logs /status /config /provider /proxy /stop")


def run():
    log("[bot] запуск...")
    if not BOT_TOKEN:
        print("❌ BOT_TOKEN не установлен")
        return
    try:
        bot.infinity_polling(timeout=30, long_polling_timeout=30)
    except Exception as e:
        log(f"[bot] error: {e}")
        time.sleep(5)
        run()


if __name__ == "__main__":
    run()
