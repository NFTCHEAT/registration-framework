import os
import time
import requests

API_KEY = os.environ.get("CAPZY_KEY", "")
API_BASE = "https://api.capzy.ai"


TASK_TYPES = {
    "turnstile": "AntiTurnstileTaskProxyLess",
    "recaptcha_v2": "AntiRecaptchaV2TaskProxyLess",
    "recaptcha_v3": "AntiRecaptchaV3TaskProxyLess",
    "hcaptcha": "AntiHCaptchaTaskProxyLess",
    "geetest": "AntiGeetestTaskProxyLess",
}


def solve_turnstile(sitekey, url, api_key=None, max_retries=3, task_type="turnstile"):
    if api_key is None:
        api_key = API_KEY

    cap_type = TASK_TYPES.get(task_type, task_type)
    if task_type != "turnstile":
        print(f"    [captcha] тип: {cap_type}")

    last_error = None
    for attempt in range(max_retries):
        if attempt > 0:
            wait = attempt * 3
            print(f"    [captcha] повтор {attempt + 1}/{max_retries} через {wait}с...")
            time.sleep(wait)

        try:
            task_data = {
                "type": cap_type,
                "websiteKey": sitekey,
                "websiteURL": url,
            }
            task = requests.post(f"{API_BASE}/createTask", json={
                "clientKey": api_key,
                "task": task_data,
            }, timeout=30).json()

            task_id = task.get("taskId")
            if not task_id:
                last_error = Exception(f"Capzy createTask failed: {task}")
                continue

            deadline = time.time() + 120
            while time.time() < deadline:
                result = requests.post(f"{API_BASE}/getTaskResult", json={
                    "clientKey": api_key,
                    "taskId": task_id,
                }, timeout=30).json()

                status = result.get("status")
                if status == "ready":
                    return result["solution"]["token"]
                elif status == "failed":
                    last_error = Exception(f"Capzy solve failed: {result}")
                    break
                time.sleep(1)
            else:
                last_error = Exception("Capzy solve timeout")
        except Exception as e:
            last_error = e
            continue

    raise last_error or Exception("Capzy all retries exhausted")
