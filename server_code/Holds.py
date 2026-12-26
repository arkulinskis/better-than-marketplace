"""Items that are kept for one buyer: after a booked pick-up time or an accepted offer.

listings.held_chat  the chat the item is kept for
listings.held_until when it goes back on sale by itself (None = never: they met)

Nothing runs in the background. Whoever looks at an item next (feed, item, chat, sale page) settles it: a hold whose
time has passed is released there, once, and both people get a line in their chat. A reservation the seller made by
hand has no held_chat and never ends by itself.
"""
import datetime as dt

import anvil.tables as tables
from anvil.tables import app_tables

from . import common as C

GRACE = dt.timedelta(minutes=60)        # after a booked time, before the item goes back on sale
LATE = dt.timedelta(minutes=120)        # the same when somebody said "Running late"
DEAL = dt.timedelta(hours=48)           # after an accepted offer, until a pick-up time is agreed


def chat_of(r):
    return C.col(r, "held_chat") if r["status"] == "reserved" else None


def due(r):
    until = C.col(r, "held_until")
    return r["status"] == "reserved" and until is not None and until < C.now() and C.col(r, "held_chat") is not None


def free_for(r, c):
    """Can this chat still have the item? For sale, or already kept for this very chat."""
    return r["status"] == "active" or (c is not None and r["status"] == "reserved" and chat_of(r) == c)


def held_by(c):
    if c is None or not C.has_col("listings", "held_chat"):
        return []
    return [r for r in app_tables.listings.search(held_chat=c) if r["status"] == "reserved"]


def hold(r, c, until):
    r.update(status="reserved", sold_at=None, **C.new_cols("listings", held_chat=c, held_until=until))


def clear(r, status="active"):
    r.update(status=status, **C.new_cols("listings", held_chat=None, held_until=None))


def names(rows):
    """'"Desk"', '"Desk" and "Lamp"', '"Desk", "Lamp" and 3 more' (rows or titles)."""
    t = ["\u201c%s\u201d" % (x if isinstance(x, str) else x["title"]) for x in rows]
    if len(t) > 4:
        t = t[:3] + ["%d more" % (len(t) - 3)]
    return t[0] if len(t) == 1 else ", ".join(t[:-1]) + " and " + t[-1] if t else ""


def release(c, text=None):
    """Everything kept for this chat goes back on sale (call inside a transaction). Returns the released rows."""
    rows = held_by(c)
    for r in rows:
        clear(r)
    offers = C.table("offers")
    if offers is not None:
        for o in offers.search(chat=c, status="accepted"):
            o.update(status="ended", updated=C.now())
    if rows and text:
        from . import Chat
        Chat.say(c, text % names(rows))
    return rows


@tables.in_transaction
def _settle(key):
    r = app_tables.listings.get(key=key)
    if r is None or not due(r):
        return
    c = C.col(r, "held_chat")
    from . import Pickup
    plan = Pickup.open_plan(c)
    if plan is not None and plan["status"] == "confirmed":
        text = ("The pick-up time has passed and nobody said that it happened, so %s is for sale again. "
                "Did you meet? Then the seller can mark it as sold.")
    else:
        text = "Two days went by without a pick-up time, so %s is for sale again. Still interested? Pick a time."
    if len(held_by(c)) > 1:
        text = text.replace(" is for sale", " are for sale").replace("mark it", "mark them")
    release(c, text)


def settle(r):
    """The row as it really is now: a hold that ran out is released first."""
    if r is None or not due(r):
        return r
    key = r["key"]
    _settle(key)
    return app_tables.listings.get(key=key)


def settle_chat(c):
    """The same for everything kept for one chat (a bundle can hold more than the item the chat is about)."""
    for r in held_by(c):
        if due(r):
            _settle(r["key"])   # releases them all
            return
