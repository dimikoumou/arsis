"""Free songs, licence keys and the update notice.

Free: the first N songs that get pads (they stay free to edit for good). After that a key from the shop
(Gumroad) unlocks everything. The key is checked online once, on activation, and again about once a month (a key
that was given away: once a week) when there is a connection; without one nothing changes. Only the key is sent, never anything about your music."""
from __future__ import annotations

import hashlib
import json
import os
import ssl
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from .brand import DATA, VERSION

VERIFY = "https://api.gumroad.com/v2/licenses/verify"
RECHECK = 30 * 86400
RECHECK_FREE = 7 * 86400   # a key somebody got for nothing
LOCK = threading.Lock()
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "shop.json"), encoding="utf-8") as _f:
    SHOP = json.load(_f)
FREE = int(SHOP["free_songs"])
MACS = int(SHOP["macs"])
FREE_MACS = int(SHOP.get("free_macs", 1))     # a key somebody got for nothing: his own Mac
SURE = 3 * 86400           # a key the shop doesn't know is asked about again this much later, before it stops working


class Refused(Exception):
    """A reason the user should read."""


class Unknown(Refused):
    """The shop says it has no such key, or that it was switched off."""


def developer() -> bool:
    """The code runs from the project folder, not from inside an app: the maker's own Mac."""
    return ".app/Contents/" not in os.path.abspath(__file__) and "ARSIS_CUSTOMER" not in os.environ


def _file(name: str) -> str:
    return os.path.join(DATA, name)


def _read(name: str, default):
    try:
        with open(_file(name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write(name: str, obj) -> None:
    p = _file(name)
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1)
    os.replace(p + ".tmp", p)


def _machine() -> str:
    """This Mac's hardware id. Asked twice before giving up; "" when macOS doesn't say."""
    return _hardware() or _hardware()


def _hardware() -> str:
    try:
        out = subprocess.run(["/usr/sbin/ioreg", "-rd1", "-c", "IOPlatformExpertDevice"], capture_output=True,
                             text=True, timeout=5).stdout
        return out.split('"IOPlatformUUID" = "')[1].split('"')[0]
    except (OSError, IndexError, subprocess.SubprocessError):
        return ""


def _seal(key: str, machine: str) -> str:
    return hashlib.sha256(f"arsis|{key}|{machine}".encode()).hexdigest()


def learn() -> bool:
    """Does the key include every lesson? (The first stage is free for everybody.)"""
    if developer():
        return True
    d, here = _read("licence.json", {}), _machine()
    return licensed() and d.get("learn") == _seal(d["key"] + "|learn", here or "") if here else bool(d.get("learn"))


def _with_learn(purchase: dict) -> bool:
    """The bigger of the two: the version he picked in the shop says so. A key that was given away has everything."""
    return purchase.get("price") == 0 or "learn" in json.dumps(purchase.get("variants") or "").lower()


def licensed() -> bool:
    if developer():
        return True
    d = _read("licence.json", {})
    if not d.get("key"):
        return False
    here = _machine()
    return not here or d.get("seal") == _seal(d["key"], here)        # never lock a buyer out over a hiccup


# --- the free songs. Counted by content id where there is one, so a renamed file is not a new song

def used() -> list[str]:
    return list(_read("free.json", {}).get("songs", []))


def may(song: str) -> bool:
    """May this song get pads? The ones that already did always may."""
    if licensed():
        return True
    have = used()
    return song in have or len(have) < FREE


def count(song: str) -> None:
    if licensed():
        return
    with LOCK:
        have = used()
        if song not in have:
            _write("free.json", dict(_read("free.json", {}), songs=have + [song]))


def renamed(old: str, new: str) -> None:
    """The one free set keeps its place under its new name."""
    with LOCK:
        f = _read("free.json", {})
        if str(f.get("set") or "").lower() == str(old or "").lower() != "":
            _write("free.json", dict(f, set=new))


def status() -> dict:
    on = licensed()
    up = _read("update.json", {})
    return {"licensed": on, "developer": developer(), "free": FREE, "used": min(len(used()), FREE), "macs": MACS,
            "price": SHOP["price"], "price_learn": SHOP["price_learn"], "learn": learn(), "buy": bool(buy_url()), "support": SHOP["support_email"],
            "key": ("…" + _read("licence.json", {}).get("key", "")[-4:]) if on and not developer() else "",
            "update": up.get("version", "") if _newer(up.get("version", "")) else ""}


# --- talking to the shop

def _site() -> dict:
    """What the website says today: the newest version, and where to buy. So a copy that was handed out before the
    shop opened can be bought and unlocked too."""
    import certifi
    with urllib.request.urlopen(urllib.request.Request(SHOP["site"].rstrip("/") + "/version.json",
                                headers={"User-Agent": f"Arsis/{VERSION}"}), timeout=10,
                                context=ssl.create_default_context(cafile=certifi.where())) as r:
        d = json.load(r)
    if not isinstance(d, dict):
        raise ValueError("not a version file")
    return d


def buy_url() -> str:
    """The shop's page: the one built in, else the one the website named. Only ever a page of Gumroad's."""
    u = SHOP["buy_url"] or str(_read("update.json", {}).get("buy") or "")
    p = urllib.parse.urlsplit(u)
    host = p.hostname or ""
    return u if p.scheme == "https" and (host == "gumroad.com" or host.endswith(".gumroad.com")) else ""


def _product() -> str:
    """Asked fresh each time and never read from a file on this Mac."""
    if SHOP["gumroad_product_id"]:
        return SHOP["gumroad_product_id"]
    try:
        return str(_site().get("product") or "") if SHOP["site"] else ""
    except (OSError, ValueError) as e:
        raise Refused("Couldn’t reach the shop. Check your internet connection and try again.") from e


def _post(data: dict) -> dict:
    import certifi
    req = urllib.request.Request(VERIFY, urllib.parse.urlencode(data).encode(),
                                 {"Accept": "application/json", "User-Agent": f"Arsis/{VERSION}"})
    try:
        with urllib.request.urlopen(req, timeout=15, context=ssl.create_default_context(cafile=certifi.where())) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:                         # the shop's answer for a key it doesn't know
            return {"success": False}
        raise Refused("The shop didn’t answer properly. Try again in a few minutes.") from e
    except (OSError, ValueError) as e:
        raise Refused("Couldn’t reach the shop. Check your internet connection and try again.") from e


def _check(key: str, use: bool) -> dict:
    product = _product()
    if not product:
        raise Refused("The shop isn’t open yet.")
    d = _post({"product_id": product, "license_key": key,
               "increment_uses_count": "true" if use else "false"})
    if not d.get("success"):
        raise Unknown("That key isn’t right. Copy it again from your receipt email.")
    p = d.get("purchase") or {}
    if p.get("refunded") or p.get("chargebacked") or (p.get("disputed") and not p.get("dispute_won")):
        raise Refused("This purchase was refunded, so its key no longer works.")
    return d


def activate(key: str) -> dict:
    key = "".join(key.split()).upper()
    if not key:
        raise Refused("Paste your licence key first.")
    if _read("licence.json", {}).get("key") == key and licensed():
        return status()
    d = _check(key, False)
    gift = (d.get("purchase") or {}).get("price") == 0
    macs = FREE_MACS if gift else MACS
    if int(d.get("uses") or 0) >= macs:
        raise Refused((f"This key is already used on {macs} Macs. " if macs > 1 else "This key is already used on another Mac. ") +
                      (f"Write to {SHOP['support_email']} and we’ll sort it out." if SHOP["support_email"] else ""))
    here = _machine()
    if not here:
        raise Refused("macOS didn’t answer a question about this Mac. Restart it and try again.")
    try:
        _check(key, True)                        # counts this Mac
    except Refused:                              # the key is good (see above): a lost answer must not cost a try
        pass
    _write("licence.json", {"key": key, "seal": _seal(key, here), "checked": time.time(), "gift": gift,
                            **({"learn": _seal(key + "|learn", here)} if _with_learn(d.get("purchase") or {}) else {})})
    return status()


def _newer(v: str) -> bool:
    n = lambda x: [int(p) for p in x.split(".")]
    try:
        return n(v) > n(VERSION)
    except ValueError:
        return False


def background() -> None:
    """Quietly, after the start: is the key still good, is there a new version? Being offline is fine."""
    def go():
        d = _read("licence.json", {})
        if not developer() and d.get("key") and time.time() - d.get("checked", 0) > (RECHECK_FREE if d.get("gift") else RECHECK) \
                and time.time() - d.get("doubt_asked", 0) > 86400:
            try:
                _check(d["key"], False)
                _write("licence.json", {k: v for k, v in dict(d, checked=time.time()).items() if not k.startswith("doubt")})
            except Unknown:                       # passed around and switched off, or the shop has a bad day: ask twice
                if d.get("doubt") and time.time() - d["doubt"] > SURE:
                    os.replace(_file("licence.json"), _file("licence-off.json"))
                else:
                    _write("licence.json", dict(d, doubt=d.get("doubt") or time.time(), doubt_asked=time.time()))
            except Refused as e:
                if "refunded" in str(e):          # only a clear no; a hiccup never locks anybody out
                    os.replace(_file("licence.json"), _file("licence-refunded.json"))
        if SHOP["site"] and (time.time() - _read("update.json", {}).get("looked", 0) > 86400 or not buy_url()):
            try:
                d = _site()
                _write("update.json", {"version": str(d.get("version", "")), "buy": str(d.get("buy") or ""), "looked": time.time()})
            except (OSError, ValueError, AttributeError):
                pass
    threading.Thread(target=go, daemon=True).start()
