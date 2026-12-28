"""Make the website: python3 site/build.py  ->  site/public (upload that folder) and site/preview.html (one file)."""
import base64
import html
import json
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, OUT = os.path.join(HERE, "src"), os.path.join(HERE, "public")
sys.path.insert(0, SRC)
import pages  # noqa: E402

read = lambda p: open(p, encoding="utf-8").read()
shop = json.loads(read(os.path.join(HERE, "../arsis/shop.json")))
brand = read(os.path.join(HERE, "../arsis/brand.py"))
NAME = re.search(r'^NAME = "(.*)"', brand, re.M)[1]
VERSION = re.search(r'^VERSION = "(.*)"', brand, re.M)[1]
esc = html.escape
C = {"Intro": "170,114,255", "Groove": "16,177,150", "Break": "150,150,160", "Build": "224,100,27", "Drop": "230,40,40", "Outro": "70,100,235"}      # as in rekordbox.py
LOGO = ('<svg viewBox="0 0 34 16" aria-hidden="true"><g fill="currentColor" opacity=".38">' + "".join(
    f'<rect x="{x}" y="{y}" width="7" height="7" rx="1.5"/>' for x, y in
    [(0, 0), (9, 0), (18, 0), (0, 9), (9, 9), (18, 9), (27, 9)]) +
    '</g><rect x="27" y="0" width="7" height="7" rx="1.5" fill="#e62828"/></svg>')


def button(url, text, soon, main):
    c = "btn main" if main else "btn"
    return f'<a class="{c}" href="{esc(url)}">{text}</a>' if url else f'<span class="{c}" aria-disabled="true">{soon}</span>'


def songs():
    out = []
    for s in json.loads(read(os.path.join(SRC, "songs.json"))):
        first = next(i for i, x in enumerate(s["sections"]) if x["l"] == "Drop")
        bar = "".join(f'<i class="{"d" if i == first else ""}" style="flex:{x["b"]};--c:rgb({C[x["l"]]})"></i>'
                      for i, x in enumerate(s["sections"]))
        t = int(s["drop"])
        out.append(f'<div class="song"><div><h3>{esc(re.sub(" [(].*", "", s["title"]))}</h3><p>{esc(s["artist"])}</p></div><div class="bar" '
                   f'aria-hidden="true">{bar}</div><div class="four">{t // 60}:{t % 60:02d}<span>Pad 4</span></div></div>')
    return "".join(out)


# Before the app is out there is nothing to download: the site takes email addresses instead, and says what for.
GET = shop.get("gift_url", "")            # Gumroad, with the 100% off code in the link: gives each person a key of their own
early = not shop["download_url"] and not GET
WEB = 5                                      # songs a visitor can take into rekordbox from the page


def signup(place):
    return f"""<form class="join" data-gift="{GIFT or ""}" name="early" method="POST" data-netlify="true" netlify-honeypot="website">
<input type="hidden" name="form-name" value="early"><input type="hidden" name="place" value="{place}">
<p hidden><label>Leave this empty <input name="website" tabindex="-1" autocomplete="off"></label></p>
<div class="two"><label>Your email<input type="email" name="email" required autocomplete="email" placeholder="you@example.com"></label>
<label>You DJ with<select name="setup" required><option value="" selected disabled>Choose one</option><option>rekordbox on a Mac</option><option>rekordbox on Windows</option><option>Serato</option><option>djay or Traktor</option><option>Something else</option></select></label></div>
<button class="btn main">{"Get my free copy" if GIFT else "Email me"}</button>
<p role="status"></p></form>"""


GIFT = shop.get("first_free", 0) if early or GET else 0          # copies given away: a real offer, so the page is not a waiting list
mail = shop["support_email"]
contact = f'Write to <a href="mailto:{esc(mail)}">{esc(mail)}</a>.' if mail else "The address for help will be here when the app is out."
V = dict(name=NAME, price=shop["price"], free=shop["free_songs"], macs=shop["macs"], major=VERSION.split(".")[0],
         seller=esc(shop["seller"] or f"the maker of {NAME}"), contact=contact, date=time.strftime("%-d %B %Y"), songs=songs(),
         web=WEB, second=button("#price", "Get the Mac app" if GIFT else f"Mac app, {shop['price']}", "", False) if early or GET else button(shop["download_url"], "Download for Mac", "", False),
         note="It runs in your browser and nothing is uploaded.",
         soon="<p>You get it from Gumroad, together with a key of your own. It costs nothing.</p>" if GET else "<p>Leave your email and I’ll send you the app.</p>" if GIFT else '<p>It’s not on sale yet. I’ll email you once when it is.</p>' if early else "",
         offer=f"Free for the first {GIFT} DJs" if GIFT else shop["price"], then=f"After that it’s {shop['price']}, once. " if GIFT else "One payment. ",
         more=f"The first {GIFT} copies are free." if GIFT else f"It’s {shop['price']}, once.",
         download="" if early or GET else button(shop["download_url"], "Download for Mac", "", True),
         list_note=("<p>If you ask for a free copy, we keep your email address, what you DJ with and where on the page you asked. Netlify, which hosts this site, stores it for us. We use it to send you the app and to ask what you think of it, and for nothing else. Write to us and we delete it.</p>" if GIFT else "<p>If you ask to hear when the app is out, we keep your email address, what you DJ with and where on the page you asked. Netlify, which hosts this site, stores it for us. We use it to send you one email when the app is ready and to count how many people want it, then we delete it. Write to us and we delete it sooner.</p>") if early else "",
         buy_main=button(GET, "Get my free copy", "", True) if GET else signup("price") if early else button(shop["buy_url"], "Buy a licence", "Opening soon", True))


def nav(home):
    r = "" if home else "index.html"
    return (f'<nav aria-label="Main"><a class="brand" href="index.html">{LOGO}{NAME}</a><a class="x" href="{r}#how">How it works</a>'
            f'<a href="{r}#price">Price</a><a href="help.html">Help</a></nav>')


def page(title, desc, body, script="", home=False):
    site = shop["site"].rstrip("/")
    og = f'<meta property="og:image" content="{site}/og.png"><meta property="og:url" content="{site}/">' if site else ""
    foot = ('<footer><div class="in"><nav aria-label="More"><a href="help.html">Help</a><a href="terms.html">Terms and refunds</a>'
            f'<a href="privacy.html">Privacy</a></nav><p>{NAME} {VERSION}. An independent app, not connected with AlphaTheta or rekordbox.</p></div></footer>')
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}"><meta name="theme-color" content="#050505">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:type" content="website">{og}<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="icon.png"><link rel="stylesheet" href="style.css"></head><body>
{body}
{foot}{script}</body></html>
"""


def fill(s, **kw):
    for k, v in {**V, **kw}.items():
        s = s.replace("{" + k + "}", str(v))
    assert not re.search(r"\{[a-z_]+\}", s), re.search(r"\{[a-z_]+\}", s)[0]
    return s


count = '<form name="count" data-netlify="true" hidden><input name="what"></form>'
js = (read(os.path.join(HERE, "../arsis/vinyl.js")) + read(os.path.join(SRC, "demo.js")) + read(os.path.join(SRC, "try.js")).replace("__FREE__", str(WEB)).replace("__NAME__", NAME)).replace("__DEMO__", read(os.path.join(SRC, "demo.json")).strip())
DESC = f"{NAME} finds the intro, builds and drops in your tracks and sets the same rekordbox hot cues on every one. Try it in your browser, free."
P = {"index.html": page(f"{NAME}: hot cues for your whole rekordbox library", DESC, fill(pages.HOME, nav=nav(True)) + count, "<script>" + js.replace("__AUDIO__", "demo.mp3") + "</script>", True)}
for f, t, b in (("help.html", "Help", pages.HELP), ("terms.html", "Terms and refunds", pages.TERMS), ("privacy.html", "Privacy", pages.PRIVACY)):
    P[f] = page(f"{t}, {NAME}", DESC, f'<div class="in">{nav(False)}</div>' + fill(b))
os.makedirs(OUT, exist_ok=True)
for f, h in P.items():
    open(os.path.join(OUT, f), "w", encoding="utf-8").write(h)
for f in ("style.css", "font.woff2", "demo.mp3", "app.webp", "icon.png", "og.png", "bands.bin", "record.webp", "engine.js"):
    if os.path.exists(os.path.join(SRC, f)):
        shutil.copyfile(os.path.join(SRC, f), os.path.join(OUT, f))
# the app's own engine, for the worker (engine.js)
APP, ENG = os.path.join(HERE, "../arsis"), os.path.join(HERE, "engine")
eng = {f"arsis/{f}.py": read(os.path.join(APP, f + ".py")) for f in ("__init__", "brand", "gridfix", "analysis", "mixbars", "edm", "presets", "pipeline", "safety", "rekordbox", "key")}
eng.update({f: read(os.path.join(ENG, f)) for f in ("web.py", "librosa.py", "scipy/__init__.py", "scipy/ndimage.py", "scipy/signal.py")})
json.dump(eng, open(os.path.join(OUT, "engine.json"), "w", encoding="utf-8"))
json.dump({"version": VERSION, "url": shop["download_url"]}, open(os.path.join(OUT, "version.json"), "w"))
# everything in one file, to look at without a server
b64 = lambda f: base64.b64encode(open(os.path.join(SRC, f), "rb").read()).decode()
one = P["index.html"].replace('<link rel="stylesheet" href="style.css">', "<style>" + read(os.path.join(SRC, "style.css")).replace("url(font.woff2)", f"url(data:font/woff2;base64,{b64('font.woff2')})") + "</style>")
for f, m in (("app.webp", "image/webp"), ("demo.mp3", "audio/mpeg"), ("icon.png", "image/png")):
    one = one.replace(f'"{f}"', f'"data:{m};base64,{b64(f)}"').replace(f"'{f}'", f"'data:{m};base64,{b64(f)}'")
open(os.path.join(HERE, "preview.html"), "w", encoding="utf-8").write(one)
if mail.endswith(".example"):
    print("PLACEHOLDER: the contact address is made up. Put the real one in arsis/shop.json before this goes online.")
empty = [k for k in ("site", "buy_url", "download_url", "support_email", "seller") if not shop[k]]
print("website made:", ", ".join(P), "| still empty in shop.json:", ", ".join(empty) or "nothing")
