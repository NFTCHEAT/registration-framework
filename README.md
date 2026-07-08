# Registration Framework

Универсальный фреймворк для автоматической регистрации на любых сайтах через браузер с поддержкой Turnstile/reCAPTCHA/hCaptcha, почтовых провайдеров, Telegram бота и FastAPI сервера.

---

## Возможности

- Регистрация на любых сайтах — описание шагов в `services_config.py`
- Решение капчи: Cloudflare Turnstile, reCAPTCHA v2/v3, hCaptcha (через Capzy API) с резервными ключами
- 7 почтовых провайдеров: TempGmailer, TempGMail, MailTM, DustMail, TempMailLOL, **GuerrillaMail**, **TempMailIO**
- Извлечение verification code из письма (для сайтов без ссылки)
- Telegram бот: управление фармом через команды
- FastAPI сервер: интеграция с внешними системами
- 35+ типов шагов: fill, click, turnstile, recaptcha, request, if/else, loop, func, script...
- Резервные ключи Capzy (CAPZY_KEY2, CAPZY_KEY3...) — автоматический fallback при пустом балансе
- Авто-капча: автоматически находит и решает капчи на любом шаге
- Прокси (http/socks5)
- Кастомные Python-функции в `custom_functions.py`
- Валидация конфигов без запуска браузера

---

## Установка

```bash
# Зависимости
pip install -r requirements.txt

# Браузер
playwright install chromium

# Конфиг
cp .env.example .env
# Вставь CAPZY_KEY, BOT_TOKEN, OWNER_ID в .env
```

---

## Использование

```bash
# Решить Turnstile
bash start.sh solve 0x4AAAA... https://example.com

# Зарегистрировать аккаунт по конфигу
bash start.sh register имя_сервиса

# Список доступных сервисов
bash start.sh services

# Запустить Telegram бота
bash start.sh bot

# Запустить API сервер
bash start.sh api 8080

# Проверить конфиги
python3 validate.py
```

---

## Как добавить свой сайт

В `services_config.py` есть 5 закомментированных шаблонов:

| Шаблон | Описание |
|--------|----------|
| `my_service` | Стандартная: форма → Turnstile → API ключ |
| `auto_captcha` | Авто-капча на любом шаге, указан максимальный count |
| `multi_stage` | Многоэтапная: несколько страниц регистрации |
| `api_service` | reCAPTCHA + HTTP API + извлечение токена |
| `custom` | if/else, кастомные функции, несколько шагов логики |

**Что нужно сделать:** раскомментировать блок → заменить URL → селекторы → sitekey → сохранить. Готово.

### Пример конфига

```python
SERVICES = {
    "my_service": {
        "name": "Мой сервис",
        "email_provider": "tempgmailer",
        "steps": [
            {"type": "goto", "url": "https://example.com/register"},
            {"type": "fill", "selector": "#email", "value": "{email}"},
            {"type": "fill", "selector": "#password", "value": "{password}"},
            {"type": "turnstile", "sitekey": "0x4AAAA...", "action": "register"},
            {"type": "click", "text": "Sign up"},
            {"type": "wait_email", "hints": ["verify", "confirm"]},
            {"type": "goto", "url": "{verify_link}"},
            {"type": "request", "method": "GET", "url": "https://api.example.com/key"},
            {"type": "save_result", "key": "api_key", "var": "auth_token"},
        ]
    }
}
```

---

## Все типы шагов

### Браузер
| Тип | Параметры | Описание |
|-----|-----------|----------|
| `goto` | `url` | Открыть страницу |
| `fill` | `selector`/`role`+`name`, `value` | Заполнить поле |
| `click` | `selector`/`text` | Нажать кнопку |
| `click_js` | `text` | Клик через JS (когда Playwright не берёт) |
| `type` | `selector`, `value`, `delay` | Медленный ввод текста (эмуляция человека) |
| `select` | `selector`, `option`/`value` | Выбрать опцию из `<select>` |
| `focus` | `selector` | Фокус на элементе |
| `scroll` | `x`, `y` | Скролл страницы |
| `wait` | `time` (ms) | Пауза |
| `wait_selector` | `selector`, `timeout` | Ждать появления элемента |
| `script` | `js`, `save_as` | Выполнить JS в браузере |
| `inject` | `js` | Вставить JS на страницу |
| `extract` | `selector`, `attr`, `save_as` | Извлечь атрибут элемента |
| `extract_key` | `pattern` (regex), `save_as` | Извлечь данные из body по regex |
| `screenshot` | `path` | Скриншот |
| `takeover` | `timeout`, `message` | Пауза для ручного действия |

### Капча
| Тип | Параметры | Описание |
|-----|-----------|----------|
| `turnstile` | `sitekey`, `action`, `save_as` | Решить Cloudflare Turnstile |
| `recaptcha` | `sitekey`, `version`, `save_as` | Решить reCAPTCHA |
| `captcha_mode` | `enabled` (on/off), `max` | Включить авто-капчу для всех шагов |

### Почта
| Тип | Параметры | Описание |
|-----|-----------|----------|
| `email_create` | `provider` (опц.), `max_retries` (1) | Создать временную почту (N попыток при заблокированном домене) |
| `wait_email` | `timeout`, `hints`, `max_retries` (1) | Ждать письмо и извлечь ссылку (авто-ретрай с новым email) |
| `wait_code` | `timeout`, `save_as` (default: `verification_code`), `max_retries` (1) | Ждать письмо и извлечь код подтверждения (авто-ретрай с новым email) |

### HTTP запросы
| Тип | Параметры | Описание |
|-----|-----------|----------|
| `request` | `method`, `url`, `headers`, `body`, `save_as`, `save_json` | Выполнить HTTP запрос |
| `request_file` | `url`, `path` | Скачать файл |

### Логика
| Тип | Параметры | Описание |
|-----|-----------|----------|
| `if` / `elif` | `var`, `equals`/`value`, `not`, `selector`, `then` | Условие |
| `else` | `then` | Иначе |
| `switch` | `var`, `cases`, `default` | Множественный выбор |
| `loop` | `count`, `steps` | Цикл (доступна `{loop_i}`) |
| `try` | `steps`, `catch` | Обработка ошибок |
| `retry` | `count`, `delay` | Повторить шаг при ошибке |

### Данные
| Тип | Параметры | Описание |
|-----|-----------|----------|
| `random` | `kind` (email/password/name/phone/uuid), `save_as` | Генерация данных |
| `var_set` | `var`, `value` | Установить переменную |
| `file_read` | `path`, `save_as` | Прочитать файл |
| `file_write` | `path`, `value` | Записать файл |
| `save_result` | `key`, `var` | Сохранить результат регистрации |

### Расширения
| Тип | Параметры | Описание |
|-----|-----------|----------|
| `func` | `name`, `args` | Вызвать функцию из `custom_functions.py` |
| `log` | `message` | Логирование |

---

## Telegram бот

```bash
bash start.sh bot
```

| Команда | Описание |
|---------|----------|
| `/farm N SERVICE` | Запустить N параллельных регистраций |
| `/stop` | Остановить все регистрации |
| `/services` | Список доступных сервисов и их статус |
| `/keys` | Все собранные API ключи |
| `/logs` | Последние логи |
| `/config NAME` | Показать конфиг сервиса |
| `/provider NAME PROVIDER` | Сменить почтовый провайдер |
| `/proxy URL` | Установить прокси |

---

## API (FastAPI)

```bash
bash start.sh api 8080
```

| Метод | Путь | Описание |
|-------|------|----------|
| POST | `/register-service` | Зарегистрировать аккаунт |
| GET | `/services` | Список сервисов |
| GET | `/keys` | Все ключи |
| POST | `/keys` | Сохранить ключ |
| GET | `/health` | Проверка сервера |

---

## Переменные (подстановка)

В `fill`, `click`, `goto`, `request`, `script` можно использовать `{var_name}`:

- `{email}` — созданная почта
- `{password}` — пароль
- `{verify_link}` — ссылка из письма
- `{turnstile_token}` / `{recaptcha_token}` — токен капчи
- `{auth_token}` — любой токен
- `{api_key}` — API ключ
- `{index}` — номер аккаунта в фарме
- `{loop_i}` — итерация цикла
- Любые свои через `var_set`

---

## Кастомные функции

В `custom_functions.py` можно написать свои функции и вызывать их из шагов:

```python
def generate_profile(args, vars, log_fn):
    return {"full_name": "John Doe", "age": "25"}

def proxy_rotator(args, vars, log_fn):
    return {"proxy": "http://user:pass@ip:port"}
```

В конфиге:
```python
{"type": "func", "name": "generate_profile", "save_as": "profile"}
```

---

## Переменные окружения (.env)

| Переменная | Обязательно | Описание |
|------------|-------------|----------|
| `CAPZY_KEY` | ✅ | Ключ Capzy API для решения капчи |
| `CAPZY_KEY2` | ❌ | Резервный ключ Capzy (fallback при пустом балансе) |
| `CAPZY_KEY3` | ❌ | Ещё один резервный ключ |
| `BOT_TOKEN` | ❌ | Токен Telegram бота (опционально) |
| `OWNER_ID` | ❌ | Telegram ID владельца |
| `PROXY` | ❌ | Один прокси (http/socks5://user:pass@host:port) |
| `PROXY_LIST` | ❌ | Список прокси (построчно) |
| `DUSTMAIL_KEY` | ❌ | Ключ DustMail (если используется) |
| `TEMPMAIL_IO_KEY` | ❌ | Ключ TempMail.io (премиум, не бесплатный) |
| `PORT` | ❌ | Порт API сервера (по умолч. 8000) |

---

## Структура проекта

```
registration-framework/
├── services_config.py           # Конфиг сервисов (только его трогаешь)
├── custom_functions.py          # Твои функции на Python
├── core/
│   ├── engine.py                # Step Engine (35+ типов шагов)
│   ├── capzy_slover.py          # Решение капчи (Turnstile, reCAPTCHA, hCaptcha)
│   ├── mail_providers.py        # 7 почтовых провайдеров
│   └── register.py              # Facade
├── bot.py                       # Telegram бот
├── api.py                       # FastAPI сервер
├── main.py                      # CLI
├── start.sh                     # Точка входа
├── validate.py                  # Проверка конфигов
├── requirements.txt             # Зависимости
├── .env.example                 # Пример конфига
└── README.md                    # Этот файл
```

---

## Лицензия

MIT
