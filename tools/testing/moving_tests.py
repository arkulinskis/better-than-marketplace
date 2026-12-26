"""Server tests for moving out (2026-12-26): price plans, moving sale, pick-up times, holds, offers, friend links, wanted
posts, signals, measurements, room sweeps. Run by test_server.py, which hands over its helpers.

Time travel: at(dt) sets the server's clock (common.now), so a no-show or a price drop doesn't need waiting.
"""
import datetime as dt
import json


def run(call, as_user, denied, ok, bad, person, T, M, JPEG):
    C, Market, Lifetime = M["common"], M["Market"], M["Lifetime"]
    real_now, clock = C.now, [None]
    C.now = lambda: clock[0] or real_now()
    base = real_now()

    def at(delta):
        clock[0] = base + delta

    sessions = M["common"].anvil.server.session
    fresh = lambda: [sessions.pop(k, None) for k in list(sessions._d) if str(k).startswith("rate_")]  # noqa: E731

    def member(name, lat=45.5246, lng=-73.5996, **kw):
        u = person(name.lower().replace(" ", ".") + "@private-mail.test", name, adult_confirmed_at=base, spot_label="Mile End", spot_lat=lat, spot_lng=lng, **kw)
        return u

    def photo():
        return ok(call("upload_photo", JPEG, JPEG))["key"]

    def post(title, price=20, extra=None):
        fresh()
        mode = "free" if price == 0 else "offer" if price is None else "price"
        return ok(call("create_listing", title, mode, price, "", [photo()], extra))["key"]

    row = lambda k: T.listings.get(key=k)  # noqa: E731
    nora, omar, pia, quin = member("Nora Vell", 45.523, -73.598), member("Omar Diaz"), member("Pia Lund"), member("Quin Abe")

    # ---- names never come from an email address
    ghost = person("jane.secret@private-mail.test", None, adult_confirmed_at=base, spot_label="Mile End", spot_lat=45.52, spot_lng=-73.6)
    as_user(ghost)
    gk = post("Ghost lamp")
    as_user(None)
    page = call("get_listing", gk)
    assert page["item"]["seller"]["name"] == "A neighbour" and "jane" not in json.dumps(page).lower()

    # ---- a price that comes down by itself
    as_user(nora)
    desk = post("Oak desk", 100, {"size": {"w": 120, "h": 75, "d": 60}})
    assert row(desk)["size"] == {"w": 120.0, "h": 75.0, "d": 60.0}
    bad(call("create_listing", "Half measured", "price", 5, "", [photo()], {"size": {"w": 10, "h": 0, "d": 0}}))
    tz = "America/Toronto"
    today = C.today_in(tz)
    until = (today + dt.timedelta(days=4)).isoformat()
    bad(call("set_price_plan", desk, 100, until, True, tz), "the floor is under today's price")
    bad(call("set_price_plan", desk, 40, today.isoformat(), True, tz), "the last day is after today")
    bad(call("set_price_plan", desk, 0, until, True, tz))
    r = ok(call("set_price_plan", desk, 40, until, True, tz))
    assert [s["price"] for s in r["plan"]["steps"]] == [100, 85, 70, 55, 40, None] and r["plan"]["steps"][-1]["mode"] == "free"
    as_user(omar)
    bad(call("set_price_plan", desk, 1, until, True, tz), "only the owner")
    noon = dt.timedelta(hours=12) - (C.now().astimezone(M["common"].zoneinfo.ZoneInfo(tz)).replace(tzinfo=None) - dt.datetime.combine(today, dt.time()))
    seen = []
    ok(call("toggle_save", desk))
    chat0 = ok(call("start_chat", desk, "Is this still available?"))["chat"]
    for day in range(6):
        at(noon + dt.timedelta(days=day))
        a = call("browse", {"q": "oak desk"})["items"][0]
        b = ok(call("get_listing", desk))["item"]
        c = ok(call("get_chat", chat0))["chat"]
        assert (a["price"], a["price_mode"]) == (b["price"], b["price_mode"]) == (c["price"], c["price_mode"]), "one price everywhere"
        seen.append(a["price"] if a["price_mode"] == "price" else 0)
        assert (a["was"] is None) == (day == 0)
    assert seen == [100, 85, 70, 55, 40, 0]
    assert call("browse", {"filter": "free", "q": "oak desk"})["total"] == 1, "free after the last day, also for the filter"
    at(noon + dt.timedelta(days=3))
    assert [x["price"] for x in call("browse", {"sort": "cheap", "q": "desk"})["items"] if x["key"] == desk] == [55]
    saved = call("my_saved")
    assert saved["items"][0]["down"] == 45 and saved["down"] == 1, "cheaper than when it was saved"
    # the floor and the dates are the seller's business: raw answers for a guest, a stranger and a chat partner
    for who in (None, pia, omar):
        as_user(who)
        fresh()
        raw = json.dumps([call("get_listing", desk), call("browse", {"q": "desk"}), call("seller_page", call("get_listing", desk)["item"]["seller"]["key"])]
                         + ([call("get_chat", chat0), call("list_chats"), call("my_saved")] if who is omar else []))
        assert '"plan": {' not in raw and "floor" not in raw and until not in raw, "a buyer can read the plan"
        assert "45.523" not in raw and "-73.598" not in raw and "private-mail" not in raw, "exact spot or email in a public answer"
    as_user(nora)
    ed = ok(call("get_for_edit", desk))["item"]
    assert ed["price"] == 55 and ed["plan"]["floor"] == 40
    ok(call("update_listing", desk, "Oak desk", "price", 55, "Now with a note", ed["photo_keys"]))
    assert row(desk)["plan"] and row(desk)["note"] == "Now with a note", "editing the words keeps the plan"
    ok(call("update_listing", desk, "Oak desk", "price", 60, "", ed["photo_keys"]))
    assert row(desk)["plan"] is None and row(desk)["price"] == 60, "a new price ends it"
    assert row(desk)["size"], "the measurements stay when the form doesn't send them"
    ok(call("set_price_plan", desk, 40, until, False, tz))
    ok(call("set_price_plan", desk))
    assert row(desk)["plan"] is None and row(desk)["price"] == 60, "stopping keeps today's price"

    # ---- a moving sale
    at(dt.timedelta())
    fresh()
    bad(call("move_items", [desk]), "start the sale first")
    bad(call("save_move", "", (today - dt.timedelta(days=1)).isoformat(), "", tz))
    bad(call("save_move", "Call 514 555 1234", until, "", tz), "no phone numbers in public")
    bad(call("save_move", "", until, "mail me at x@example.com", tz))
    st = ok(call("save_move", "", until, "Third floor", tz, True))
    assert st["sale"]["title"] == "Nora's moving sale" and [i["key"] for i in st["items"]] == [desk] and st["sale"]["link"].endswith("/sale/" + st["sale"]["key"])
    sale = st["sale"]["key"]
    assert ok(call("save_move", "Everything goes", until, "Third floor", tz))["sale"]["key"] == sale, "one open sale per person"
    chair, lamp = post("Blue chair", 30, {"move": True}), post("Tall lamp", 10, {"move": True})
    offer_only = post("Odd vase", None)
    st = ok(call("move_items", [offer_only]))
    assert len(st["items"]) == 4 and not st["outside"]
    st = ok(call("move_items", [offer_only], False))
    assert len(st["items"]) == 3 and len(st["outside"]) == 1
    as_user(pia)
    ok(call("move_items", [desk])) if False else bad(call("move_items", [desk]), "not my item, no sale of my own")
    as_user(None)
    s = ok(call("sale_page", sale))["sale"]
    assert s["name"] == "Nora" and s["area"] == "Mile End" and len(s["items"]) == 3 and s["until"] == until and not s["over"]
    raw = json.dumps(s)
    assert "private-mail" not in raw and "45.52" not in raw and '"floor"' not in raw and "Vell" not in raw, "first name and area only"
    bad(call("sale_page", "nope"))
    status, text = M["SaleRoutes"].page(sale, "https://x.test")
    assert status == 200 and 'property="og:image" content="https://x.test/_/api/photo?k=' in text and "Oak desk" in text and "45.52" not in text
    assert M["SaleRoutes"].page("nope", "https://x.test")[0] == 404
    as_user(nora)
    ok(call("save_move", "<script>alert(1)</script>", until, "", tz))
    assert "<script>alert" not in M["SaleRoutes"].page(sale, "https://x.test")[1]
    ok(call("save_move", "Everything goes", until, "", tz))
    at(dt.timedelta(days=6))
    as_user(None)
    assert ok(call("sale_page", sale))["sale"]["over"] and "is over" in M["SaleRoutes"].page(sale, "https://x.test")[1]
    at(dt.timedelta())

    # ---- the whole home in one tap (paid only when payments are on)
    as_user(nora)
    real_unlocked = Lifetime.unlocked
    Lifetime.unlocked = lambda user=None, s=None, was_free=False: False
    r = bad(call("plan_home", 50, True, tz))
    assert r["locked"] is True
    Lifetime.unlocked = real_unlocked
    bad(call("plan_home", 55, True, tz))
    r = ok(call("plan_home", 50, True, tz))
    assert r["planned"] == 3 and row(chair)["plan"]["floor"] == 15
    for k in (desk, chair, lamp):
        ok(call("set_price_plan", k))

    # ---- room sweeps: 12 are free, then the one-time price; one by one stays free
    Lifetime.unlocked = lambda user=None, s=None, was_free=False: False
    as_user(quin)
    for i in range(12):
        post("Swept thing %d" % i, 5, {"via": "sweep"})
    fresh()
    r = bad(call("create_listing", "Swept 13", "price", 5, "", [photo()], {"via": "sweep"}))
    assert r["locked"] is True
    post("Snapped by hand", 5)
    Lifetime.unlocked = real_unlocked
    post("Swept 13", 5, {"via": "sweep"})
    assert call("my_move")["sweep"]["used"] == 13

    # ---- pick-up times: one time, one buyer
    as_user(nora)
    iso = lambda h: (base + dt.timedelta(hours=h)).isoformat()  # noqa: E731
    bad(call("add_slots", [iso(5)], 30, "  "))
    bad(call("add_slots", [iso(-5), "junk"], 30, "Metro"))
    r = ok(call("add_slots", [iso(24), iso(25), iso(25), iso(48)], 30, "Laurier metro, 12 Secret Street", 45.5277, -73.5866))
    assert r["added"] == 3 and len(r["slots"]) == 3
    s1, s2, s3 = [x["id"] for x in r["slots"]]
    for who in (None, omar):
        as_user(who)
        it = ok(call("get_listing", desk))["item"]
        assert "Secret" not in json.dumps(it) and it["slots_n"] == 3 and len(it["slots"]) == (3 if who else 0), "times yes, the place no"
    fresh()
    ck = ok(call("book_slot", desk, s1, "Sat 10:00"))["chat"]
    assert ck == chat0 and row(desk)["status"] == "reserved" and row(desk)["held_chat"]["key"] == ck
    g = ok(call("get_chat", ck))
    assert g["plan"]["status"] == "confirmed" and "Secret" in g["plan"]["place"] and "Secret" not in g["messages"][-1]["text"] and g["chat"]["held"] == "you"
    as_user(pia)
    fresh()
    bad(call("book_slot", chair, s1, "Sat"), "that time is taken")
    bad(call("book_slot", desk, s2, "Sat"), "the desk is taken")
    raw = json.dumps([call("get_listing", desk), call("sale_page", sale), call("list_chats")])
    assert "Secret" not in raw and "Omar" not in raw, "a stranger sees neither the place nor who comes"
    bad(call("get_chat", ck))
    as_user(nora)
    bad(call("delete_slot", s1), "booked times can't just vanish")
    assert [x["buyer"] for x in call("my_slots")["slots"]] == ["Omar", None, None]
    # nobody comes: an hour after the time the item is for sale again for whoever looks next, and both hear about it
    at(dt.timedelta(hours=24, minutes=59))
    as_user(None)
    assert ok(call("get_listing", desk))["item"]["status"] == "reserved", "grace time"
    at(dt.timedelta(hours=25, minutes=1))
    assert ok(call("get_listing", desk))["item"]["status"] == "active"
    as_user(omar)
    g = ok(call("get_chat", ck))
    n = len([m for m in g["messages"] if "for sale again" in m["text"]])
    assert n == 1 and g["chat"]["held"] == ""
    as_user(nora)
    fresh()
    assert len([m for m in ok(call("get_chat", ck))["messages"] if "for sale again" in m["text"]]) == 1, "said once"
    ok(call("mark_pickup", ck, False))
    # running late buys an extra hour; a cancelled booking frees the time and the item
    at(dt.timedelta())
    as_user(pia)
    fresh()
    ck2 = ok(call("book_slot", chair, s2, "Sat 11:00"))["chat"]
    at(dt.timedelta(hours=25, minutes=10))
    ok(call("answer_pickup", ck2, "late"))
    at(dt.timedelta(hours=26, minutes=30))
    assert ok(call("get_listing", chair))["item"]["status"] == "reserved"
    ok(call("mark_pickup", ck2, True))
    at(dt.timedelta(hours=90))
    assert ok(call("get_listing", chair))["item"]["status"] == "reserved", "they met: it stays reserved until the seller marks it sold"
    at(dt.timedelta())
    fresh()
    ck3 = ok(call("book_slot", lamp, s3, "Sun 10:00"))["chat"]
    ok(call("answer_pickup", ck3, "cancel"))
    assert row(lamp)["status"] == "active" and T.slots.get(start=base + dt.timedelta(hours=48))["taken"] is None
    as_user(nora)
    ok(call("delete_slot", s3))

    # ---- one offer for several things
    as_user(omar)
    fresh()
    bad(call("make_offer", [lamp, gk], 20), "one seller at a time")
    bad(call("make_offer", [], 20))
    bad(call("make_offer", [lamp], -1))
    bad(call("make_offer", [chair, lamp], 20), "the chair is kept for Pia")
    as_user(nora)
    ok(call("set_listing_status", chair, "active"))
    assert [m for m in ok(call("get_chat", ck2))["messages"] if "isn't kept for Pia" in m["text"]], "told when the seller takes it back"
    ok(call("set_price_plan", chair, 25, until, False, tz))
    as_user(omar)
    r = ok(call("make_offer", [chair, lamp], 28))
    o1 = r["offer"]["key"]
    assert r["offer"]["total"] == 40 and "below" not in r["offer"] and "lowest" not in json.dumps(r).lower(), "the floor isn't in the buyer's answer"
    bad(call("answer_offer", o1, "accept"), "only the seller accepts")
    as_user(pia)
    bad(call("answer_offer", o1, "accept"), "outsiders can't touch it")
    as_user(nora)
    ock = r["chat"]
    g = ok(call("get_chat", ock))
    assert g["offer"]["below"] == 35, "the seller sees that it is under their lowest price"
    # the chair goes to somebody else first: the offer shrinks and the buyer has to agree
    ok(call("set_listing_status", chair, "sold"))
    r = ok(call("answer_offer", o1, "accept"))
    assert r["offer"]["status"] == "changed" and r["offer"]["amount"] == 7 and len(r["offer"]["items"]) == 1 and row(lamp)["status"] == "active"
    as_user(omar)
    assert [m for m in ok(call("get_chat", ock))["messages"] if "\u201cBlue chair\u201d is gone meanwhile" in m["text"]]
    ok(call("answer_offer", o1, "confirm"))
    as_user(nora)
    r = ok(call("answer_offer", o1, "accept"))
    assert r["offer"]["status"] == "accepted" and row(lamp)["status"] == "reserved" and r["offer"]["amount"] == 7
    bad(call("answer_offer", o1, "accept"), "answered once")
    # an agreed amount doesn't move with the price, and two days without a time free the item
    ok(call("update_listing", lamp, "Tall lamp", "price", 99, "", row(lamp)["photo_keys"]))
    as_user(omar)
    assert ok(call("get_chat", ock))["offer"]["amount"] == 7
    ok(call("propose_pickup", ock, iso(40), "Library", None, None, "Mon"), "the chat's own item is sold, but the lamp is still kept")
    ok(call("answer_pickup", ock, "cancel"))
    at(dt.timedelta(hours=49))
    assert ok(call("get_chat", ock)) and row(lamp)["status"] == "active" and T.offers.get(key=o1)["status"] == "ended"
    at(dt.timedelta())
    fresh()
    r = ok(call("make_offer", [lamp, desk], 70))
    o2, ock2 = r["offer"]["key"], r["chat"]
    as_user(nora)
    ok(call("answer_offer", o2, "accept"))
    ok(call("answer_offer", o2, "sold"))
    assert row(lamp)["status"] == row(desk)["status"] == "sold" and T.offers.get(key=o2)["status"] == "done"

    # ---- a page for a friend
    vase_chat = None
    as_user(pia)
    fresh()
    vase_chat = ok(call("start_chat", offer_only, "Hello, could I see it?"))["chat"]
    bad(call("friend_link", vase_chat), "nothing agreed yet")
    ok(call("propose_pickup", vase_chat, iso(30), "Mile End library", 45.52, -73.59, "Sun 4 pm"))
    as_user(nora)
    ok(call("answer_pickup", vase_chat, "confirm"))
    as_user(pia)
    tok = ok(call("friend_link", vase_chat))["token"]
    assert ok(call("friend_link", vase_chat))["token"] == tok and ok(call("get_chat", vase_chat))["plan"]["friend"] == tok
    as_user(nora)
    assert ok(call("get_chat", vase_chat))["plan"]["friend"] is None, "the other side doesn't learn about the link"
    as_user(None)
    p = ok(call("meet_page", tok))
    assert p["name"] == "Pia" and p["place"] == "Mile End library" and set(p) == {"ok", "state", "name", "at", "place", "lat", "lng", "ends"}
    assert "Nora" not in json.dumps(p) and "vase" not in json.dumps(p).lower()
    at(dt.timedelta(hours=33, minutes=1))
    bad(call("meet_page", tok), "over three hours after the meeting")
    at(dt.timedelta())
    as_user(nora)
    ok(call("answer_pickup", vase_chat, "cancel"))
    as_user(None)
    assert call("meet_page", tok)["state"] == "off" and "place" not in call("meet_page", tok)
    as_user(pia)
    ok(call("friend_link", vase_chat, False))
    as_user(None)
    bad(call("meet_page", tok))
    bad(call("meet_page", None))

    # ---- wanted posts
    as_user(None)
    assert denied("post_want", "x") and denied("answer_want", "x", "y") and denied("report_want", "x", "scam")
    as_user(pia)
    fresh()
    bad(call("post_want", "Desk, call 514-555-1234"))
    bad(call("post_want", "Desk", 20, "see www.example.com"))
    bad(call("post_want", "x"))
    ok(call("post_want", "Small couch", 80, "Two seats"))
    mine = call("list_wants")["mine"]
    assert len(mine) == 1 and mine[0]["max_price"] == 80
    as_user(omar)
    hint = ok(call("price_hint", "Green sofa"))
    assert [w["title"] for w in hint["wants"]] == ["Small couch"], "a seller typing sofa hears about the couch"
    raw = json.dumps(call("list_wants"))
    assert "private-mail" not in raw and "45.52" not in raw and "Lund" not in raw
    sofa = post("Green sofa", 70)
    wk = mine[0]["key"]
    as_user(nora)
    bad(call("answer_want", wk, sofa), "not my sofa")
    bad(call("close_want", wk))
    as_user(omar)
    wc = ok(call("answer_want", wk, sofa))["chat"]
    as_user(pia)
    assert "Small couch" in ok(call("get_chat", wc))["messages"][0]["text"] and ok(call("get_chat", wc))["chat"]["role"] == "buying"
    for who in (nora, omar, quin):
        as_user(who)
        fresh()
        ok(call("report_want", wk, "scam"))
    assert wk not in [w["key"] for w in call("list_wants")["wants"]], "three reports hide it"
    boss = T.users.get(email="admin@example.com")
    as_user(boss)
    rep = [x for x in call("admin_reports")["reports"] if x.get("want")]
    assert len(rep) == 3 and rep[0]["want"]["title"] == "Small couch"
    ok(call("admin_resolve_report", rep[0]["id"], "delete"))
    assert T.wants.get(key=wk)["status"] == "closed" and not [x for x in call("admin_reports")["reports"] if x.get("want")]

    # ---- signals: nothing until there are three, never a rank
    as_user(None)
    nk = nora["public_key"]
    assert ok(call("seller_page", nk))["seller"]["signals"]["met"] is None, "two pick-ups are too few to say anything"
    sig = ok(call("seller_page", C.public_key(quin)))["seller"]["signals"]
    assert sig == {"met": None, "total": None, "reply": None, "new": True}, sig
    for i in range(3):
        b = member("Buyer %d Test" % i)
        as_user(b)
        k = ok(call("start_chat", offer_only, "Hi there"))["chat"]
        at(dt.timedelta(minutes=20))
        as_user(nora)
        ok(call("send_message", k, "Hello!"))
        at(dt.timedelta())
        T.meetups.add_row(chat=T.chats.get(key=k), buyer=b, seller=nora, proposer=b, at=base, place="x", status="confirmed", buyer_mark="met", seller_mark="",
                          created=base, updated=base, is_demo=False)
    as_user(None)
    sig = ok(call("seller_page", nk))["seller"]["signals"]
    assert sig["met"] == sig["total"] == 4 and sig["reply"] == "within an hour" and sig["new"] is False, sig

    # ---- giving away
    as_user(omar)
    assert ok(call("give_away", [sofa, desk]))["n"] == 1 and row(sofa)["price_mode"] == "free" and row(desk)["status"] == "sold"
    as_user(nora)
    ok(call("end_move"))
    assert call("my_move")["sale"] is None
    as_user(None)
    assert ok(call("sale_page", sale))["sale"]["over"] is True

    # ---- will it fit (client_code/fit.py, plain geometry)
    import importlib.util
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[2]

    def load(name):
        spec = importlib.util.spec_from_file_location(name, root / "client_code" / (name + ".py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    fit, places = load("fit"), load("places")
    assert fit.door((120, 74, 60), 76, 203)["answer"] == "yes", "a desk goes through on its side"
    sofa_box = (200, 85, 90)
    assert fit.door(sofa_box, 76, 203)["answer"] == "no" and fit.door(sofa_box, 86, 203)["answer"] in ("tight", "no")
    r = fit.door((100, 100, 8), 80, 90)
    assert r["answer"] == "yes" and 20 < r["tilt"] < 70, "a table top goes through a low hatch at an angle"
    assert fit.door((80, 200, 10), 80, 203)["answer"] == "tight" or fit.door((80, 200, 10), 80, 203)["tilt"] == 0
    r = fit.door((90, 90, 90), 80, 200)
    assert r["answer"] == "no" and r["spare"] == -10, "too big by ten centimetres"
    assert round(fit.corner(200, 0.001, 100, 100)) == round(100 * 2 * 2 ** 0.5 - 200), "the ladder round the corner: (a^2/3 + b^2/3)^3/2"
    assert fit.stairs((200, 85, 90), 90, 90)["answer"] == "no" and fit.stairs((80, 60, 50), 90, 90)["answer"] == "yes"
    assert fit.stairs((60, 60, 210), 90, 90, 250)["answer"] == "yes", "stood on end it turns easily"
    assert fit.car((120, 74, 60), 100, 75, 150)["answer"] == "yes" and fit.car((120, 74, 60), 100, 75, 100)["answer"] == "no"
    assert fit.from_cm(fit.to_cm(30, "in"), "in") == 30 and fit.from_cm(76.2, "cm") == 76
    assert places.match("Blue two-seat sofa", places.PLACES[0]) and not places.match("Tall shelf", places.PLACES[0])
    assert not places.match("Desk lamp", places.PLACES[0]) and places.match("Desk lamp", places.PLACES[2]) and not places.match("Bookshelf", places.PLACES[2])
    assert not places.match("Sofa bed", places.PLACES[0]) and places.near(45.5, -73.6) and not places.near(43.65, -79.38)
    assert all(p["url"].startswith("https://") for p in places.PLACES)

    # ---- the demo sale
    demo = T.moves.get(is_demo=True)
    d = ok(call("sale_page", demo["key"]))["sale"]
    assert len(d["items"]) == 7 and d["slots"] == 9 and not d["over"] and [i for i in d["items"] if i["was"]]
    C.now = real_now
