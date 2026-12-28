/* Seattle Furniture Hub: a tiny visit counter. No cookies and nothing about the visitor is sent:
 * only "one more view today", "one more visitor today", the kind of site a visit came from and which piece was opened.
 * Counts live at abacus.jasoncameron.dev (free, no account). The owner's own devices opt out from the stats page. */
(function () {
  var host = location.hostname.replace(/^www\./, "");
  if (host !== "seattlefurniturehub.com") return;
  try { if (localStorage.getItem("sfh-nocount") === "1") return; } catch (e) {}
  // search engines, link previews and automated browsers (including our own checks) are not visitors
  try { if (navigator.webdriver || /bot|crawl|spider|slurp|headless|lighthouse|preview|facebookexternalhit|facebookcatalog|embedly|quora link|pinterest|bingpreview/i.test(navigator.userAgent || "")) return; } catch (e) {}
  var API = "https://abacus.jasoncameron.dev/hit/seattlefurniturehub.com/";
  function day() { return new Date().toLocaleDateString("en-CA", { timeZone: "America/Los_Angeles" }); }   // YYYY-MM-DD, Seattle time
  function week(ds) { var d = new Date(ds + "T12:00:00Z"), k = (d.getUTCDay() + 6) % 7; d.setUTCDate(d.getUTCDate() - k + 3);
    var y = d.getUTCFullYear(), w = 1 + Math.round(((d - Date.UTC(y, 0, 4)) / 864e5 - 3 + ((new Date(Date.UTC(y, 0, 4)).getUTCDay() + 6) % 7)) / 7); return y + "-w" + (w < 10 ? "0" : "") + w; }
  function hit(key) { try { fetch(API + key, { mode: "cors", cache: "no-store", keepalive: true }).catch(function () {}); } catch (e) {} }
  var p = location.pathname.split("/").filter(Boolean);
  if (p[0] === "sklad") return;   // the stats page itself
  var d = day(), w = week(d);
  hit("v-" + d);
  try { if (localStorage.getItem("sfh-seen") !== d) { localStorage.setItem("sfh-seen", d); hit("u-" + d); } } catch (e) {}
  if (p[0] === "item" && /^[a-z0-9-]{1,80}$/.test(p[1] || "")) hit("i-" + w + "-" + p[1].replace(/-seattle$/, "").slice(0, 50));   // the counter takes names up to 64 letters
  // where the visit came from: once per visit (browser tab session), only the kind of site, never the full address
  function source() {
    var u = ""; try { u = (new URLSearchParams(location.search).get("utm_source") || "").toLowerCase(); } catch (e) {}
    var h = ""; try { h = document.referrer ? new URL(document.referrer).hostname.toLowerCase().replace(/^www\./, "") : ""; } catch (e) {}
    if (h === "seattlefurniturehub.com" || /\.github\.io$/.test(h)) return null;   // moving inside the site
    var t = u || h;
    if (!t) return "direct";
    var map = [["facebook", /facebook|^fb$|fb\.com|^fb\.me$/], ["instagram", /instagram/], ["google", /google\./], ["bing", /bing\.com|^bing$/],
      ["chatgpt", /chatgpt|openai/], ["perplexity", /perplexity/], ["claude", /claude\.ai|^claude$/], ["gemini", /gemini/], ["copilot", /copilot/],
      ["yahoo", /yahoo/], ["duckduckgo", /duckduckgo/], ["yandex", /yandex/], ["craigslist", /craigslist/], ["offerup", /offerup/], ["nextdoor", /nextdoor/],
      ["pinterest", /pinterest|pin\.it/], ["telegram", /telegram|^t\.me$/], ["whatsapp", /whatsapp/], ["x", /^t\.co$|twitter|^x\.com$|^x$/],
      ["reddit", /reddit/], ["youtube", /youtube|youtu\.be/], ["tiktok", /tiktok/], ["email", /mailerlite|mlsend|mail\.|^email$|newsletter/]];
    for (var i = 0; i < map.length; i++) if (map[i][1].test(t)) return map[i][0];
    return "other";
  }
  try { if (!sessionStorage.getItem("sfh-src")) { var s = source(); sessionStorage.setItem("sfh-src", "1"); if (s) hit("s-" + w + "-" + s); } } catch (e) {}
  // a tap on a "Grab on Facebook" button
  document.addEventListener("click", function (ev) {
    var a = ev.target && ev.target.closest ? ev.target.closest('a[href*="facebook.com"]') : null;
    if (a) hit("fb-" + w);
  }, true);
})();
