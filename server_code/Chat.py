"""Chats between a buyer and a seller, one per item and buyer.

Only the two people in a chat can read it. Emails are never shared: people see each other's display names.
The chat page polls (poll_chat) every few seconds while it's open; the tab bar polls badges() for unread counts.
"""
import re

import anvil.server
from anvil.tables import TransactionConflict, app_tables
import anvil.tables as tables
import anvil.tables.query as q

from . import common as C
from . import Holds, Market

MAX_TEXT = 1000


def _role(c, me):
    if c["buyer"] == me:
        return "buying"
    if c["seller"] == me:
        return "selling"
    return None


def _chat(key, me):
    if not isinstance(key, str) or not key:
        return None, C.fail("That chat doesn't exist.")
    c = app_tables.chats.get(key=key)
    if c is None or _role(c, me) is None:
        return None, C.fail("That chat doesn't exist.")
    return c, None


def _kind(m):
    """"" for a person's message, "auto" for the still-available auto-answer (messages.kind is a 2026-11-20 column:
    read through a guard until the user accepts the schema change)."""
    try:
        return m["kind"] or ""
    except TransactionConflict:
        raise
    except Exception:
        return ""


def _msg(m, me):
    return {"id": m.get_id(), "text": m["text"], "at": C.iso(m["created"]), "mine": m["sender"] == me and m["sender"] is not None,
            "kind": _kind(m)}


AVAILABLE = re.compile(r"\b(still\s+)?(available|for sale|dispo(nible)?)\b", re.I)


def _ago(when):
    days = (C.now() - when).days if when else 0
    return "today" if days < 1 else "yesterday" if days < 2 else "%d days ago" % days


def _auto_answer(c, r, text):
    """A new chat that opens with "Is this still available?" gets an instant answer from the item's live status, so
    the buyer isn't left waiting and the seller doesn't have to type "yes" for the hundredth time."""
    if len(text) > 120 or not AVAILABLE.search(text):
        return
    first = C.first_name(r["owner"]) if r["owner"]["display_name"] else "the seller"
    if r["status"] == "reserved":
        answer = "Auto-answer: it's reserved for someone right now. Ask %s if you can be next in line." % first
    else:
        answer = ("Auto-answer: yes, it's still for sale (listed %s). Ask %s about a time to pick it up."
                  % (_ago(r["created"]), first))
    try:
        app_tables.messages.add_row(chat=c, sender=None, text=answer, created=C.now(), is_demo=False, kind="auto")
    except TransactionConflict:
        raise
    except Exception:
        pass  # the kind column isn't there yet: no auto-answer


def say(c, text):
    """A line from the app itself, unread for both people (an item went back on sale, a slot was booked)."""
    now = C.now()
    app_tables.messages.add_row(chat=c, sender=None, text=text, created=now, is_demo=bool(c["is_demo"]), **C.new_cols("messages", kind="auto"))
    c.update(last_at=now, last_text=text[:140], last_sender=None, buyer_unread=(c["buyer_unread"] or 0) + 1,
             seller_unread=(c["seller_unread"] or 0) + 1)


def _note_reply(c, me, now):
    """The first answer in a chat sets how long it took (minutes), for "usually replies within an hour"."""
    side, other = ("buyer", "seller") if c["buyer"] == me else ("seller", "buyer")
    name = side + "_reply"
    if not C.has_col("chats", name) or c[name] is not None:
        return
    first = None
    for m in app_tables.messages.search(tables.order_by("created"), chat=c):
        if m["sender"] == me:
            c[name] = -1   # they wrote first, or the chat is older than this column: nothing to measure
            return
        if first is None and m["sender"] == c[other] and m["sender"] is not None:
            first = m["created"]
    c[name] = round((now - first).total_seconds() / 60.0, 1) if first is not None else -1


def _add(c, me, text):
    now = C.now()
    _note_reply(c, me, now)
    m = app_tables.messages.add_row(chat=c, sender=me, text=text, created=now, is_demo=False)
    other = "seller_unread" if c["buyer"] == me else "buyer_unread"
    c.update(last_at=now, last_text=text[:140], last_sender=me, **{other: (c[other] or 0) + 1})
    return m


def _clean(text):
    text = C.text(text, MAX_TEXT, multiline=True)
    if not text:
        return None, C.fail("Write a message first.")
    if C.rate_limited("message", 60, 600):
        return None, C.fail("You're sending messages very fast. Wait a minute and try again.")
    return text, None


@anvil.server.callable(require_user=True)
def start_chat(listing_key, text):
    """Message the seller about an item (or add to the chat you already have about it)."""
    me = C.require_adult()
    r = Market.listing_by_key(listing_key)
    if not Market.can_see(r, me) or r["status"] == "sold":
        return C.fail("This item isn't available any more.")
    if r["owner"] == me:
        return C.fail("That's your own item.")
    if r["owner"]["enabled"] is False and not r["owner"]["is_demo"]:
        return C.fail("This seller isn't taking messages.")
    text, problem = _clean(text)
    if problem:
        return problem
    return C.ok(chat=_start(r["key"], me, text))


def chat_for(r, buyer):
    """The one chat about this item with this buyer, made if needed (call inside a transaction)."""
    c = app_tables.chats.get(listing=r, buyer=buyer)
    if c is not None:
        return c, False
    return app_tables.chats.add_row(key=C.token(12), listing=r, title=r["title"], buyer=buyer, seller=r["owner"],
                                    created=C.now(), buyer_unread=0, seller_unread=0, is_demo=False), True


@tables.in_transaction
def _start(listing_key, me, text):
    r = C.must(app_tables.listings.get(key=listing_key))
    c, new = chat_for(r, me)
    _add(c, me, text)
    if new:
        _auto_answer(c, r, text)
    return c["key"]


def _summary(c, me):
    r = c["listing"]
    role = _role(c, me)
    other = c["seller"] if role == "buying" else c["buyer"]
    keys = (r["photo_keys"] or []) if r is not None else []
    mode, price = Market.price_now(r) if r is not None else (None, None)
    held = Holds.chat_of(r) if r is not None else None
    return {"key": c["key"], "title": c["title"], "role": role, "other": C.name_of(other),
            "other_key": C.public_key(other) if other is not None else None,
            "cover": keys[0] if keys else None, "listing": r["key"] if r is not None else None,
            "status": r["status"] if r is not None else "gone", "price": price, "price_mode": mode,
            "held": "" if held is None else "you" if held == c else "other", "last_text": c["last_text"] or "",
            "last_mine": c["last_sender"] == me, "last_at": C.iso(c["last_at"] or c["created"]),
            "unread": (c["buyer_unread"] if role == "buying" else c["seller_unread"]) or 0,
            # the item's area (~1 km, like its map circle): where "Find a safe spot" looks around
            "spot": {"lat": round(r["lat"], 2), "lng": round(r["lng"], 2)} if r is not None and r["lat"] is not None else None}


@anvil.server.callable(require_user=True)
def list_chats():
    me = C.require_user()
    rows = list(app_tables.chats.search(q.any_of(buyer=me, seller=me)))
    rows.sort(key=lambda c: c["last_at"] or c["created"], reverse=True)
    return {"chats": [_summary(c, me) for c in rows[:200]]}


def _mark_read(c, me):
    col = "buyer_unread" if c["buyer"] == me else "seller_unread"
    if c[col]:
        c[col] = 0


@anvil.server.callable(require_user=True)
def get_chat(key):
    me = C.require_user()
    c, problem = _chat(key, me)
    if problem:
        return problem
    Holds.settle_chat(c)
    c = C.must(app_tables.chats.get(key=key))
    _mark_read(c, me)
    msgs = list(app_tables.messages.search(tables.order_by("created"), chat=c))[-300:]
    other = c["seller"] if c["buyer"] == me else c["buyer"]
    from . import Pickup
    return C.ok(chat=_summary(c, me), messages=[_msg(m, me) for m in msgs], signals=Pickup.signals(other) if other is not None else None,
                **_extras(c, me))


def _extras(c, me):
    """The cards above a chat: the pick-up plan, the offer, the times the seller put out (buyer only)."""
    from . import Offers, Pickup, Slots
    r = c["listing"]
    slots = []
    if r is not None and c["buyer"] == me and r["owner"] is not None and Holds.free_for(r, c):
        slots = Slots.open_times(r["owner"], me)
    return {"plan": Pickup.plan_dict(c, me), "offer": Offers.offer_dict(c, me), "slots": slots,
            "status": r["status"] if r is not None else "gone"}


@anvil.server.callable(require_user=True)
def send_message(key, text):
    me = C.require_adult()
    c, problem = _chat(key, me)
    if problem:
        return problem
    other = c["seller"] if c["buyer"] == me else c["buyer"]
    if other is None or (other["enabled"] is False and not other["is_demo"]):
        return C.fail("This person isn't taking messages.")
    text, problem = _clean(text)
    if problem:
        return problem
    return C.ok(message=_msg(add_line(c["key"], me, text), me))


@tables.in_transaction
def add_line(chat_key, me, text):
    """One message, with the unread count: two people writing at the same moment both count."""
    return _add(app_tables.chats.get(key=chat_key), me, text)


@anvil.server.callable(require_user=True)
def poll_chat(key, after=None):
    """Messages from `after` on (the time of the newest message the page has). Inclusive, because two messages
    can share a timestamp: the page drops the ones it already shows (by id)."""
    me = C.require_user()
    c, problem = _chat(key, me)
    if problem:
        return problem
    Holds.settle_chat(c)
    msgs = app_tables.messages.search(tables.order_by("created"), chat=c)
    if isinstance(after, str) and after:
        msgs = [m for m in msgs if C.iso(m["created"]) >= after]
    _mark_read(c, me)
    return C.ok(messages=[_msg(m, me) for m in list(msgs)[-100:]], **_extras(c, me))


@anvil.server.callable(require_user=True)
def badges():
    """Unread messages, for the tab bar."""
    me = C.require_user()
    n = sum((c["buyer_unread"] or 0) for c in app_tables.chats.search(buyer=me)) + \
        sum((c["seller_unread"] or 0) for c in app_tables.chats.search(seller=me))
    return {"unread": n}
