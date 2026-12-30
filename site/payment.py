"""python3 site/payment.py LINK PRODUCT_ID SELLER: checks the three and writes them to arsis/shop.json."""
import json
import os
import re
import sys
from urllib.parse import urlsplit

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def clean(link, product, seller):
    link, product, seller = link.strip(), product.strip(), " ".join(seller.split())
    if "://" not in link:
        link = "https://" + link
    u = urlsplit(link)
    host = u.hostname or ""
    if u.scheme != "https" or not (host == "gumroad.com" or host.endswith(".gumroad.com")) or "/l/" not in u.path:
        raise SystemExit("That isn't a Gumroad product link. It should look like https://yourname.gumroad.com/l/arsis. Nothing was changed.")
    if host == "app.gumroad.com":
        raise SystemExit("That's your own edit page. Use the link under Share. Nothing was changed.")
    if not re.fullmatch(r"[A-Za-z0-9_\-]{8,64}={0,2}", product):
        raise SystemExit("That doesn't look like a product ID. It's a row of letters and numbers in the License key block, often ending in ==. Nothing was changed.")
    if not seller:
        raise SystemExit("The terms page needs a name. Nothing was changed.")
    return f"https://{host}{u.path.rstrip('/')}", product, seller


def main(argv):
    link, product, seller = clean(*argv)
    p = os.path.join(ROOT, "arsis", "shop.json")
    with open(p, encoding="utf-8") as f:
        shop = json.load(f)
    with open(os.path.join(ROOT, "arsis", "brand.py"), encoding="utf-8") as f:
        version = re.search(r'^VERSION = "(.*)"', f.read(), re.M)[1]
    shop.update(buy_url=link, gumroad_product_id=product, seller=seller, released=version)
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(shop, f, indent=2, ensure_ascii=False)
    os.replace(p + ".tmp", p)


if __name__ == "__main__":
    main(sys.argv[1:])
