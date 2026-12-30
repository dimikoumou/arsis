"""Free songs and licence keys. The shop is a stand-in: nothing goes online."""
import json

import pytest

from arsis import licence as L
from arsis import server


@pytest.fixture
def customer(tmp_path, monkeypatch):
    monkeypatch.setenv("ARSIS_CUSTOMER", "1")
    monkeypatch.setattr(L, "DATA", str(tmp_path))
    monkeypatch.setitem(L.SHOP, "gumroad_product_id", "prod")
    monkeypatch.setattr(L, "FREE", 1)
    monkeypatch.setattr(L, "_hardware", lambda: "this mac")
    return tmp_path


def shop(monkeypatch, uses=0, **purchase):
    calls = []

    def post(d):
        calls.append(d)
        return {"success": d["license_key"] == "GOOD-1", "uses": uses, "purchase": purchase}
    monkeypatch.setattr(L, "_post", post)
    return calls


def test_free_songs_then_locked_then_unlocked(customer, env, info, monkeypatch):
    xml = env.xml(info, include=["Synth Main", "Synth Odd Phrases"])
    s = env.run(xml)
    assert len(s["done"]) + len(s["flagged"]) == 1 and len(s["locked"]) == 1 and len(env.tracks()) == 1
    s = env.run(xml, all_tracks=True)                  # the free song can be redone for ever
    assert len(s["done"]) + len(s["flagged"]) == 1 and len(s["locked"]) == 1
    calls = shop(monkeypatch)
    assert L.activate(" good-1 ")["licensed"]
    assert [c["increment_uses_count"] for c in calls] == ["false", "true"]     # one Mac counts once
    s = env.run(xml, all_tracks=True)
    assert len(s["done"]) + len(s["flagged"]) == 2 and not s["locked"]


@pytest.mark.parametrize("uses,purchase,key,says", [
    (0, {}, "BAD", "isn’t right"), (3, {}, "GOOD-1", "3 Macs"), (1, {"refunded": True}, "GOOD-1", "refunded"),
    (1, {"disputed": True, "dispute_won": False}, "GOOD-1", "refunded"), (0, {}, "  ", "Paste")])
def test_keys_that_do_not_work(customer, monkeypatch, uses, purchase, key, says):
    calls = shop(monkeypatch, uses, **purchase)
    with pytest.raises(L.Refused, match=says):
        L.activate(key)
    assert not L.licensed() and all(c["increment_uses_count"] == "false" for c in calls)


def test_a_copied_licence_file_does_not_work_on_another_mac(customer, monkeypatch):
    shop(monkeypatch)
    L.activate("GOOD-1")
    assert L.licensed()
    monkeypatch.setattr(L, "_hardware", lambda: "other")
    assert not L.licensed()


def test_offline_never_locks_but_a_refund_does(customer, monkeypatch):
    shop(monkeypatch)
    L.activate("GOOD-1")
    d = json.load(open(customer / "licence.json"))
    (customer / "licence.json").write_text(json.dumps(dict(d, checked=0)))
    now = lambda target, daemon: type("T", (), {"start": staticmethod(target)})
    monkeypatch.setattr(L.threading, "Thread", now)

    def offline(d):
        raise L.Refused("Couldn’t reach the shop.")
    monkeypatch.setattr(L, "_post", offline)
    L.background()
    assert L.licensed()
    shop(monkeypatch, refunded=True)
    L.background()
    assert not L.licensed()


def test_the_makers_copy_is_unlocked():
    assert L.licensed() and L.status()["developer"]


def test_other_web_pages_cannot_talk_to_the_app():
    import http.client
    import threading
    srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]

    def ask(method, path, **h):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        c.request(method, path, b"{}" if method == "POST" else None, h)
        return c.getresponse().status
    assert ask("GET", "/") == 200
    assert ask("GET", "/", Host="evil.example") == 403
    assert ask("POST", "/api/stop", Origin="https://evil.example", **{"Content-Type": "application/json"}) == 403
    assert ask("POST", "/api/stop", **{"Content-Type": "text/plain"}) == 403
    assert ask("POST", "/api/stop", **{"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{port}"}) == 200
    srv.shutdown()


def test_a_free_key_is_for_one_mac(customer, monkeypatch):
    shop(monkeypatch, uses=1, price=0)
    with pytest.raises(L.Refused, match="another Mac"):
        L.activate("GOOD-1")
    shop(monkeypatch, uses=1, price=2900)
    assert L.activate("GOOD-1")["licensed"]


def test_no_setting_unlocks_everything(customer, monkeypatch):
    monkeypatch.setitem(L.SHOP, "early", True)
    assert not L.licensed()


def test_a_key_that_was_switched_off_stops_but_not_at_the_first_no(customer, monkeypatch):
    shop(monkeypatch)
    L.activate("GOOD-1")
    file = customer / "licence.json"
    edit = lambda **k: file.write_text(json.dumps(dict(json.loads(file.read_text()), **k)))
    edit(checked=0)
    monkeypatch.setattr(L.threading, "Thread", lambda target, daemon: type("T", (), {"start": staticmethod(target)}))
    monkeypatch.setattr(L, "_post", lambda d: {"success": False})
    L.background()
    assert L.licensed()                                  # could be a bad day at the shop
    edit(doubt_asked=0)
    shop(monkeypatch)
    L.background()                                       # it was: forgotten
    assert L.licensed() and "doubt" not in json.loads(file.read_text())
    monkeypatch.setattr(L, "_post", lambda d: {"success": False})
    edit(checked=0)
    L.background()
    edit(doubt=1, doubt_asked=0)
    L.background()                                       # still no, days later
    assert not L.licensed()


@pytest.mark.parametrize("price,days,asked", [(0, 8, True), (0, 5, False), (2900, 8, False), (2900, 31, True)])
def test_a_given_key_is_checked_every_week_a_paid_one_every_month(customer, monkeypatch, price, days, asked):
    shop(monkeypatch, price=price)
    L.activate("GOOD-1")
    file = customer / "licence.json"
    file.write_text(json.dumps(dict(json.loads(file.read_text()), checked=L.time.time() - days * 86400)))
    monkeypatch.setattr(L.threading, "Thread", lambda target, daemon: type("T", (), {"start": staticmethod(target)}))
    calls = shop(monkeypatch, price=price)
    L.background()
    assert bool(calls) == asked and L.licensed()


def test_a_copy_from_before_the_shop_opened_can_be_bought_and_unlocked(monkeypatch, tmp_path):
    import json as J
    monkeypatch.setattr(L, "DATA", str(tmp_path))
    monkeypatch.setenv("ARSIS_CUSTOMER", "1")
    monkeypatch.setitem(L.SHOP, "buy_url", "")
    monkeypatch.setitem(L.SHOP, "gumroad_product_id", "")
    monkeypatch.setattr(L, "_machine", lambda: "mac")
    asked = []
    monkeypatch.setattr(L, "_post", lambda d: asked.append(d["product_id"]) or {"success": True, "uses": 0, "purchase": {"price": 2900}})
    monkeypatch.setattr(L, "_site", lambda: {"version": "1.0"})
    import pytest
    with pytest.raises(L.Refused, match="isn’t open"):
        L.activate("K-1")
    # somebody writes his own product into the file on his Mac: it isn't read
    (tmp_path / "update.json").write_text(J.dumps({"product": "mine", "buy": "https://evil.example/l/x"}))
    assert L.buy_url() == "" and not asked
    monkeypatch.setattr(L, "_site", lambda: {"product": "real=="})
    assert L.activate("K-1")["licensed"] and set(asked) == {"real=="}
    (tmp_path / "update.json").write_text(J.dumps({"buy": "https://a.gumroad.com/l/arsis"}))
    assert L.status()["buy"]
    (tmp_path / "update.json").write_text(J.dumps({"buy": "https://gumroad.com.evil.example/l/arsis"}))
    assert not L.status()["buy"]


def test_payment_details_are_checked_before_they_are_kept():
    import importlib.util
    import os
    import pytest
    s = importlib.util.spec_from_file_location("payment", os.path.join(os.path.dirname(__file__), "../site/payment.py"))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    assert m.clean(" dimi.gumroad.com/l/arsis?x=1 ", "AbC_123-xyz==", " A  B ") == ("https://dimi.gumroad.com/l/arsis", "AbC_123-xyz==", "A B")
    for bad in (("https://app.gumroad.com/l/x", "abcdefgh12", "A"), ("https://evil.com/l/x", "abcdefgh12", "A"),
                ("dimi.gumroad.com/l/a", "a b", "A"), ("dimi.gumroad.com/l/a", "abcdefgh12", " ")):
        with pytest.raises(SystemExit):
            m.clean(*bad)
