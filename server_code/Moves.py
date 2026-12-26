"""A moving sale: one link for everything somebody sells before they move, with a last pick-up day.

Public (sale_page, and /sale/<key> in SaleRoutes.py): title, first name, area, last day, note, the items. Never the
address, the map point or anything about the plan behind the prices. One open sale per member.
"""
import datetime as dt

import anvil.server
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables

from . import common as C
from . import DemoData, Holds, Lifetime, Market, Selling, Slots

MAX_DAYS = 180


def open_move(user):
    moves = C.table("moves")
    if moves is None or user is None:
        return None
    for m in moves.search(tables.order_by("created", ascending=False), owner=user, status="open"):
        return m
    return None


def last_day(m):
    """The last pick-up day as YYYY-MM-DD. The demo sale is always about to end."""
    if m["is_demo"]:
        return (C.today_in(m["tz"]) + dt.timedelta(days=8)).isoformat()
    return m["until"]


def over(m):
    last = C.parse_day(last_day(m))
    return m["status"] != "open" or last is None or C.today_in(m["tz"]) > last


def badge(r):
    """For an item's page: the running moving sale it belongs to."""
    m = C.col(r, "move")
    return None if m is None or over(m) else {"key": m["key"], "title": m["title"], "until": last_day(m)}


def brief(user):
    m = open_move(user)
    return None if m is None else {"key": m["key"], "title": m["title"], "until": m["until"], "over": over(m)}


def link(key):
    return (anvil.server.get_app_origin() or "").rstrip("/") + "/sale/" + key


def _items(m):
    rows = [Holds.settle(r) for r in app_tables.listings.search(tables.order_by("created"), move=m)]
    return [r for r in rows if r is not None]


@anvil.server.callable
def sale_page(key, opts=None):
    """One moving sale, for anybody with the link."""
    DemoData.ensure_loaded()
    d = public_sale(key, C.me(), opts)
    if d is None:
        return C.fail("This moving sale doesn't exist (any more).")
    m = C.table("moves").get(key=key)
    if not d["mine"]:
        seen = anvil.server.session.get("sales") or []
        if key not in seen:
            m["views"] = (m["views"] or 0) + 1
            getattr(anvil.server, "session")["sales"] = (seen + [key])[-50:]
    return C.ok(sale=d)


def public_sale(key, me=None, opts=None):
    moves = C.table("moves")
    m = moves.get(key=key) if moves is not None and isinstance(key, str) and 0 < len(key) <= 40 else None
    if m is None or m["owner"] is None or (m["owner"]["enabled"] is False and not m["is_demo"]):
        return None
    u = m["owner"]
    origin = Market.origin_for(opts, me)
    saved = Market.saved_keys(me)
    rows = [r for r in _items(m) if not r["hidden"]]
    order = {"active": 0, "reserved": 1, "sold": 2}
    rows = sorted([r for r in rows if r["status"] in order], key=lambda r: order[r["status"]])
    return {"key": m["key"], "title": m["title"], "note": m["note"] or "", "until": last_day(m), "over": over(m), "name": C.first_name(u),
            "seller": C.public_key(u), "area": u["spot_label"] or "", "mine": me is not None and u == me, "demo": bool(m["is_demo"]),
            "items": [Market.card(r, me, origin, saved) for r in rows], "left": len([r for r in rows if r["status"] == "active"]),
            "sold": len([r for r in rows if r["status"] == "sold"]), "slots": Slots.count_open(u), "link": link(m["key"]),
            "signals": Market.seller_dict(u)["signals"]}


# ---------------------------------------------------------------- the owner's side
def _owner_card(r, me):
    c = Market.card(r, me)
    held = Holds.chat_of(r)
    c.update(plan=Market.owner_plan(r), size=Market.size_of(r), chats=len(app_tables.chats.search(listing=r)),
             held=held["key"] if held is not None else None, held_name=C.first_name(held["buyer"]) if held is not None else None)
    return c


def _state(me):
    m = open_move(me)
    mine = [Holds.settle(r) for r in app_tables.listings.search(tables.order_by("created"), owner=me, status=q.any_of("active", "reserved"))]
    inside = [r for r in _items(m)] if m is not None else []
    outside = [r for r in mine if r is not None and r not in inside]
    sold = [r for r in inside if r["status"] == "sold"]
    unlocked = Lifetime.unlocked(me)
    used = Selling.sweep_used(me)
    return {"sale": None if m is None else {"key": m["key"], "title": m["title"], "note": m["note"] or "", "until": m["until"], "over": over(m),
                                            "views": m["views"] or 0, "link": link(m["key"])},
            "items": [_owner_card(r, me) for r in inside if r["status"] != "sold"], "outside": [Market.card(r, me) for r in outside],
            "sold": [Market.card(r, me) for r in sold], "earned": sum((r["price"] or 0) for r in sold if r["price_mode"] == "price"),
            "slots": Slots.my_slots()["slots"], "sweep": {"used": used, "free": Selling.FREE_SWEEP, "unlocked": unlocked}}


@anvil.server.callable(require_user=True)
def my_move():
    return _state(C.require_user())


@anvil.server.callable(require_user=True)
def save_move(title, until, note="", tz="", take_all=False):
    """Start my moving sale or change it. until = the last pick-up day (YYYY-MM-DD). take_all: put everything I sell in it."""
    me = C.require_adult()
    if C.table("moves") is None or not C.has_col("listings", "move"):
        return C.fail(C.NOT_YET)
    if not C.has_spot(me):
        return C.fail("Set where you sell from first.")
    tz = C.clean_tz(tz)
    last, today = C.parse_day(until), C.today_in(tz)
    if last is None or not today <= last <= today + dt.timedelta(days=MAX_DAYS):
        return C.fail("Pick your last pick-up day: today or later.")
    first = C.first_name(me)
    title = C.text(title, 60) or ("Moving sale" if first == C.NO_NAME else "%s's moving sale" % first)
    note = C.text(note, 400, multiline=True)
    if C.has_contact(title + " " + note):
        return C.fail("Everybody can read this page: leave out phone numbers, emails and links. People write to you here.")
    if C.rate_limited("move", 40, 3600):
        return C.fail("That's a lot of changes. Wait a little and try again.")
    _save(me, title, last.isoformat(), note, tz, take_all is True)
    return C.ok(**_state(me))


@tables.in_transaction
def _save(me, title, until, note, tz, take_all):
    m, now = open_move(me), C.now()
    if m is None:
        m = app_tables.moves.add_row(owner=me, key=C.token(10), title=title, note=note, until=until, tz=tz, status="open", views=0,
                                     created=now, updated=now, is_demo=False)
    else:
        m.update(title=title, note=note, until=until, tz=tz, updated=now)
    if take_all:
        for r in app_tables.listings.search(owner=me, status=q.any_of("active", "reserved")):
            r["move"] = m


@anvil.server.callable(require_user=True)
def move_items(keys, on=True):
    """Put my items in the sale, or take them out (they stay for sale by themselves)."""
    me = C.require_user()
    if open_move(me) is None:
        return C.fail("Start your moving sale first.")
    _put([k for k in keys if isinstance(k, str)][:200] if isinstance(keys, list) else [], me, on is not False)
    return C.ok(**_state(me))


@tables.in_transaction
def _put(keys, me, on):
    m = open_move(me)
    for k in keys:
        r = app_tables.listings.get(key=k)
        if r is not None and r["owner"] == me:
            r["move"] = m if on else None


@anvil.server.callable(require_user=True)
def end_move():
    """Close the page. The items stay for sale by themselves."""
    me = C.require_user()
    m = open_move(me)
    if m is not None:
        m.update(status="closed", updated=C.now())
    return C.ok(**_state(me))


@anvil.server.callable(require_user=True)
def plan_home(percent, then_free=False, tz=""):
    """The whole home in one tap (the one-time price): every priced thing in the sale comes down to `percent` of its
    price by the sale's last day. Things with a plan of their own, reserved things and free things stay as they are."""
    me = C.require_adult()
    if not Lifetime.unlocked(me):
        return dict(C.fail(Lifetime.LOCKED_MESSAGE), locked=True)
    m = open_move(me)
    if m is None or over(m):
        return C.fail("Set your last pick-up day first.")
    if percent not in (30, 40, 50, 60, 70):
        return C.fail("Pick how low prices may go.")
    n = _plan_home(me, percent, then_free is True, tz or m["tz"])
    if not n:
        return C.fail("Nothing to plan: things need a price over $1 and a last day after today.")
    return C.ok(planned=n, **_state(me))


@tables.in_transaction
def _plan_home(me, percent, then_free, tz):
    m, n = open_move(me), 0
    for r in app_tables.listings.search(move=m, status="active"):
        if Market.plan_of(r) is not None or r["price_mode"] != "price" or not r["price"]:
            continue
        plan, _ = Selling._make_plan(r, float(max(1, round(r["price"] * percent / 100.0))), m["until"], then_free, tz)
        if plan is not None:
            r["plan"] = plan
            n += 1
    return n
