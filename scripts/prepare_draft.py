"""Create the next post draft as a GitHub issue and notify for approval.

Runs every morning at 9:00 AM IST (see .github/workflows/draft.yml) for the same day.
Usage: python scripts/prepare_draft.py [--date YYYY-MM-DD] [--force]
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notify  # noqa: E402
import telegram  # noqa: E402
from common import (CONFIG, LABEL_APPROVED, LABEL_DRAFT, LABEL_EXPIRED, LABEL_PUBLISHED, ROOT,  # noqa: E402
                    GitHub, build_issue_body, is_skip_day, now_local, parse_issue_body, post_for_day)
from make_image import render  # noqa: E402


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def notify_draft(gh, issue, meta, post):
    header = (f"🗓️ GBP draft: {meta['date']} ({meta['weekday']}) · Day {meta['day']}\n"
              f"📌 {post['topic']}\n"
              f"⏰ {CONFIG.get('publish_time')} IST · Bangalore + Raipur\n"
              f"🔘 Button: {post['action']}")
    caption = parse_issue_body(issue["body"])[1]
    notify.email(f"GBP draft {meta['date']}: {post['topic']}",
                 f"{header}\n\n{caption}\n\nApprove: {issue['html_url']}")
    if not telegram.configured():
        print("Telegram not configured; approve on GitHub:", issue["html_url"])
        return
    telegram.check()
    telegram.send_draft(issue["number"], meta["image_url"], header, caption, issue["html_url"])
    gh.add_labels(issue["number"], ["notified"])
    print("Draft sent on Telegram")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="post date YYYY-MM-DD (default: today)")
    ap.add_argument("--force", action="store_true", help="create even on a skip weekday")
    args = ap.parse_args()

    target = args.date or now_local().strftime("%Y-%m-%d")
    if is_skip_day(target) and not args.force:
        print(f"{target} is a skip day; nothing to do.")
        return

    gh = GitHub()
    gh.ensure_labels()

    open_drafts = []
    for issue in gh.issues("open", LABEL_DRAFT):
        meta, _ = parse_issue_body(issue["body"])
        names = {l["name"] for l in issue["labels"]}
        if meta["date"] == target:
            print(f"Draft for {target} already exists: #{issue['number']}")
            if "notified" not in names:
                notify_draft(gh, issue, meta, post_for_day(meta["day"]))
            return
        if meta["date"] < target and LABEL_APPROVED not in names and LABEL_PUBLISHED not in names:
            gh.comment(issue["number"], "⏰ Approve नहीं हुआ, इसलिए यह draft expire हो गया। अगला draft नए topic के साथ आएगा।")
            gh.add_labels(issue["number"], [LABEL_EXPIRED])
            gh.close(issue["number"], "not_planned")
            continue
        if LABEL_PUBLISHED not in names:
            open_drafts.append(issue)

    # Move to the next topic every day, whether or not the previous draft was
    # approved, so a fresh post arrives daily (posting is manual for now).
    last = None
    for issue in gh.issues("all", LABEL_DRAFT):
        try:
            meta, _ = parse_issue_body(issue["body"])
        except Exception:
            continue
        if meta.get("date", "") < target and (last is None or (meta["date"], meta.get("seq", 0)) > (last["date"], last.get("seq", 0))):
            last = meta
    seq = (last.get("seq", last["day"]) + 1) if last else 1
    day = (last["day"] % 30 + 1) if last else 1
    post = post_for_day(day)

    # render + commit image so Google can fetch it from a public URL
    rel = f"images/generated/{target}.jpg"
    render(day, ROOT / rel)
    git("config", "user.name", "gbp-scheduler-bot")
    git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    git("add", rel)
    if git("status", "--porcelain", rel):
        git("commit", "-m", f"Post image for {target} (day {day})")
        git("push")
    sha = git("rev-parse", "HEAD")
    image_url = f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{sha}/{rel}"

    y, m, d = (int(x) for x in target.split("-"))
    from datetime import date
    meta = {"date": target, "weekday": date(y, m, d).strftime("%A"), "day": day, "seq": seq,
            "image_url": image_url, "action": post["action"], "url": post["url"]}
    title = f"GBP post {target}: {post['topic']}"
    issue = gh.create_issue(title, build_issue_body(meta, post, image_url), [LABEL_DRAFT])
    print("Created", issue["html_url"])

    notify_draft(gh, issue, meta, post)

if __name__ == "__main__":
    main()
