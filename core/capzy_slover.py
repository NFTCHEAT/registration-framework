import os
import time
import requests

API_KEYS = []
for k in ["CAPZY_KEY", "CAPZY_KEY2", "CAPZY_KEY3", "CAPZY_KEY4", "CAPZY_KEY5"]:
    v = os.environ.get(k, "")
    if v:
        API_KEYS.append(v)

API_BASE = "https://api.capzy.ai"

TASK_TYPES = {
    "turnstile": "AntiTurnstileTaskProxyLess",
    "recaptcha_v2": "AntiRecaptchaV2TaskProxyLess",
    "recaptcha_v3": "AntiRecaptchaV3TaskProxyLess",
    "hcaptcha": "AntiHCaptchaTaskProxyLess",
    "geetest": "AntiGeetestTaskProxyLess",
}


def solve_turnstile(sitekey, url, api_key=None, max_retries=3, task_type="turnstile"):
    keys_to_try = [api_key] if api_key else API_KEYS
    if not keys_to_try:
        raise Exception("No CAPZY_KEY set in .env")

    cap_type = TASK_TYPES.get(task_type, task_type)
    if task_type != "turnstile":
        print(f"    [captcha] тип: {cap_type}")

    for key_idx, key in enumerate(keys_to_try):
        for attempt in range(max_retries):
            if attempt > 0:
                wait = attempt * 3
                print(f"    [captcha] повтор {attempt + 1}/{max_retries} (key {key_idx+1}) через {wait}с...")
                time.sleep(wait)

            try:
                task_data = {
                    "type": cap_type,
                    "websiteKey": sitekey,
                    "websiteURL": url,
                }
                task = requests.post(f"{API_BASE}/createTask", json={
                    "clientKey": key,
                    "task": task_data,
                }, timeout=30).json()

                task_id = task.get("taskId")
                if not task_id:
                    error_msg = str(task)
                    if "ZERO_BALANCE" in error_msg or "INSUFFICIENT" in error_msg.upper():
                        print(f"    [captcha] ключ {key_idx+1} пустой, переключаю...")
                        break
                    print(f"    [captcha] createTask failed: {error_msg[:100]}")
                    continue

                deadline = time.time() + 120
                while time.time() < deadline:
                    result = requests.post(f"{API_BASE}/getTaskResult", json={
                        "clientKey": key,
                        "taskId": task_id,
                    }, timeout=30).json()

                    status = result.get("status")
                    if status == "ready":
                        return result["solution"]["token"]
                    elif status == "failed":
                        error_msg = str(result)
                        print(f"    [captcha] solve failed: {error_msg[:100]}")
                        break
                    time.sleep(1)
                else:
                    print(f"    [captcha] timeout с ключом {key_idx+1}")
                    break
            except Exception as e:
                print(f"    [captcha] ошибка: {e}")
                continue

    raise Exception("Capzy все ключи исчерпаны")
