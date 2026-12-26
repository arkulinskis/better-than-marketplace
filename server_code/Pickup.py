"""Pickup plans inside a chat, and each member's pickup record (2026-11-20).

One side proposes a time and a public place; the other confirms (or suggests another). On the day either side can
say "On my way", "Running late" or "Can't make it" (each posts a normal chat line). From 15 minutes before the time,
each side marks how it went once: "met" or "noshow". A member's record = the pickups the OTHER side marked, and how
many of those they showed up to ("Showed up to 7 of 7 pickups" on their seller page and items).

A booked slot (Slots.py) is a confirmed plan that also keeps the item for the buyer (Holds.py). Friend links: either side
can send somebody they trust a page with the time, the place and their own first name (friend_link, meet_page).

Table `meetups` is new: every read goes through a guard so the live app keeps working until the user accepts the
schema change (no plan shown, no record).
"""
import datetime as dt

import anvil.server
from anvil.tables import app_tables
import anvil.tables as tables

from . import common as C
from . import Chat, Holds

MARK_EARLY = dt.timedelta(minutes=15)   # marking opens this long before the agreed time
MAX_AHEAD = dt.timedelta(days=30)
ACTIONS = {
    "confirm": "✓ Confirmed. See you then!",
    "on_way": "On my way!",
    "late": "Running about 10 minutes late, sorry!",
    "cancel": "Sorry, I can't make it. Let's find another time.",
}


def open_plan(c):
    """The chat's newest plan that isn't cancelled (or None). Raises if the table doesn't exist yet."""
    for m in app_tables.meetups.search(tables.order_by("created", ascending=False), chat=c):
        if m["status"] != "cancelled":
            return m
    return None


def _side(c, me):
    return "buyer" if c["buyer"] == me else "seller"


def plan_dict(c, me):
    """The plan card for one person in the chat, or None (no plan, or the table isn't there yet)."""
    try:
        m = open_plan(c)
    except AttributeError:  # no meetups table yet
        return None
    if m is None:
        return None
    side = _side(c, me)
    other = "seller" if side == "buyer" else "buyer"
    mine_mark, their_mark = m[side + "_mark"] or "", m[other + "_mark"] or ""
    can_mark = m["status"] == "confirmed" and not mine_mark and m["at"] is not None and C.now() >= m["at"] - MARK_EARLY
    return {"id": m.get_id(), "at": C.iso(m["at"]), "place": m["place"] or "", "lat": m["place_lat"], "lng": m["place_lng"],
            "status": m["status"], "mine": m["proposer"] == me, "my_mark": mine_mark, "their_mark": their_mark,
            "can_mark": can_mark, "stamp": C.iso(m["updated"] or m["created"]), "friend": _friend_token(c, me)}


def record(u):
    """{met, total}: of the pickups the other side marked, how many this person showed up to."""
    met = total = 0
    try:
        for side, other in (("seller", "buyer_mark"), ("buyer", "seller_mark")):
            for m in app_tables.meetups.search(**{side: u}):
                if m[other] in ("met", "noshow"):
                    total += 1
                    met += m[other] == "met"
    except AttributeError:  # no meetups table yet: no record (a real DB error now raises instead of showing 0 of 0)
        return {"met": 0, "total": 0}
    return {"met": met, "total": total}


ENOUGH = 3   # pick-ups or answers before a number says anything about a person


def signals(u):
    """What a neighbour can know about somebody without stars: pick-ups they showed up to and how fast they usually
    answer, each only once there are ENOUGH of them. Neither = "new", which is all it means."""
    rec = record(u)
    out: dict = {"met": rec["met"] if rec["total"] >= ENOUGH else None, "total": rec["total"] if rec["total"] >= ENOUGH else None,
                 "reply": None, "new": True}
    if C.has_col("chats", "seller_reply") and C.has_col("chats", "buyer_reply"):
        mins = [c["seller_reply"] for c in app_tables.chats.search(seller=u)] + [c["buyer_reply"] for c in app_tables.chats.search(buyer=u)]
        mins = sorted(m for m in mins if m is not None and m >= 0)
        if len(mins) >= ENOUGH:
            mid = mins[len(mins) // 2]
            out["reply"] = ("within an hour" if mid <= 60 else "within a few hours" if mid <= 300 else
                            "within a day" if mid <= 1440 else "within a few days")
    out["new"] = out["met"] is None and out["reply"] is None
    return out


def _chat_for(key, me):
    c, problem = Chat._chat(key, me)
    if problem:
        return None, problem
    r = c["listing"]
    if (r is None or r["status"] == "sold") and not Holds.held_by(c):   # (a bundle can outlive the chat's own item)
        return None, C.fail("This item isn't for sale any more.")
    other = c["seller"] if c["buyer"] == me else c["buyer"]
    if other is None or (other["enabled"] is False and not other["is_demo"]):
        return None, C.fail("This person isn't taking messages.")
    return c, None


def _when(at_iso):
    try:
        at = dt.datetime.fromisoformat(str(at_iso or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    if at.tzinfo is None:
        return None
    now = C.now()
    if at < now - dt.timedelta(minutes=10) or at > now + MAX_AHEAD:
        return None
    return at


def _reply(c, me, m=None):
    return C.ok(plan=plan_dict(c, me), message=Chat._msg(m, me) if m is not None else None)


@anvil.server.callable(require_user=True)
def propose_pickup(chat_key, at_iso, place, lat=None, lng=None, label=""):
    """Suggest a time (ISO, from the browser's clock) and a public place. `label` is the time as the proposer's
    browser writes it ("Sat 21 Nov, 2:00 pm"), used in the chat line."""
    me = C.require_adult()
    c, problem = _chat_for(chat_key, me)
    if problem:
        return problem
    at = _when(at_iso)
    if at is None:
        return C.fail("Pick a time in the next 30 days.")
    place = C.text(place, 120)
    if not place:
        return C.fail("Say where to meet: a public place is best.")
    if C.rate_limited("pickup", 30, 3600):
        return C.fail("That's a lot of plans. Wait a little and try again.")
    if C.table("meetups") is None:
        return C.fail("Pickup plans aren't switched on yet. Agree on a time in the chat for now.")
    m = _propose(c["key"], me, at, place, C.coord(lat, 90), C.coord(lng, 180), C.text(label, 60) or "the time in the plan")
    return _reply(app_tables.chats.get(key=chat_key), me, m)


@tables.in_transaction
def _propose(chat_key, me, at, place, lat, lng, when):
    c = C.must(app_tables.chats.get(key=chat_key))
    old = open_plan(c)
    if old is not None and not old["buyer_mark"] and not old["seller_mark"]:
        old.update(status="cancelled", updated=C.now())
    now = C.now()
    app_tables.meetups.add_row(chat=c, buyer=c["buyer"], seller=c["seller"], proposer=me, at=at, place=place,
                               place_lat=lat, place_lng=lng, status="proposed",
                               buyer_mark="", seller_mark="", created=now, updated=now, is_demo=False)
    return Chat._add(c, me, "Pickup plan: %s at %s. Does that work for you?" % (when, place))


@anvil.server.callable(require_user=True)
def answer_pickup(chat_key, action):
    """confirm (the other side's proposal) | on_way | late (a confirmed plan) | cancel (either side)."""
    me = C.require_adult()
    if action not in ACTIONS:
        return C.fail("That doesn't work here.")
    c, problem = _chat_for(chat_key, me)
    if problem:
        return problem
    if C.table("meetups") is None:
        return C.fail("There's no pickup plan to answer. Plan one first.")
    if C.rate_limited("pickup", 30, 3600):
        return C.fail("That's a lot of updates. Wait a little and try again.")
    msg, error = _answer(chat_key, me, action)
    if error:
        return C.fail(error)
    return _reply(app_tables.chats.get(key=chat_key), me, msg)


@tables.in_transaction
def _answer(chat_key, me, action):
    c = C.must(app_tables.chats.get(key=chat_key))
    m = open_plan(c)
    if m is None or m[_side(c, me) + "_mark"]:
        return None, "There's no pickup plan to answer. Plan one first."
    if action == "confirm" and (m["status"] != "proposed" or m["proposer"] == me):
        return None, "Only the other person can confirm this plan."
    if action in ("on_way", "late") and m["status"] != "confirmed":
        return None, "Confirm the plan first."
    text = ACTIONS[action]
    kept = Holds.held_by(c)
    if action == "cancel" and m["status"] == "proposed" and m["proposer"] == me:
        text = "I took back my pickup plan. Let's find another time."
    if action == "confirm":
        m.update(status="confirmed", updated=C.now())
        for r in kept:
            Holds.hold(r, c, m["at"] + Holds.GRACE)
        _free_slots(c, keep=m["at"])
    elif action == "late":
        for r in kept:
            Holds.hold(r, c, max(m["at"], C.now()) + Holds.LATE)
    elif action == "cancel":
        was = m["status"]
        m.update(status="cancelled", updated=C.now())
        if was == "confirmed":
            _free_slots(c)
            from . import Offers
            if Offers.accepted(c) is not None:   # the deal stands, they need another time
                for r in kept:
                    Holds.hold(r, c, C.now() + Holds.DEAL)
            elif kept:
                Holds.release(c)
                text += " (%s for sale again.)" % (Holds.names(kept) + (" is" if len(kept) == 1 else " are"))
    return Chat._add(c, me, text), None


def _free_slots(c, keep=None):
    """Times this chat had booked go back to the seller's list (all of them, or all but the one that starts at `keep`)."""
    slots = C.table("slots")
    if slots is None:
        return
    for s in slots.search(taken=c):
        if s["start"] > C.now() and s["start"] != keep:
            s["taken"] = None


@anvil.server.callable(require_user=True)
def mark_pickup(chat_key, met):
    """How it went, once per side, from 15 minutes before the time: met=True ("We met") or False ("They didn't show")."""
    me = C.require_user()
    c, problem = Chat._chat(chat_key, me)
    if problem:
        return problem
    if C.table("meetups") is None:
        return C.fail("There's no confirmed pickup to mark.")
    error = _mark(chat_key, me, met is True)
    return C.fail(error) if error else _reply(app_tables.chats.get(key=chat_key), me)


@tables.in_transaction
def _mark(chat_key, me, met):
    c = C.must(app_tables.chats.get(key=chat_key))
    m = open_plan(c)
    if m is None or m["status"] != "confirmed":
        return "There's no confirmed pickup to mark."
    col = _side(c, me) + "_mark"
    if m[col]:
        return "You already said how it went."
    if m["at"] is None or C.now() < m["at"] - MARK_EARLY:
        return "You can say how it went once it's time to meet."
    m.update(**{col: "met" if met else "noshow", "updated": C.now()})
    if met:
        for r in Holds.held_by(c):
            Holds.hold(r, c, None)   # they met: the item stays reserved until the seller marks it sold
    elif not m["buyer_mark"] == "met" and not m["seller_mark"] == "met":
        Holds.release(c, "The pick-up didn't happen, so %s can go to somebody else now.")
    return None


# ---------------------------------------------------------------- a page for a friend
FRIEND_ENDS = dt.timedelta(hours=3)   # after the meeting


def _friend_row(c, me):
    links = C.table("friend_links")
    return links.get(chat=c, user=me, ended=False) if links is not None else None


def _friend_token(c, me):
    row = _friend_row(c, me)
    return row["token"] if row is not None else None


@anvil.server.callable(require_user=True)
def friend_link(chat_key, on=True):
    """A link to the time, the place and my first name, for somebody I trust. on=False switches it off for good."""
    me = C.require_adult()
    c, problem = Chat._chat(chat_key, me)
    if problem:
        return problem
    if C.table("friend_links") is None:
        return C.fail(C.NOT_YET)
    if not on:
        _friend_off(c["key"], me)
        return C.ok(token=None)
    m = open_plan(c)
    if m is None or m["status"] != "confirmed" or C.now() > m["at"] + FRIEND_ENDS:
        return C.fail("Agree on a time and a place first, then you can share it.")
    return C.ok(token=_friend_on(c["key"], me))


@tables.in_transaction
def _friend_on(chat_key, me):
    c = C.must(app_tables.chats.get(key=chat_key))
    row = _friend_row(c, me)
    if row is None:
        row = app_tables.friend_links.add_row(token=C.token(22), chat=c, user=me, created=C.now(), ended=False)
    return row["token"]


@tables.in_transaction
def _friend_off(chat_key, me):
    for row in app_tables.friend_links.search(chat=app_tables.chats.get(key=chat_key), user=me, ended=False):
        row["ended"] = True


@anvil.server.callable
def meet_page(token):
    """What a friend sees: the first name of the person who sent the link, the time and the place. Nothing about the
    item, the chat or the other person. Over three hours after the meeting."""
    links = C.table("friend_links")
    row = links.get(token=token) if links is not None and isinstance(token, str) and 10 < len(token) < 40 else None
    if row is None or row["ended"] or row["chat"] is None or row["user"] is None or row["user"]["enabled"] is False:
        return C.fail("This link has ended.")
    m = open_plan(row["chat"])
    if m is None or m["status"] != "confirmed":
        return C.ok(state="off", name=C.first_name(row["user"]))
    if C.now() > m["at"] + FRIEND_ENDS:
        return C.fail("This link has ended.")
    return C.ok(state="on", name=C.first_name(row["user"]), at=C.iso(m["at"]), place=m["place"] or "", lat=m["place_lat"], lng=m["place_lng"],
                ends=C.iso(m["at"] + FRIEND_ENDS))


def delete_for_chats(chats):
    """Before chats are deleted (demo removal): their plans go too."""
    try:
        for c in chats:
            for m in app_tables.meetups.search(chat=c):
                m.delete()
    except AttributeError:  # no meetups table yet: nothing to delete
        pass
    for name in ("offers", "friend_links"):
        t = C.table(name)
        if t is not None:
            for c in chats:
                for x in t.search(chat=c):
                    x.delete()
