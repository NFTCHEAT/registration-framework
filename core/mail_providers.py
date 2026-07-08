import html
import json
import os
import random
import re
import time
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
LINK_RE = re.compile(r'https?://[^\s"\'<>)]+', re.IGNORECASE)
CODE_RE = re.compile(r'\b(\d{4,8})\b')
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


def _pick_code(text):
    if not text:
        return None
    m = CODE_RE.search(text)
    return m.group(1) if m else None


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

    def _get_messages(self, ctx):
        email = ctx["email"]
        session = ctx.get("session", self.session)
        try:
            r = session.post(f"{self.base}/get-inbox", data={"email": email, "adblock": "0"}, headers={
                "X-CSRF-TOKEN": ctx["csrf"], "X-Requested-With": "XMLHttpRequest",
            }, timeout=15)
            if r.status_code == 200:
                data = r.json()
                if data.get("success") and data.get("data", {}).get("messages"):
                    return data["data"]["messages"]
        except Exception:
            pass
        return []

    def wait_for_link(self, ctx, timeout=360, interval=5, hints=None):
        deadline = time.time() + timeout
        while time.time() < deadline:
            for msg in self._get_messages(ctx):
                body = msg.get("intro", "") or ""
                link = _pick_verify_link(body, hints)
                if link:
                    return link
            time.sleep(interval)
        return None

    def get_code(self, ctx, timeout=360, interval=5):
        deadline = time.time() + timeout
        while time.time() < deadline:
            for msg in self._get_messages(ctx):
                body = msg.get("intro", "") or msg.get("body", "") or ""
                code = _pick_code(body)
                if code:
                    return code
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

    def _get_body(self, ctx):
        h = {"Authorization": f"Bearer {ctx['token']}"}
        try:
            r = requests.get(f"{self.base}/messages", headers=h, timeout=15)
            msgs = r.json().get("hydra:member", [])
            if msgs:
                mid = msgs[0]["id"]
                rr = requests.get(f"{self.base}/messages/{mid}", headers=h, timeout=15)
                return rr.json().get("html") or rr.json().get("text") or ""
        except Exception:
            pass
        return ""

    def wait_for_link(self, ctx, timeout=360, interval=5, hints=None):
        deadline = time.time() + timeout
        while time.time() < deadline:
            body = self._get_body(ctx)
            if body:
                link = _pick_verify_link(body, hints)
                if link:
                    return link
            time.sleep(interval)
        return None

    def get_code(self, ctx, timeout=360, interval=5):
        deadline = time.time() + timeout
        while time.time() < deadline:
            body = self._get_body(ctx)
            if body:
                code = _pick_code(body)
                if code:
                    return code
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

    def _get_messages(self, ctx):
        try:
            r = requests.get(f"{self.base}/api/v1/inbox/{ctx['token']}", timeout=15)
            return r.json().get("messages", [])
        except Exception:
            return []

    def wait_for_link(self, ctx, timeout=360, interval=5, hints=None):
        deadline = time.time() + timeout
        while time.time() < deadline:
            for msg in self._get_messages(ctx):
                body = msg.get("html") or msg.get("text") or ""
                link = _pick_verify_link(body, hints)
                if link:
                    return link
            time.sleep(interval)
        return None

    def get_code(self, ctx, timeout=360, interval=5):
        deadline = time.time() + timeout
        while time.time() < deadline:
            for msg in self._get_messages(ctx):
                body = msg.get("html") or msg.get("text") or ""
                code = _pick_code(body)
                if code:
                    return code
            time.sleep(interval)
        return None


class TempMailLOL:
    name = "tempmail_lol"
    base = "https://api.tempmail.lol"

    def create(self):
        r = requests.post(f"{self.base}/v2/inbox/create", json={},
            headers={"Content-Type": "application/json", "Accept": "application/json"}, timeout=15)
        if r.status_code != 200:
            raise Exception(f"TempMailLOL create failed: {r.status_code} {r.text}")
        data = r.json()
        if "address" not in data:
            raise Exception(f"TempMailLOL no address: {data}")
        return data["address"], {"token": data["token"]}

    def wait_for_link(self, ctx, timeout=360, interval=5, hints=None):
        token = ctx["token"]
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                r = requests.get(f"{self.base}/v2/inbox", params={"token": token},
                    headers={"Accept": "application/json"}, timeout=15)
                if r.status_code == 200:
                    for em in r.json().get("emails", []):
                        body = em.get("body", "") or em.get("html", "") or ""
                        link = _pick_verify_link(body, hints)
                        if link:
                            return link
            except Exception:
                pass
            time.sleep(interval)
        return None

    def get_code(self, ctx, timeout=360, interval=5):
        token = ctx["token"]
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                r = requests.get(f"{self.base}/v2/inbox", params={"token": token},
                    headers={"Accept": "application/json"}, timeout=15)
                if r.status_code == 200:
                    for em in r.json().get("emails", []):
                        body = em.get("body", "") or em.get("html", "") or em.get("text", "") or str(em)
                        code = _pick_code(body)
                        if code:
                            return code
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

    def _get_emails(self, ctx):
        inbox_id = ctx["inbox_id"]
        h = {"User-Agent": UA, "Authorization": f"Bearer {self.key}"}
        try:
            r = requests.get(f"{self.base}/api/v1/inbox/{inbox_id}", headers=h, timeout=15)
            if r.status_code == 200:
                return r.json().get("data", {}).get("emails", [])
        except Exception:
            pass
        return []

    def wait_for_link(self, ctx, timeout=360, interval=5, hints=None):
        deadline = time.time() + timeout
        while time.time() < deadline:
            for m in self._get_emails(ctx):
                body = m.get("html") or m.get("text") or ""
                link = _pick_verify_link(body, hints)
                if link:
                    return link
            time.sleep(interval)
        return None

    def get_code(self, ctx, timeout=360, interval=5):
        deadline = time.time() + timeout
        while time.time() < deadline:
            for m in self._get_emails(ctx):
                body = m.get("html") or m.get("text") or ""
                code = _pick_code(body)
                if code:
                    return code
            time.sleep(interval)
        return None


class GuerrillaMail:
    name = "guerrillamail"
    base = "https://api.guerrillamail.com/ajax.php"

    def create(self):
        r = requests.get(self.base, params={"f": "get_email_address", "ip": "127.0.0.1", "agent": UA},
            timeout=15)
        data = r.json()
        if "email_addr" not in data:
            raise Exception(f"GuerrillaMail create failed: {data}")
        return data["email_addr"], {"sid_token": data["sid_token"]}

    def _get_messages(self, ctx):
        try:
            r = requests.get(self.base, params={"f": "get_email_list", "sid_token": ctx["sid_token"], "offset": "0"},
                timeout=15)
            return r.json().get("list", [])
        except Exception:
            return []

    def _fetch_body(self, ctx, mail_id):
        try:
            r = requests.get(self.base, params={"f": "fetch_email", "sid_token": ctx["sid_token"], "email_id": mail_id},
                timeout=15)
            return r.json().get("mail_body", "") or ""
        except Exception:
            return ""

    def wait_for_link(self, ctx, timeout=360, interval=5, hints=None):
        deadline = time.time() + timeout
        while time.time() < deadline:
            for msg in self._get_messages(ctx):
                body = html.unescape(self._fetch_body(ctx, msg["mail_id"]))
                link = _pick_verify_link(body, hints)
                if link:
                    return link
            time.sleep(interval)
        return None

    def get_code(self, ctx, timeout=360, interval=5):
        deadline = time.time() + timeout
        while time.time() < deadline:
            for msg in self._get_messages(ctx):
                body = html.unescape(self._fetch_body(ctx, msg["mail_id"]))
                code = _pick_code(body)
                if code:
                    return code
            time.sleep(interval)
        return None


class TempMailIO:
    """temp-mail.io — требует TEMPMAIL_IO_KEY (премиум API, не бесплатный)."""
    name = "tempmail_io"
    base = "https://api.temp-mail.io"
    key = os.environ.get("TEMPMAIL_IO_KEY", "")

    def create(self):
        if not self.key:
            raise Exception("TempMailIO требует TEMPMAIL_IO_KEY в .env")
        r = requests.post(f"{self.base}/v1/emails", json={},
            headers={"Content-Type": "application/json", "X-API-Key": self.key}, timeout=15)
        if r.status_code != 200:
            raise Exception(f"TempMailIO create failed: {r.status_code} {r.text}")
        data = r.json()
        if "email" not in data:
            raise Exception(f"TempMailIO no email: {data}")
        return data["email"], {"email": data["email"]}

    def _get_messages(self, ctx):
        try:
            r = requests.get(f"{self.base}/v1/emails/{ctx['email']}/messages",
                headers={"Accept": "application/json", "X-API-Key": self.key}, timeout=15)
            if r.status_code == 200:
                msgs = r.json().get("messages", [])
                for m in msgs:
                    mid = m["id"]
                    detail = requests.get(f"{self.base}/v1/messages/{mid}",
                        headers={"Accept": "application/json", "X-API-Key": self.key}, timeout=15)
                    if detail.status_code == 200:
                        m["body_html"] = detail.json().get("body_html", "")
                        m["body_text"] = detail.json().get("body_text", "")
                return msgs
        except Exception:
            pass
        return []

    def wait_for_link(self, ctx, timeout=360, interval=5, hints=None):
        deadline = time.time() + timeout
        while time.time() < deadline:
            for msg in self._get_messages(ctx):
                body = html.unescape(msg.get("body_html") or msg.get("body_text") or "")
                link = _pick_verify_link(body, hints)
                if link:
                    return link
            time.sleep(interval)
        return None

    def get_code(self, ctx, timeout=360, interval=5):
        deadline = time.time() + timeout
        while time.time() < deadline:
            for msg in self._get_messages(ctx):
                body = html.unescape(msg.get("body_html") or msg.get("body_text") or "")
                code = _pick_code(body)
                if code:
                    return code
            time.sleep(interval)
        return None


PROVIDERS = [TempGmailer, TempGMail, MailTM, DustMail, TempMailLOL, GuerrillaMail, TempMailIO]


def pick_provider(name=None):
    for cls in PROVIDERS:
        if cls.name == name:
            return cls()
    return TempGmailer()
