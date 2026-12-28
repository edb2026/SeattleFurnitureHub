#!/usr/bin/env python3
"""Build Seattle Furniture Hub listing pages from data/listings.json.

To mark a piece sold: set "sold": true on it in data/listings.json and rebuild.
Sold pieces stay on the site with a Sold badge; never add listings that were
already sold on Facebook.

Run from the repo root:  python3 tools/build.py
- writes item/<slug>/index.html (one SEO page per listing)
- puts static, crawlable product cards + JSON into index.html
- rewrites sitemap.xml (pages + images)
- rewrites robots.txt (open to all search engines and AI search bots; the hidden stats page stays out)
- rewrites llms.txt (a plain summary of the store and the pieces for sale, for AI answer engines)
- sets the home page's share picture (og:image) to the first piece for sale
- rewrites feed.xml, the new-arrivals feed for the email service (tools/feed.py)
"""
import html, json, os, re, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://seattlefurniturehub.com/"
BRAND = "Seattle Furniture Hub"
TODAY = datetime.date.today().isoformat()
COND = {
    "new": ("New", "https://schema.org/NewCondition"),
    "like new": ("Used – like new", "https://schema.org/UsedCondition"),
    "good": ("Used – good", "https://schema.org/UsedCondition"),
    "fair": ("Used – fair", "https://schema.org/UsedCondition"),
}
CAT_LABEL = {"beds": "Bedroom", "dining": "Dining", "seating": "Sofas & seating", "rugs": "Rugs",
             "storage": "Storage & cabinets", "decor": "Decor", "office": "Home office",
             "tables": "Tables", "outdoor": "Outdoor", "furniture": "Furniture", "lighting": "Lighting"}
e = html.escape

def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:70].strip("-")

def money(v):
    return f"${v:,.0f}" if float(v).is_integer() else f"${v:,.2f}"

def cond(p):
    return COND.get((p.get("condition") or "").lower(), (p.get("condition") or "Used", "https://schema.org/UsedCondition"))

def price_num(p):
    """Price as a number for sorting; text like "$1,200" works, missing or bad prices give -1."""
    try:
        return float(re.sub(r"[^0-9.]", "", str(p.get("price", ""))) or -1)
    except ValueError:
        return -1

def by_price(items):
    """Most expensive first, cheapest last; sold pieces after available ones."""
    return sorted(items, key=lambda p: (bool(p.get("sold")), -price_num(p)))

def load():
    items = json.load(open(os.path.join(ROOT, "data", "listings.json")))
    for p in items:
        p.setdefault("slug", slugify(p["name"]) + "-seattle")
        if not p.get("url"):
            p["url"] = f"https://www.facebook.com/marketplace/item/{p['id']}/"
    return items

def product_ld(p, page_url, img_base):
    cl, cu = cond(p)
    d = {"@context": "https://schema.org", "@type": "Product", "name": p["name"],
         "description": p["desc"], "sku": "FB-" + p["id"], "category": p.get("kind") or CAT_LABEL.get(p.get("category"), "Furniture"),
         "image": [img_base + ph for ph in p["photos"]], "url": page_url,
         "offers": {"@type": "Offer", "priceCurrency": "USD", "price": str(p["price"]),
                    "availability": "https://schema.org/SoldOut" if p.get("sold") else "https://schema.org/InStock", "itemCondition": cu, "url": page_url,
                    "areaServed": {"@type": "City", "name": "Seattle"},
                    "seller": {"@type": "Organization", "@id": SITE + "#store", "name": BRAND}}}
    if p.get("brand"):
        d["brand"] = {"@type": "Brand", "name": p["brand"]}
    return d

ITEM_CSS = """:root{--bg:#0E0E0E;--panel:#171717;--line:#2A2A2A;--text:#EDEDED;--muted:#A6A6A6;--gold:#C5A267}
*{margin:0;padding:0;box-sizing:border-box}body{background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;line-height:1.55}
a{color:var(--gold)}img{max-width:100%;display:block}.wrap{max-width:1100px;margin:0 auto;padding:0 16px}
header{border-bottom:1px solid var(--line);background:#0E0E0E}header .wrap{display:flex;align-items:center;justify-content:space-between;height:58px}
.logo{font-family:Georgia,serif;font-weight:700;font-size:20px;color:#fff;text-decoration:none}.logo span{color:var(--gold)}
.crumbs{font-size:13px;color:var(--muted);margin:16px 0}.crumbs a{color:var(--muted)}
.item{display:grid;gap:24px;padding-bottom:40px}@media(min-width:860px){.item{grid-template-columns:1.2fr 1fr}}
.gal{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;gap:8px;border-radius:14px}.gal img{flex:0 0 100%;scroll-snap-align:start;border-radius:14px;object-fit:contain;max-height:640px;background:#1a1a1a}
h1{font-family:Georgia,serif;font-size:clamp(26px,4vw,38px);color:#fff;line-height:1.15;margin-bottom:10px}
.price{color:var(--gold);font-size:30px;font-weight:700}.was{color:var(--muted);text-decoration:line-through;font-size:18px;margin-left:8px}
.meta{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}.meta span{background:var(--panel);border:1px solid var(--line);border-radius:99px;padding:4px 12px;font-size:13px}
.desc{color:var(--text);margin:14px 0;white-space:pre-line}
.fb{display:block;text-align:center;background:linear-gradient(135deg,#1877F2,#0d47a1);color:#fff;font-weight:700;text-decoration:none;border-radius:99px;padding:14px;margin:18px 0;box-shadow:0 4px 12px rgba(24,119,242,.35)}
.fb.sold{background:#3a3a3a;box-shadow:none;color:#ccc}
.note{color:var(--muted);font-size:14px}.more{padding:30px 0;border-top:1px solid var(--line)}.more h2{font-family:Georgia,serif;color:#fff;margin-bottom:12px;font-size:22px}
.mini{display:grid;grid-template-columns:repeat(2,1fr);gap:10px}@media(min-width:760px){.mini{grid-template-columns:repeat(4,1fr)}}
.mini a{background:var(--panel);border:1px solid var(--line);border-radius:12px;overflow:hidden;text-decoration:none;color:#fff;font-size:14px}.mini img{aspect-ratio:1/1;object-fit:cover;width:100%}.mini div{padding:8px 10px}.mini b{color:var(--gold)}
footer{border-top:1px solid var(--line);padding:24px 0 36px;color:var(--muted);font-size:14px}"""

def item_page(p, items):
    page_url = SITE + "item/" + p["slug"] + "/"
    cl, _ = cond(p)
    cat = p.get("kind") or CAT_LABEL.get(p.get("category"), "Furniture")
    title = f"{p['name']} – {money(p['price'])} | Used Furniture Seattle | {BRAND}"
    meta = f"{p['name']} for sale in Seattle, WA. {cl}, {money(p['price'])}. " + p["desc"]
    meta = meta[:155].rsplit(" ", 1)[0] + "…" if len(meta) > 158 else meta
    alt = f"{p['name']} for sale in Seattle, WA"
    imgs = "".join(f'<img src="../../{e(ph)}" alt="{e(alt)}{"" if i == 0 else " – photo " + str(i + 1)}"'
                   f' width="1000" {"fetchpriority=\"high\"" if i == 0 else "loading=\"lazy\""}>' for i, ph in enumerate(p["photos"]))
    others = [o for o in items if o["id"] != p["id"]]
    others.sort(key=lambda o: (o.get("category") != p.get("category")))
    mini = "".join(f'<a href="../{e(o["slug"])}/"><img src="../../{e(o["photos"][0])}" alt="{e(o["name"])} for sale in Seattle" loading="lazy">'
                   f'<div>{e(o["name"])}<br><b>{money(o["price"])}</b></div></a>' for o in others[:8])
    crumbs_ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": BRAND, "item": SITE},
        {"@type": "ListItem", "position": 2, "name": p["name"], "item": page_url}]}
    was = f'<span class="was">{money(p["was"])}</span>' if p.get("was") else ""
    dims = f"<span>{e(p['dims'])}</span>" if p.get("dims") else ""
    return f"""<!DOCTYPE html>
<html lang="en-US">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{e(title)}</title>
<meta name="description" content="{e(meta)}">
<meta name="robots" content="index, follow, max-image-preview:large">
<link rel="canonical" href="{page_url}">
<meta name="geo.region" content="US-WA"><meta name="geo.placename" content="Seattle">
<meta property="og:type" content="product">
<meta property="og:site_name" content="{BRAND}">
<meta property="og:title" content="{e(p['name'])} – {money(p['price'])}">
<meta property="og:description" content="{e(meta)}">
<meta property="og:url" content="{page_url}">
<meta property="og:image" content="{SITE}{e(p['photos'][0])}">
<meta property="product:price:amount" content="{p['price']}"><meta property="product:price:currency" content="USD">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Crect width='100' height='100' rx='20' fill='%230E0E0E'/%3E%3Ctext x='50' y='66' font-size='46' text-anchor='middle' fill='%23C5A267' font-family='Georgia,serif' font-weight='700'%3ESF%3C/text%3E%3C/svg%3E">
<script type="application/ld+json">{json.dumps(product_ld(p, page_url, SITE), ensure_ascii=False)}</script>
<script type="application/ld+json">{json.dumps(crumbs_ld, ensure_ascii=False)}</script>
<style>{ITEM_CSS}</style>
</head>
<body>
<header><div class="wrap"><a class="logo" href="../../">Seattle Furniture <span>Hub</span></a><a href="../../#shop">All furniture</a></div></header>
<main class="wrap">
  <nav class="crumbs" aria-label="Breadcrumb"><a href="../../">Home</a> › <a href="../../#shop">{e(cat)}</a> › {e(p['name'])}</nav>
  <article class="item">
    <div class="gal" aria-label="Photos">{imgs}</div>
    <div>
      <h1>{e(p['name'])}</h1>
      <div><span class="price">{money(p['price'])}</span>{was}</div>
      <div class="meta"><span>{e(cl)}</span><span>{e(cat)}</span>{dims}<span>Seattle, WA</span></div>
      <p class="desc">{e(p['desc'])}</p>
      {('<p class="fb sold">🏷️ Sold</p><p class="note">This piece has been sold. <a href="../../#shop">See what is available now</a>.</p>' if p.get("sold") else '<a class="fb" href="' + e(p['url']) + '" target="_blank" rel="noopener">🛒 Grab on Facebook</a>')}
      <p class="note"{' hidden' if p.get("sold") else ''}>Opens this listing on Facebook Marketplace, where you can see our seller rating, ask questions and arrange pickup in Lynnwood, WA or delivery across the Seattle area.</p>
    </div>
  </article>
  <section class="more"><h2>More furniture for sale in Seattle</h2><div class="mini">{mini}</div></section>
</main>
<footer><div class="wrap">{BRAND} · Vintage &amp; like-new furniture · Seattle, Bellevue, Kirkland, Redmond &amp; the Puget Sound area</div></footer>
<script src="/count.js?v=2" defer></script>
</body>
</html>
"""

def card(p):
    cl, _ = cond(p)
    alt = e(p["name"]) + " – used furniture for sale in Seattle"
    badge = '<span class="badge">Sold</span>' if p.get("sold") else ""
    btn = ('<button class="fb" type="button" disabled>🏷️ Sold</button>' if p.get("sold")
           else f'<a class="fb" href="{e(p["url"])}" target="_blank" rel="noopener">🛒 Grab on Facebook</a>')
    return (f'<article class="card"><div class="ph"><img src="{e(p["photos"][0])}" alt="{alt}" loading="lazy">{badge}</div>'
            f'<div class="body"><h3><a href="item/{e(p["slug"])}/">{e(p["name"])}</a></h3><p class="desc">{e(cl)}. {e(p["desc"])}</p>'
            f'<div class="row"><span class="price">{money(p["price"])}</span></div>'
            f'{btn}</div></article>')

ROBOTS = """# Seattle Furniture Hub: open to search engines and AI search assistants (not Yandex).
User-agent: *
Allow: /
Disallow: /sklad/

User-agent: Googlebot
Allow: /
Disallow: /sklad/

User-agent: Bingbot
Allow: /
Disallow: /sklad/

User-agent: OAI-SearchBot
Allow: /
Disallow: /sklad/

User-agent: ChatGPT-User
Allow: /
Disallow: /sklad/

User-agent: GPTBot
Allow: /
Disallow: /sklad/

User-agent: PerplexityBot
Allow: /
Disallow: /sklad/

User-agent: Perplexity-User
Allow: /
Disallow: /sklad/

User-agent: ClaudeBot
Allow: /
Disallow: /sklad/

User-agent: Claude-SearchBot
Allow: /
Disallow: /sklad/

User-agent: Claude-User
Allow: /
Disallow: /sklad/

User-agent: Google-Extended
Allow: /
Disallow: /sklad/

User-agent: Applebot
Allow: /
Disallow: /sklad/

# Yandex is not wanted: all Yandex robots are kept out of the whole site.
User-agent: Yandex
Disallow: /

User-agent: YandexBot
Disallow: /

User-agent: DuckDuckBot
Allow: /
Disallow: /sklad/

Sitemap: https://seattlefurniturehub.com/sitemap.xml
"""

def write_llms(items):
    """llms.txt: what the store is and what is for sale right now, in plain text with links."""
    avail = [p for p in items if not p.get("sold")]
    by_cat = {}
    for p in avail:
        by_cat.setdefault(CAT_LABEL.get(p.get("category", "furniture"), "Furniture"), []).append(p)
    out = [f"# {BRAND}", "",
           "> Curated vintage and like-new furniture sold locally in the Seattle area. Pickup in Lynnwood, WA; "
           "delivery across the Seattle area (free if close, extra charge if far). Every piece links to its "
           "Facebook Marketplace listing, where buyers message the seller and arrange pickup or delivery. "
           "Seller rating 4.9 out of 5 on Facebook Marketplace, more than 1,000 pieces sold.", "",
           "## Store", f"- [All furniture for sale]({SITE}): dining sets, beds, chairs, rugs, cabinets and decor, most expensive first",
           f"- Areas served: Seattle, Bellevue, Kirkland, Redmond, Shoreline, Lynnwood, Bothell, Renton, Burien, Issaquah, Everett, Tacoma", ""]
    for cat in sorted(by_cat):
        out.append(f"## {cat}")
        for p in by_cat[cat]:
            was = f", was {money(p['was'])}" if p.get("was") and price_num({"price": p["was"]}) > price_num(p) else ""
            out.append(f"- [{p['name']}]({SITE}item/{p['slug']}/): {money(p['price'])}{was}, {cond(p)[0].lower()}")
        out.append("")
    out.append(f"Prices in US dollars. Updated {TODAY}.")
    open(os.path.join(ROOT, "llms.txt"), "w").write("\n".join(out) + "\n")

def main():
    items = by_price(load())
    for p in items:
        d = os.path.join(ROOT, "item", p["slug"]); os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "index.html"), "w").write(item_page(p, items))
    # static cards + data in index.html
    ip = os.path.join(ROOT, "index.html"); h = open(ip).read()
    js = [{"id": "fb-" + p["id"], "name": p["name"], "price": p["price"], "category": p.get("category", "furniture"),
           "desc": cond(p)[0] + ". " + p["desc"], "images": p["photos"], "marketplaceUrl": p["url"],
           "page": "item/" + p["slug"] + "/", "brand": p.get("brand", ""), "sold": bool(p.get("sold"))} for p in items]
    items_sorted = items  # already sorted by price, most expensive first
    block = ("<!-- LISTINGS:START (generated by tools/build.py) -->\n"
             + "\n".join(card(p) for p in items_sorted)
             + "\n<script id=\"static-listings\" type=\"application/json\">"
             + json.dumps(js, ensure_ascii=False).replace("</", "<\\/") + "</script>\n<!-- LISTINGS:END -->")
    h, n = re.subn(r"<!-- LISTINGS:START.*?<!-- LISTINGS:END -->", lambda m: block, h, flags=re.S)
    assert n == 1, "LISTINGS markers missing in index.html"
    open(ip, "w").write(h)
    # sitemap with images
    urls = [f'  <url><loc>{SITE}</loc><lastmod>{TODAY}</lastmod><changefreq>daily</changefreq><priority>1.0</priority>'
            + "".join(f"<image:image><image:loc>{SITE}{e(p['photos'][0])}</image:loc></image:image>" for p in items) + "</url>"]
    for p in items:
        urls.append(f'  <url><loc>{SITE}item/{p["slug"]}/</loc><lastmod>{TODAY}</lastmod><changefreq>weekly</changefreq><priority>0.8</priority>'
                    + "".join(f"<image:image><image:loc>{SITE}{e(ph)}</image:loc></image:image>" for ph in p["photos"]) + "</url>")
    open(os.path.join(ROOT, "sitemap.xml"), "w").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n' + "\n".join(urls) + "\n</urlset>\n")
    open(os.path.join(ROOT, "robots.txt"), "w").write(ROBOTS)
    write_llms(items)
    # home page share picture: the first piece for sale
    first = next((p for p in items if not p.get("sold")), None)
    if first:
        h = open(ip).read()
        tag = f'<meta property="og:image" content="{SITE}{e(first["photos"][0])}">'
        h, n = re.subn(r'<meta property="og:image" content="[^"]*">', lambda m: tag, h, count=1)
        if not n:
            h = h.replace('<meta name="twitter:card"', tag + '\n<meta name="twitter:card"', 1)
        open(ip, "w").write(h)
    print(f"built {len(items)} listings")
    # RSS feed for the new-arrivals email (also stamps new listings with an "added" time)
    import feed
    feed.main()

if __name__ == "__main__":
    main()
