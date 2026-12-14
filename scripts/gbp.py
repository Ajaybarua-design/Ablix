"""Google Business Profile API helpers.

Needs env: GBP_CLIENT_ID, GBP_CLIENT_SECRET, GBP_REFRESH_TOKEN
Run directly to list your accounts and location IDs:
    python scripts/gbp.py
"""
import os

import requests

TOKEN_URL = "https://oauth2.googleapis.com/token"
ACCOUNTS_URL = "https://mybusinessaccountmanagement.googleapis.com/v1/accounts"
LOCATIONS_URL = "https://mybusinessbusinessinformation.googleapis.com/v1/{account}/locations"
POSTS_URL = "https://mybusiness.googleapis.com/v4/accounts/{acc}/locations/{loc}/localPosts"


def configured() -> bool:
    return all(os.environ.get(k) for k in ("GBP_CLIENT_ID", "GBP_CLIENT_SECRET", "GBP_REFRESH_TOKEN"))


def access_token() -> str:
    r = requests.post(TOKEN_URL, data={
        "client_id": os.environ["GBP_CLIENT_ID"],
        "client_secret": os.environ["GBP_CLIENT_SECRET"],
        "refresh_token": os.environ["GBP_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    }, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


def create_post(token, account_id, location_id, summary, image_url, action, url, language="en-IN"):
    body = {
        "languageCode": language,
        "summary": summary[:1500],
        "topicType": "STANDARD",
        "media": [{"mediaFormat": "PHOTO", "sourceUrl": image_url}],
    }
    if action:
        body["callToAction"] = {"actionType": action}
        if action != "CALL":
            body["callToAction"]["url"] = url
    r = requests.post(POSTS_URL.format(acc=account_id, loc=location_id), json=body,
                      headers={"Authorization": f"Bearer {token}"}, timeout=60)
    if r.status_code >= 400:
        raise RuntimeError(f"{r.status_code}: {r.text[:800]}")
    return r.json()


def list_locations():
    tok = access_token()
    h = {"Authorization": f"Bearer {tok}"}
    accounts = requests.get(ACCOUNTS_URL, headers=h, timeout=30).json().get("accounts", [])
    for a in accounts:
        acc_id = a["name"].split("/")[1]
        print(f"\nAccount: {a.get('accountName')}  account_id={acc_id}")
        r = requests.get(LOCATIONS_URL.format(account=a["name"]), headers=h, timeout=30,
                         params={"readMask": "name,title,storefrontAddress", "pageSize": 100})
        for loc in r.json().get("locations", []):
            addr = loc.get("storefrontAddress", {})
            print(f"  {loc.get('title')} | {addr.get('locality', '')}  location_id={loc['name'].split('/')[1]}")


if __name__ == "__main__":
    list_locations()
