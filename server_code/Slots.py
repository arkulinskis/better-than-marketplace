"""Pick-up slots: times a seller puts out once, for everything they sell. A buyer takes one with a tap: that is a
confirmed pick-up plan (Pickup.py) and the item is kept for them (Holds.py). One time, one buyer.

Buyers see the times. The place comes with the booking, so a seller who meets at home doesn't tell everybody.
"""
import datetime as dt

import anvil.server
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables

from . import common as C
from . import Chat, Holds, Market, Pickup

MAX_OPEN = 40        # times a seller can have out at once
MAX_AHEAD = dt.timedelta(days=60)
NOTICE = dt.timedelta(minutes=30)   # a time closes this long before it starts
MAX_BOOKED = 5       # pick-ups a buyer can have booked at once, so nobody blocks a whole street's calendar
GONE = "Somebody just took that time. Pick another one."


def _open(seller):
    slots = C.table("slots")
    if slots is None or seller is None:
        return []
    return list(slots.search(tables.order_by("start"), owner=seller, taken=None, start=q.greater_than(C.now() + NOTICE)))


def open_times(seller, me):
    """The seller's free times, for signed-in people: when, never where."""
    if me is None or me == seller:
        return []
    return [{"id": s.get_id(), "start": C.iso(s["start"]), "minutes": s["minutes"] or 30} for s in _open(seller)[:24]]


def count_open(seller):
    return len(_open(seller))


def _mine(s):
    c = s["taken"]
    out = {"id": s.get_id(), "start": C.iso(s["start"]), "minutes": s["minutes"] or 30, "place": s["place"] or "", "chat": None, "buyer": None, "things": []}
    if c is not None:
        kept = Holds.held_by(c)
        out.update(chat=c["key"], buyer=C.first_name(c["buyer"]), things=[r["title"] for r in kept] or [c["title"]])
        from . import Offers
        deal = Offers.accepted(c)
        out["agreed"] = deal["amount"] if deal is not None else None
        prices = [Market.price_now(r) for r in kept]
        out["total"] = sum((p or 0) for mode, p in prices if mode == "price") if kept and all(m != "offer" for m, _ in prices) else None
    return out


@anvil.server.callable(require_user=True)
def my_slots():
    """The seller's own times from today on, with who comes for what."""
    me = C.require_user()
    slots = C.table("slots")
    if slots is None:
        return {"slots": []}
    since = C.now() - dt.timedelta(hours=12)
    return {"slots": [_mine(s) for s in slots.search(tables.order_by("start"), owner=me, start=q.greater_than(since))]}


@anvil.server.callable(require_user=True)
def add_slots(starts, minutes, place, lat=None, lng=None):
    """Put out times (ISO, from the seller's own clock), all at one place."""
    me = C.require_adult()
    if C.table("slots") is None:
        return C.fail(C.NOT_YET)
    place = C.text(place, 120)
    if not place:
        return C.fail("Say where to meet: a public place is best.")
    minutes = minutes if minutes in (15, 30, 60) else 30
    times = []
    for v in starts if isinstance(starts, list) else []:
        try:
            at = dt.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        except ValueError:
            continue
        if at.tzinfo is not None and C.now() < at < C.now() + MAX_AHEAD:
            times.append(at)
    if not times:
        return C.fail("Pick at least one time that is still to come.")
    if C.rate_limited("slots", 20, 3600):
        return C.fail("That's a lot of changes. Wait a little and try again.")
    n = _add(me, sorted(set(times)), minutes, place, C.coord(lat, 90), C.coord(lng, 180))
    if n is None:
        return C.fail("You can have %d open times at once. Remove a few first." % MAX_OPEN)
    return C.ok(added=n, **my_slots())


@tables.in_transaction
def _add(me, times, minutes, place, lat, lng):
    have = {s["start"] for s in app_tables.slots.search(owner=me, start=q.greater_than(C.now()))}
    new = [t for t in times if t not in have]
    if len(_open(me)) + len(new) > MAX_OPEN:
        return None
    for t in new:
        app_tables.slots.add_row(owner=me, start=t, minutes=minutes, place=place, place_lat=lat, place_lng=lng, taken=None,
                                 created=C.now(), is_demo=False)
    return len(new)


@anvil.server.callable(require_user=True)
def delete_slot(slot_id):
    me = C.require_user()
    if C.table("slots") is None:
        return C.fail(C.NOT_YET)
    if _delete(slot_id, me) is False:
        return C.fail("Somebody booked that time. Tell them in the chat if you can't make it.")
    return C.ok(**my_slots())


@tables.in_transaction
def _delete(slot_id, me):
    s = C.row_by_id(app_tables.slots, slot_id)
    if s is None or s["owner"] != me:
        return True
    if s["taken"] is not None and s["start"] > C.now():
        return False
    s.delete()
    return True


@anvil.server.callable(require_user=True)
def book_slot(listing_key, slot_id, label=""):
    """Take one of the seller's times for an item. `label` is the time as this browser writes it, for the chat line."""
    me = C.require_adult()
    if C.table("slots") is None:
        return C.fail(C.NOT_YET)
    r = Holds.settle(Market.listing_by_key(listing_key))
    if not Market.can_see(r, me) or r["status"] == "sold":
        return C.fail("This item isn't available any more.")
    if r["owner"] == me:
        return C.fail("That's your own item.")
    if r["owner"]["enabled"] is False and not r["owner"]["is_demo"]:
        return C.fail("This seller isn't taking messages.")
    if C.rate_limited("pickup", 30, 3600):
        return C.fail("That's a lot of plans. Wait a little and try again.")
    chat, error = _book(listing_key, slot_id, me, C.text(label, 60) or "the time in the plan")
    return C.fail(error) if error else C.ok(chat=chat)


@tables.in_transaction
def _book(listing_key, slot_id, me, when):
    r = C.must(app_tables.listings.get(key=listing_key))
    s = C.row_by_id(app_tables.slots, slot_id)
    if s is None or s["owner"] != r["owner"] or s["taken"] is not None or s["start"] < C.now():
        return None, GONE
    c = app_tables.chats.get(listing=r, buyer=me)
    if not Holds.free_for(r, c):
        return None, "Somebody was faster: this item is reserved now."
    coming = [m for m in app_tables.meetups.search(buyer=me, status="confirmed") if m["at"] > C.now() and (c is None or m["chat"] != c)]
    if len(coming) >= MAX_BOOKED:
        return None, "You have %d pick-ups booked already. Pick those up first, or cancel one." % len(coming)
    if c is None:
        c, _ = Chat.chat_for(r, me)
    old = Pickup.open_plan(c)
    if old is not None and not old["buyer_mark"] and not old["seller_mark"]:
        old.update(status="cancelled", updated=C.now())
    Pickup._free_slots(c)
    now = C.now()
    s["taken"] = c
    app_tables.meetups.add_row(chat=c, buyer=me, seller=r["owner"], proposer=me, at=s["start"], place=s["place"], place_lat=s["place_lat"],
                               place_lng=s["place_lng"], status="confirmed", buyer_mark="", seller_mark="", created=now, updated=now, is_demo=False)
    until = s["start"] + Holds.GRACE
    kept = Holds.held_by(c)
    for x in kept if r in kept else kept + [r]:
        Holds.hold(x, c, until)
    Chat._add(c, me, "I booked your pick-up time: %s. The place is in the plan above." % when)
    return c["key"], None
