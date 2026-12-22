#!/usr/bin/env python3
"""Daily new-arrivals email through MailerLite (free plan, no RSS campaigns).

Run by the daily GitHub Action after tools/feed.py, with the MailerLite API key
in the MAILERLITE_API_KEY secret (never in the repo). Settings are in
data/mail-settings.json:
- "send": false -> only checks the key, the group and the sender, sends nothing
- "send": true  -> mails the group the pieces in feed.xml newer than "last_sent"
- "group": MailerLite group that the site's signup form adds people to (the
  account is shared with another site, so the group name must be this site's own)
- "from" / "from_name": a sender address verified in MailerLite
Writes data/mail-status.json (no subscriber data) so the result can be seen in the repo.
Flash sales are sent by hand from MailerLite to the same group.
"""
import datetime, html, json, os, sys, urllib.error, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://connect.mailerlite.com/api/"
SETTINGS = os.path.join(ROOT, "data", "mail-settings.json")
STATUS = os.path.join(ROOT, "data", "mail-status.json")
MAX_IN_EMAIL = 12
e = html.escape


def now():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)


def iso(d):
    return d.isoformat().replace("+00:00", "Z")


def api(method, path, key, body=None):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json",
                                          "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            return r.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as err:
        try:
            return err.code, json.loads(err.read() or b"{}")
        except ValueError:
            return err.code, {}


def feed_items():
    root = ET.parse(os.path.join(ROOT, "feed.xml")).getroot()
    ns = {"media": "http://search.yahoo.com/mrss/"}
    out = []
    for it in root.iter("item"):
        m = it.find("media:content", ns)
        out.append({"title": it.findtext("title", ""), "link": it.findtext("link", ""),
                    "when": parsedate_to_datetime(it.findtext("pubDate")),
                    "image": m.get("url") if m is not None else ""})
    return out


def email_html(items):
    cards = "".join(
        f'<tr><td style="padding:0 0 22px">'
        + (f'<a href="{e(x["link"])}"><img src="{e(x["image"])}" width="520" alt="{e(x["title"])}" '
           f'style="display:block;width:100%;max-width:520px;height:auto;border-radius:10px;border:0"></a>' if x["image"] else "")
        + f'<p style="margin:10px 0 0;font:600 17px Arial,sans-serif;color:#111">{e(x["title"])}</p>'
        f'<p style="margin:8px 0 0"><a href="{e(x["link"])}" style="font:700 14px Arial,sans-serif;color:#8B6914">See this piece</a></p>'
        f"</td></tr>" for x in items)
    return (f'<!DOCTYPE html><html><body style="margin:0;background:#f4f1ec">'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:24px 12px">'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#fff;border-radius:14px;padding:24px 20px">'
            f'<tr><td style="padding:0 0 18px;font:700 22px Georgia,serif;color:#111">New at Seattle Furniture Hub</td></tr>'
            f"{cards}"
            f'<tr><td style="padding:6px 0 0"><a href="https://seattlefurniturehub.com/#shop" '
            f'style="display:inline-block;background:#C5A267;color:#111;font:700 15px Arial,sans-serif;text-decoration:none;padding:11px 20px;border-radius:999px">See all furniture</a></td></tr>'
            f'<tr><td style="padding:22px 0 0;font:12px Arial,sans-serif;color:#777">You get this email because you subscribed to new arrivals and flash sales at seattlefurniturehub.com. '
            f'<a href="{{$unsubscribe}}" style="color:#777">Unsubscribe</a></td></tr>'
            f"</table></td></tr></table></body></html>")


def main():
    key = os.environ.get("MAILERLITE_API_KEY", "").strip()
    s = json.load(open(SETTINGS))
    status = {"checked": iso(now())}
    if not key:
        print("No MAILERLITE_API_KEY secret yet; nothing to do.")
        return 0
    code, groups = api("GET", "groups?limit=100", key)
    status["api_key_ok"] = code == 200
    group = next((g for g in groups.get("data", []) if g.get("name", "").strip().lower() == s["group"].strip().lower()), None) if code == 200 else None
    status["group_found"] = bool(group)
    status["sender_set"] = bool(s.get("from"))
    status["sending_on"] = bool(s.get("send"))
    if code != 200:
        status["error"] = f"MailerLite refused the API key (HTTP {code})"
    elif s.get("send") and group and s.get("from"):
        since = datetime.datetime.fromisoformat(s["last_sent"].replace("Z", "+00:00")) if s.get("last_sent") else now()
        new = [x for x in feed_items() if x["when"] > since]
        status["new_pieces"] = len(new)
        if new:
            first = new[0]["title"]
            subject = f"New at Seattle Furniture Hub: {first}" + (f" and {len(new) - 1} more" if len(new) > 1 else "")
            code, camp = api("POST", "campaigns", key, {
                "name": "New arrivals " + now().date().isoformat(), "type": "regular", "groups": [str(group["id"])],
                "emails": [{"subject": subject[:255], "from_name": s.get("from_name") or "Seattle Furniture Hub",
                            "from": s["from"], "content": email_html(new[:MAX_IN_EMAIL])}]})
            if code not in (200, 201):
                status["error"] = f"Could not create the campaign (HTTP {code}): {json.dumps(camp.get('errors') or camp.get('message'))[:400]}"
            else:
                cid = camp["data"]["id"]
                code, res = api("POST", f"campaigns/{cid}/schedule", key, {"delivery": "instant"})
                if code in (200, 201):
                    s["last_sent"] = iso(max(x["when"] for x in new))
                    status["sent"] = {"at": iso(now()), "pieces": len(new)}
                    with open(SETTINGS, "w") as f:
                        json.dump(s, f, indent=1)
                        f.write("\n")
                else:
                    status["error"] = f"Campaign made but not sent (HTTP {code}): {json.dumps(res.get('errors') or res.get('message'))[:400]}"
    try:
        prev = json.load(open(STATUS))
    except (OSError, ValueError):
        prev = {}
    if {k: v for k, v in prev.items() if k != "checked"} != {k: v for k, v in status.items() if k != "checked"}:
        with open(STATUS, "w") as f:  # only when something changed, so the repo doesn't get a commit every day
            json.dump(status, f, indent=1)
            f.write("\n")
    print(json.dumps(status))
    return 0


if __name__ == "__main__":
    sys.exit(main())
