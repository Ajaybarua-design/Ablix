"""Shared helpers: config, calendar, time, GitHub API."""
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
CALENDAR = json.loads((ROOT / "content" / "calendar.json").read_text(encoding="utf-8"))
TZ = ZoneInfo(CONFIG.get("timezone", "Asia/Kolkata"))

LABEL_DRAFT = "gbp-draft"
LABEL_APPROVED = "approved"
LABEL_PUBLISHED = "published"
LABEL_SKIPPED = "skipped"
LABEL_EXPIRED = "expired"
LABEL_FAILED = "publish-failed"
LABEL_REMINDED = "reminded"

APPROVE_WORDS = {"approve", "approved", "ok", "okay", "yes", "haan", "ha", "han", "post", "हाँ", "हां", "ठीक"}
SKIP_WORDS = {"skip", "reject", "no", "nahi", "cancel", "नहीं"}


def now_local() -> datetime:
    return datetime.now(TZ)


def publish_time_reached(post_date: str) -> bool:
    """True if the configured publish time on post_date has passed."""
    hh, mm = (int(x) for x in CONFIG.get("publish_time", "11:00").split(":"))
    y, m, d = (int(x) for x in post_date.split("-"))
    due = datetime(y, m, d, hh, mm, tzinfo=TZ)
    # GitHub cron can start a few minutes early/late; allow 10 min early.
    return now_local() >= due - timedelta(minutes=10)


def is_skip_day(date_str: str) -> bool:
    y, m, d = (int(x) for x in date_str.split("-"))
    return datetime(y, m, d).strftime("%A") in CONFIG.get("skip_weekdays", [])


def post_for_day(day: int) -> dict:
    return CALENDAR[(day - 1) % len(CALENDAR)]


# ---------------------------------------------------------------- GitHub API
class GitHub:
    def __init__(self):
        self.repo = os.environ["GITHUB_REPOSITORY"]
        self.s = requests.Session()
        self.s.headers.update({
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        })
        self.base = f"https://api.github.com/repos/{self.repo}"

    def _req(self, method, path, **kw):
        r = self.s.request(method, self.base + path, timeout=30, **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"GitHub {method} {path} -> {r.status_code}: {r.text[:500]}")
        return r.json() if r.text else {}

    def ensure_labels(self):
        colours = {LABEL_DRAFT: "1d76db", LABEL_APPROVED: "0e8a16", LABEL_PUBLISHED: "5319e7",
                   LABEL_SKIPPED: "cccccc", LABEL_EXPIRED: "cccccc", LABEL_FAILED: "d93f0b"}
        existing = {l["name"] for l in self._req("GET", "/labels?per_page=100")}
        for name, c in colours.items():
            if name not in existing:
                self._req("POST", "/labels", json={"name": name, "color": c})

    def issues(self, state="open", labels=LABEL_DRAFT):
        out, page = [], 1
        while True:
            batch = self._req("GET", f"/issues?state={state}&labels={labels}&per_page=100&page={page}")
            out += [i for i in batch if "pull_request" not in i]
            if len(batch) < 100:
                return out
            page += 1

    def issue(self, number):
        return self._req("GET", f"/issues/{number}")

    def create_issue(self, title, body, labels):
        return self._req("POST", "/issues", json={"title": title, "body": body, "labels": labels})

    def comment(self, number, body):
        return self._req("POST", f"/issues/{number}/comments", json={"body": body})

    def add_labels(self, number, labels):
        return self._req("POST", f"/issues/{number}/labels", json={"labels": labels})

    def remove_label(self, number, label):
        try:
            self._req("DELETE", f"/issues/{number}/labels/{label}")
        except RuntimeError:
            pass

    def close(self, number, reason="completed"):
        return self._req("PATCH", f"/issues/{number}", json={"state": "closed", "state_reason": reason})


# ------------------------------------------------------------- issue format
META_START, META_END = "<!-- GBP-META", "-->"
CAP_START, CAP_END = "<!-- CAPTION START -->", "<!-- CAPTION END -->"


def build_issue_body(meta: dict, post: dict, image_url: str) -> str:
    return f"""{META_START}
{json.dumps(meta, ensure_ascii=False)}
{META_END}
### 📅 {meta['date']} ({meta['weekday']}) · Day {meta['day']} · {post['pillar']}
**Topic:** {post['topic']}
**Posts to:** {", ".join(l['name'] for l in CONFIG['locations'])} at {CONFIG.get('publish_time', '11:00')} IST
**Button:** {meta['action']} → {meta['url']}

![post image]({image_url})

#### Caption (इसे edit करना हो तो issue को edit करें, सिर्फ़ इन दो lines के बीच का text post होगा)
{CAP_START}
{post['caption']}
{CAP_END}

---
**Approve करने के लिए:** Telegram में ✅ Approve दबाएँ (या यहाँ `approve` comment करें)
**आज post नहीं करना:** `skip` (यह topic अगली बार आएगा)
"""


def parse_issue_body(body: str):
    meta = json.loads(body.split(META_START, 1)[1].split(META_END, 1)[0].strip())
    caption = body.split(CAP_START, 1)[1].split(CAP_END, 1)[0].strip()
    return meta, caption

