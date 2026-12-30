"""Make the website: python3 site/build.py  ->  site/public (upload that folder)."""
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


DEMOS = json.loads(read(os.path.join(SRC, "demo.json")))      # made by site/songs/pack.py


WEB = 5                                      # songs a visitor can take into rekordbox from the page
if shop["buy_url"]:                          # Gumroad takes the payment, then hands over the download and the key
    BUY = f'<a class="btn main" id="buy" href="{esc(shop["buy_url"])}" target="_blank" rel="noopener">Buy {NAME}</a>'
else:
    BUY = f'<button class="btn main" id="buy">Buy {NAME}</button>'
BUY += "<p>You pick with or without Learn, and pay on Gumroad. Right after that you get the download and your licence key, on the page and by email.</p><p role=\"status\" id=\"bought\"></p>"
mail = shop["support_email"]
contact = f'Write to <a href="mailto:{esc(mail)}">{esc(mail)}</a>.' if mail else "The address for help will be here when the app is out."
V = dict(name=NAME, price=shop["price"], price_learn=shop["price_learn"], free=shop["free_songs"], macs=shop["macs"], major=VERSION.split(".")[0],
         seller=esc(shop["seller"] or f"the maker of {NAME}"), contact=contact, date=time.strftime("%-d %B %Y"), first=esc(DEMOS[0]["name"]),
         pick="".join(f'<button data-s="{i}" aria-pressed="{"true" if not i else "false"}">{esc(d["name"])}</button>' for i, d in enumerate(DEMOS)),
         web=WEB, second=f'<a class="btn" href="#price">Buy the app, from {shop["price"]}</a>',
         buy=BUY)


def nav(home):
    r = "" if home else "index.html"
    return (f'<nav aria-label="Main"><a class="brand" href="index.html">{LOGO}{NAME}</a><a class="x" href="{r}#how">How it works</a>'
            f'<a href="{r}#price">Price</a><a href="help.html">Help</a></nav>')


def page(title, desc, body, script="", home=False):
    site = shop["site"].rstrip("/")
    og = f'<meta property="og:image" content="{site}/og.png"><meta property="og:url" content="{site}/">' if site else ""
    foot = ('<footer><div class="in"><nav aria-label="More"><a href="help.html">Help</a><a href="terms.html">Terms and refunds</a>'
            f'<a href="privacy.html">Privacy</a></nav><p>{NAME} {VERSION}. An independent app, not connected with AlphaTheta, rekordbox or Serato.</p></div></footer>')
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
js = (read(os.path.join(HERE, "../arsis/vinyl.js")) + read(os.path.join(SRC, "demo.js")).replace("__MAIL__", shop["support_email"]) + read(os.path.join(SRC, "reel.js")) + read(os.path.join(SRC, "try.js")).replace("__FREE__", str(WEB)).replace("__NAME__", NAME)).replace("__DEMO__", read(os.path.join(SRC, "demo.json")).strip())
DESC = f"{NAME} finds the intro, builds and drops in your tracks and sets the same hot cues on every one, in rekordbox and Serato. Then learn to DJ on your own songs. Try it in your browser, free."
P = {"index.html": page(f"{NAME}: learn to DJ on your own songs, with your hot cues set for you", DESC, fill(pages.HOME, nav=nav(True)) + count, "<script>" + js + "</script>", True)}
for f, t, b in (("help.html", "Help", pages.HELP), ("terms.html", "Terms and refunds", pages.TERMS), ("privacy.html", "Privacy", pages.PRIVACY)):
    P[f] = page(f"{t}, {NAME}", DESC, f'<div class="in">{nav(False)}</div>' + fill(b))
os.makedirs(OUT, exist_ok=True)
for f, h in P.items():
    open(os.path.join(OUT, f), "w", encoding="utf-8").write(h)
for f in ("style.css", "font.woff2", *(v + x for v in ("pads", "learn", "set", "gear") for x in (".mp4", ".webp")), "icon.png", "og.png", "record.webp", "record-tall.webp", "engine.js", *(d["file"] + x for d in DEMOS for x in (".mp3", ".bin"))):
    if os.path.exists(os.path.join(SRC, f)):
        shutil.copyfile(os.path.join(SRC, f), os.path.join(OUT, f))
# the app's own engine, for the worker (engine.js)
APP, ENG = os.path.join(HERE, "../arsis"), os.path.join(HERE, "engine")
eng = {f"arsis/{f}.py": read(os.path.join(APP, f + ".py")) for f in ("__init__", "brand", "gridfix", "analysis", "mixbars", "edm", "presets", "pipeline", "safety", "rekordbox", "key")}
eng.update({f: read(os.path.join(ENG, f)) for f in ("web.py", "librosa.py", "scipy/__init__.py", "scipy/ndimage.py", "scipy/signal.py")})
json.dump(eng, open(os.path.join(OUT, "engine.json"), "w", encoding="utf-8"))
# the newest version people can really get: the app tells its users about it
json.dump({"version": shop["released"], "url": shop["download_url"], "buy": shop["buy_url"], "product": shop["gumroad_product_id"]}, open(os.path.join(OUT, "version.json"), "w"))
if mail.endswith(".example"):
    print("PLACEHOLDER: the contact address is made up. Put the real one in arsis/shop.json before this goes online.")
empty = [k for k in ("site", "buy_url", "download_url", "support_email", "seller") if not shop[k]]
if not shop["buy_url"]:
    print("NOT READY TO SELL: buy_url is empty in arsis/shop.json, so the Buy button only says the shop isn't open.")
print("website made:", ", ".join(P), "| still empty in shop.json:", ", ".join(empty) or "nothing")
