import html
import os
import random
import re
import time
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
LINK_RE = re.compile(r'https?://[^\s"\'<>)]+', re.IGNORECASE)
VERIFY_HINTS = ("verify", "confirm", "activate", "token", "email", "auth", "magic", "link")


def _pick_verify_link(text, hints=None):
    if not text:
        return None
    if hints is None:
        hints = VERIFY_HINTS
    candidates = LINK_RE.findall(text)
    for url in candidates:
        low = url.lower()
        if any(h in low for h in hints):
            return _clean(url)
    for url in candidates:
        if any(h in url.lower() for h in hints):
            return _clean(url)
    if candidates:
        return _clean(candidates[0])
    return None


def _clean(url):
    return html.unescape(url).rstrip('".,)')


class TempGmailer:
    name = "tempgmailer"
    base = "https://tempgmailer.com"

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": UA})

    def _get_csrf(self):
        r = self.session.get(self.base, timeout=15)
        m = re.search(r'<meta\s+name="csrf-token"\s+content="([^"]+)"', r.text)
        if not m:
            raise Exception("CSRF token not found")
        return m.group(1)

    def create(self):
        csrf = self._get_csrf()
        r = self.session.post(f"{self.base}/get-gmail", data={"refresh": "0", "adblock": "0"}, headers={
            "X-CSRF-TOKEN": csrf, "X-Requested-With": "XMLHttpRequest",
        }, timeout=15)
        data = r.json()
        if not data.get("success"):
            raise Exception(f"TempGmailer create failed: {data}")
        email = data["data"]["email"]
        return email, {"csrf": csrf, "email": email, "session": self.session}

    def wait_for_link(self, ctx, timeout=360, interval=5, hints=None):
        email = ctx["email"]
        session = ctx.get("session", self.session)
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                r = session.post(f"{self.base}/get-inbox", data={"email": email, "adblock": "0"}, headers={
                    "X-CSRF-TOKEN": ctx["csrf"], "X-Requested-With": "XMLHttpRequest",
                }, timeout=15)
                if r.status_code == 200:
                    data = r.json()
                    if data.get("success") and data.get("data", {}).get("messages"):
                        for msg in data["data"]["messages"]:
                            body = msg.get("intro", "") or ""
                            link = _pick_verify_link(body, hints)
                            if link:
                                return link
            except Exception:
                pass
            time.sleep(interval)
        return None


class MailTM:
    name = "mailtm"
    base = "https://api.mail.tm"

    def create(self):
        domains = requests.get(f"{self.base}/domains", timeout=15).json()
        domain = domains["hydra:member"][0]["domain"]
        addr = f"{self._random_name()}@{domain}"
        pw = "TempPass123!"
        requests.post(f"{self.base}/accounts", json={"address": addr, "password": pw}, timeout=15).raise_for_status()
        tok = requests.post(f"{self.base}/token", json={"address": addr, "password": pw}, timeout=15).json()
        return addr, {"id": tok.get("id", ""), "token": tok["token"]}

    def wait_for_link(self, ctx, timeout=360, interval=5, hints=None):
        h = {"Authorization": f"Bearer {ctx['token']}"}
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                r = requests.get(f"{self.base}/messages", headers=h, timeout=15)
                msgs = r.json().get("hydra:member", [])
                if msgs:
                    mid = msgs[0]["id"]
                    rr = requests.get(f"{self.base}/messages/{mid}", headers=h, timeout=15)
                    data = rr.json()
                    body = data.get("html") or data.get("text") or ""
                    link = _pick_verify_link(body, hints)
                    if link:
                        return link
            except Exception:
                pass
            time.sleep(interval)
        return None

    @staticmethod
    def _random_name():
        import string
        return "".join(random.choices(string.ascii_lowercase + string.digits, k=12))


class TempGMail:
    name = "tempgmail"
    base = "https://temp-gmail.com"

    def create(self):
        r = requests.get(f"{self.base}/api/v1/inbox", timeout=15)
        data = r.json()
        return data["email"], {"token": data.get("token", "")}

    def wait_for_link(self, ctx, timeout=360, interval=5, hints=None):
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                r = requests.get(f"{self.base}/api/v1/inbox/{ctx['token']}", timeout=15)
                msgs = r.json().get("messages", [])
                for msg in msgs:
                    body = msg.get("html") or msg.get("text") or ""
                    link = _pick_verify_link(body, hints)
                    if link:
                        return link
            except Exception:
                pass
            time.sleep(interval)
        return None


class DustMail:
    name = "dustmail"
    base = "https://dustmail.net"
    key = os.environ.get("DUSTMAIL_KEY", "")

    def create(self):
        h = {"User-Agent": UA, "Authorization": f"Bearer {self.key}"}
        r = requests.post(self.base + "/api/v1/inbox", headers=h, timeout=15)
        if r.status_code != 200:
            raise Exception(f"DustMail error: {r.status_code}")
        data = r.json()["data"]
        return data["email"], {"inbox_id": data["id"]}

    def wait_for_link(self, ctx, timeout=360, interval=5, hints=None):
        inbox_id = ctx["inbox_id"]
        h = {"User-Agent": UA, "Authorization": f"Bearer {self.key}"}
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                r = requests.get(f"{self.base}/api/v1/inbox/{inbox_id}", headers=h, timeout=15)
                if r.status_code == 200:
                    emails = r.json().get("data", {}).get("emails", [])
                    for m in emails:
                        body = m.get("html") or m.get("text") or ""
                        link = _pick_verify_link(body, hints)
                        if link:
                            return link
            except Exception:
                pass
            time.sleep(interval)
        return None


PROVIDERS = [TempGmailer, TempGMail, MailTM, DustMail]


def pick_provider(name=None):
    for cls in PROVIDERS:
        if cls.name == name:
            return cls()
    return TempGmailer()
