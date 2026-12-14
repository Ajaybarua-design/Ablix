"""Handle approvals and publish approved drafts to Google Business Profile.

- On issue_comment: 'approve' / 'skip' / 'done' from the owner.
- On schedule (11:00 IST) or manual run: publish every approved draft that is due.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gbp  # noqa: E402
import notify  # noqa: E402
import telegram  # noqa: E402
from common import (APPROVE_WORDS, CONFIG, LABEL_APPROVED, LABEL_DRAFT, LABEL_FAILED, LABEL_PUBLISHED,  # noqa: E402
                    LABEL_REMINDED, LABEL_SKIPPED, SKIP_WORDS, GitHub, now_local, parse_issue_body, publish_time_reached)

DONE_WORDS = {"done", "posted", "manually posted"}


def labels_of(issue):
    return {l["name"] for l in issue["labels"]}


def is_approver(comment) -> bool:
    login = comment["user"]["login"]
    allowed = set(CONFIG.get("approver_logins") or []) | {os.environ.get("GITHUB_REPOSITORY_OWNER", "")}
    return login in allowed or comment.get("author_association") == "OWNER"


def first_word(text: str) -> str:
    line = next((l for l in text.strip().splitlines() if l.strip() and not l.startswith(">")), "")
    return line.strip().strip(".!").lower()


def publish(gh: GitHub, issue: dict):
    num = issue["number"]
    meta, caption = parse_issue_body(issue["body"])
    have = labels_of(issue)

    if not gbp.configured():
        gh.comment(num, "ℹ️ Google Business Profile API अभी setup नहीं है, इसलिए auto-post नहीं हुआ.\n\n"
                        "ऊपर वाली image download करके caption copy करें और GBP में manually post करें "
                        "(Bangalore और Raipur दोनों). फिर यहाँ `done` comment कर दें.")
        notify.send(f"GBP {meta['date']}: manual post करें",
                    f"API setup नहीं है. Caption और image यहाँ है: {issue['html_url']}")
        gh.add_labels(num, [LABEL_FAILED])
        return

    token = gbp.access_token()
    results, failed = [], False
    for loc in CONFIG["locations"]:
        tag = f"posted:{loc['name']}"
        if tag in have:
            results.append(f"- {loc['name']}: ✅ पहले ही post हो चुका")
            continue
        if not (loc.get("account_id") and loc.get("location_id")):
            results.append(f"- {loc['name']}: ❌ config.json में account_id/location_id नहीं है")
            failed = True
            continue
        try:
            res = gbp.create_post(token, loc["account_id"], loc["location_id"], caption,
                                  meta["image_url"], meta.get("action"), meta.get("url"),
                                  CONFIG.get("language_code", "en-IN"))
            gh.add_labels(num, [tag])
            link = res.get("searchUrl", "")
            results.append(f"- {loc['name']}: ✅ posted {link}")
        except Exception as e:  # keep going for other locations
            failed = True
            results.append(f"- {loc['name']}: ❌ `{str(e)[:400]}`")

    summary = "\n".join(results)
    if failed:
        gh.add_labels(num, [LABEL_FAILED])
        gh.comment(num, f"⚠️ कुछ post नहीं हुआ:\n{summary}\n\nठीक करने के बाद `retry` comment करें.")
        notify.send(f"GBP {meta['date']}: post FAILED", f"{summary}\n{issue['html_url']}")
    else:
        gh.remove_label(num, LABEL_FAILED)
        gh.add_labels(num, [LABEL_PUBLISHED])
        gh.comment(num, f"🎉 Published at {now_local():%d %b %Y %I:%M %p} IST\n{summary}")
        gh.close(num)
        notify.send(f"GBP {meta['date']}: posted ✅", summary)


def apply_action(gh: GitHub, issue: dict, word: str) -> str:
    """Apply approve/skip/done/retry to a draft issue. Returns a short status text."""
    num = issue["number"]
    meta, _ = parse_issue_body(issue["body"])
    if issue["state"] != "open":
        return f"ℹ️ {meta['date']} का draft पहले ही बंद हो चुका है."
    if word in APPROVE_WORDS or word == "retry":
        gh.add_labels(num, [LABEL_APPROVED])
        if publish_time_reached(meta["date"]):
            publish(gh, gh.issue(num))
            return f"✅ {meta['date']} approved (publish का result ऊपर है)."
        msg = f"✅ Approved. {meta['date']} को {CONFIG.get('publish_time')} IST पर post होगा."
        gh.comment(num, msg)
        return msg
    if word in SKIP_WORDS:
        gh.add_labels(num, [LABEL_SKIPPED])
        gh.comment(num, "⏭️ Skip कर दिया. यह topic अगले draft में फिर आएगा.")
        gh.close(num, "not_planned")
        return f"⏭️ {meta['date']} skip कर दिया. यह topic अगले draft में आएगा."
    if word in DONE_WORDS:
        gh.add_labels(num, [LABEL_PUBLISHED])
        gh.remove_label(num, LABEL_FAILED)
        gh.comment(num, "👍 Manually posted mark कर दिया.")
        gh.close(num)
        return f"👍 {meta['date']} manually posted mark कर दिया."
    return ""


def handle_comment(gh: GitHub, event: dict):
    issue, comment = event["issue"], event["comment"]
    if LABEL_DRAFT not in labels_of(issue) or issue["state"] != "open":
        return
    if comment["user"]["type"] == "Bot" or not is_approver(comment):
        print("Comment ignored (not from an approver)")
        return
    apply_action(gh, issue, first_word(comment["body"]))


def process_telegram(gh: GitHub):
    for action, num, cb_id in telegram.fetch_actions():
        word = action.strip(".! ").lower()
        if num is None:
            # typed reply: apply to the earliest pending draft
            pending = sorted((i for i in gh.issues("open", LABEL_DRAFT)
                              if LABEL_PUBLISHED not in labels_of(i)),
                             key=lambda i: parse_issue_body(i["body"])[0]["date"])
            if not pending:
                telegram.send_text("ℹ️ अभी कोई draft pending नहीं है.")
                continue
            issue = pending[0]
        else:
            try:
                issue = gh.issue(num)
            except RuntimeError:
                continue
        status = apply_action(gh, issue, word)
        if not status:
            status = "🤔 समझ नहीं आया. ✅ Approve / ⏭️ Skip button दबाएँ, या 'approve' / 'skip' लिखें."
        telegram.answer(cb_id, status)
        telegram.send_text(status)


def run_scheduled(gh: GitHub):
    process_telegram(gh)
    today = now_local().strftime("%Y-%m-%d")
    for issue in gh.issues("open", LABEL_DRAFT):
        have = labels_of(issue)
        meta, _ = parse_issue_body(issue["body"])
        if not publish_time_reached(meta["date"]) or LABEL_PUBLISHED in have:
            continue
        if LABEL_APPROVED in have:
            # failed ones are retried only on an explicit 'retry'
            if LABEL_FAILED not in have:
                publish(gh, issue)
        elif meta["date"] == today and LABEL_REMINDED not in have:
            gh.add_labels(issue["number"], [LABEL_REMINDED])
            notify.send(f"⏰ GBP {meta['date']}: approval pending",
                        "आज का post अभी approve नहीं हुआ. ऊपर वाले draft में ✅ Approve दबाते ही post हो जाएगा.")


def main():
    gh = GitHub()
    if os.environ.get("GITHUB_EVENT_NAME") == "issue_comment":
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
        handle_comment(gh, event)
    else:
        run_scheduled(gh)


if __name__ == "__main__":
    main()
