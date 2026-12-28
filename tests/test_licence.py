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


def test_the_early_copy_is_free_for_good(customer, monkeypatch):
    monkeypatch.setitem(L.SHOP, "early", True)
    assert L.licensed() and L.status()["early"]
    L.keep_early()
    monkeypatch.setitem(L.SHOP, "early", False)            # they install the normal version later
    assert L.licensed() and L.status()["early"] and L.status()["key"] == ""
    monkeypatch.setattr(L, "_hardware", lambda: "another mac")
    assert not L.licensed()


def test_the_early_word_is_not_a_key(customer):
    with pytest.raises(L.Refused, match="isn’t right"):
        L.activate("early")
    assert not L.licensed()
