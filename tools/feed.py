#!/usr/bin/env python3
"""Write feed.xml: an RSS feed of the pieces for sale, newest first.

The email service reads this feed once a day and mails subscribers the
pieces that are new since its last send. It holds both kinds of listings:
- data/listings.json (Facebook listings, built by tools/build.py); each one
  gets an "added" time the first time it is built
- the product database that shop-admin.html writes to (read over the web)

Sold pieces are left out. Run from the repo root:  python3 tools/feed.py
tools/build.py runs it too, and a GitHub Action runs it every morning so
pieces added in the database reach the feed without a rebuild.
"""
import datetime, html, json, os, re, sys, urllib.request
from email.utils import format_datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://seattlefurniturehub.com/"
BRAND = "Seattle Furniture Hub"
DB_URL = ("https://firestore.googleapis.com/v1/projects/givy-rewards-7e086/databases/(default)"
          "/documents/products?pageSize=300")
LISTINGS = os.path.join(ROOT, "data", "listings.json")
SOLD_DB = os.path.join(ROOT, "data", "sold-db.json")  # database pieces sold, marked on this site only
MAX_ITEMS = 50
e = html.escape


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_iso(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))


def money(v):
    try:
        n = float(re.sub(r"[^0-9.]", "", str(v)))
    except ValueError:
        return str(v)
    return f"${n:,.0f}" if n.is_integer() else f"${n:,.2f}"


def norm(u):
    return re.sub(r"/+$", "", re.sub(r"[?#].*$", "", u or ""))


def stamp_listings():
    """Give every listing in data/listings.json an "added" time once; returns the listings."""
    items = json.load(open(LISTINGS))
    missing = [p for p in items if not p.get("added")]
    if missing:
        t = now_iso()
        for p in missing:
            p["added"] = t
        with open(LISTINGS, "w") as f:
            json.dump(items, f, ensure_ascii=False, indent=1)
    return items


def static_entries(items):
    out = []
    for p in items:
        if p.get("sold"):
            continue
        slug = p.get("slug") or re.sub(r"[^a-z0-9]+", "-", p["name"].lower()).strip("-")[:70].strip("-") + "-seattle"
        out.append({"title": p["name"], "price": p["price"], "desc": p.get("desc", ""),
                    "image": SITE + p["photos"][0] if p.get("photos") else "",
                    "link": SITE + "item/" + slug + "/", "guid": "fb-" + p["id"],
                    "when": parse_iso(p["added"]), "url": p.get("url") or f"https://www.facebook.com/marketplace/item/{p['id']}/"})
    return out


def val(v):
    if "arrayValue" in v:
        return [val(x) for x in v["arrayValue"].get("values", [])]
    if "mapValue" in v:
        return {k: val(x) for k, x in v["mapValue"].get("fields", {}).items()}
    return next(iter(v.values()))


def db_entries(static_urls):
    docs = json.load(urllib.request.urlopen(DB_URL, timeout=30)).get("documents", [])
    sold_here = {x["id"] for x in json.load(open(SOLD_DB))} if os.path.exists(SOLD_DB) else set()
    out = []
    for d in docs:
        f = {k: val(v) for k, v in d.get("fields", {}).items()}
        if f.get("sold") in (True, "true") or not f.get("name") or d["name"].rsplit("/", 1)[-1] in sold_here:
            continue
        mp = (f.get("marketplaceUrl") or "").strip()
        if mp and norm(mp) in static_urls:
            continue  # same piece as a Facebook listing above
        try:
            when = datetime.datetime.fromtimestamp(int(f["createdAt"]) / 1000, datetime.timezone.utc)
        except (KeyError, ValueError, TypeError):
            when = parse_iso(d["createTime"])
        imgs = f.get("images") or []
        out.append({"title": f["name"], "price": f.get("price", ""), "desc": f.get("desc", ""),
                    "image": imgs[0] if imgs and str(imgs[0]).startswith("https://") else "",
                    "link": mp or SITE + "#shop", "guid": "db-" + d["name"].rsplit("/", 1)[-1], "when": when})
    return out


def item_xml(x):
    short = x["desc"].strip()
    short = short[:280].rsplit(" ", 1)[0] + "…" if len(short) > 300 else short
    body = (f'<p><a href="{e(x["link"])}"><img src="{e(x["image"])}" alt="{e(x["title"])}" width="560" style="max-width:100%;height:auto"></a></p>' if x["image"] else "")
    body += f"<p><strong>{e(money(x['price']))}</strong></p><p>{e(short)}</p>"
    media = (f'\n      <media:content url="{e(x["image"])}" medium="image" type="image/jpeg"/>'
             f'\n      <enclosure url="{e(x["image"])}" length="0" type="image/jpeg"/>' if x["image"] else "")
    return (f"    <item>\n      <title>{e(x['title'])} – {e(money(x['price']))}</title>\n"
            f"      <link>{e(x['link'])}</link>\n      <guid isPermaLink=\"false\">{e(x['guid'])}</guid>\n"
            f"      <pubDate>{format_datetime(x['when'])}</pubDate>\n"
            f"      <description><![CDATA[{body.replace(']]>', ']]&gt;')}]]></description>{media}\n    </item>")


def main():
    items = stamp_listings()
    entries = static_entries(items)
    static_urls = {norm(x["url"]) for x in entries} | {norm(p.get("url")) for p in items if p.get("url")}
    try:
        entries += db_entries(static_urls)
    except Exception as err:  # keep the last good feed rather than one missing the database pieces
        print(f"feed.xml not updated: could not read the product database ({err})", file=sys.stderr)
        return 1
    # newest first; pieces added at the same moment keep their order in listings.json
    entries = sorted(entries, key=lambda x: x["when"], reverse=True)[:MAX_ITEMS]
    newest = entries[0]["when"] if entries else datetime.datetime.now(datetime.timezone.utc)
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/">\n'
           "  <channel>\n"
           f"    <title>{BRAND} – new furniture</title>\n"
           f"    <link>{SITE}</link>\n"
           f'    <atom:link href="{SITE}feed.xml" rel="self" type="application/rss+xml"/>\n'
           "    <description>Vintage and like-new furniture for sale in Seattle, newest pieces first.</description>\n"
           "    <language>en-us</language>\n"
           f"    <lastBuildDate>{format_datetime(newest)}</lastBuildDate>\n"
           + "\n".join(item_xml(x) for x in entries) + "\n  </channel>\n</rss>\n")
    path = os.path.join(ROOT, "feed.xml")
    old = open(path).read() if os.path.exists(path) else ""
    if xml != old:
        open(path, "w").write(xml)
    print(f"feed.xml: {len(entries)} pieces, newest {newest.isoformat()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
