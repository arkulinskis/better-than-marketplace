"""Wanted posts: what neighbours are looking for. Everybody can read them; a seller sees the ones that match while
typing the name of what they sell (Selling.price_hint) and can answer with their item, which opens a normal chat.

The same rules as for things for sale: 18+, reports, three reports hide it, no phone numbers or links in public.
"""
import datetime as dt

import anvil.server
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables

from . import common as C
from . import Chat, DemoData, Holds, Market

DAYS = 30
MAX_OPEN = 10
NEAR_KM = 25
SAME = [{"sofa", "couch", "loveseat", "divan", "sectional"}, {"bike", "bicycle", "velo", "v\u00e9lo"}, {"tv", "television", "monitor", "screen"},
        {"dresser", "commode", "drawer"}, {"fridge", "refrigerator", "frigo"}, {"desk", "bureau"}, {"lamp", "light", "lampe"},
        {"bookshelf", "bookcase", "shelf", "shelve", "shelving"}, {"stroller", "pram", "poussette"}, {"rug", "carpet", "tapis"},
        {"armchair", "chair", "chaise", "recliner"}, {"mattress", "matela"}, {"crib", "cot"}, {"plant", "monstera"}, {"book", "novel"}]


def _words(text):
    from . import Selling
    words = Selling._words(text)
    if " tv " in " %s " % (text or "").lower():
        words.add("tv")
    for group in SAME:
        if words & group:
            words = words | group
    return words


def _live():
    wants = C.table("wants")
    if wants is None:
        return []
    return [w for w in wants.search(status="open", hidden=False, until=q.greater_than(C.now()))
            if w["owner"] is not None and (w["owner"]["enabled"] is not False or w["is_demo"])]


def _dict(w, me, origin):
    d = None
    if origin is not None and w["lat"] is not None:
        d = round(C.km_between(origin["lat"], origin["lng"], w["lat"], w["lng"]), 1)
    return {"key": w["key"], "title": w["title"], "note": w["note"] or "", "max_price": w["max_price"], "name": C.first_name(w["owner"]),
            "area": w["area"] or "", "dist": d, "posted": C.iso(w["created"]), "mine": me is not None and w["owner"] == me,
            "demo": bool(w["is_demo"]), "days_left": max(0, round((w["until"] - C.now()).total_seconds() / 86400))}


def looking_for(title, me):
    """Neighbours near me who want something like this, for the seller who types its name. The closest three."""
    words = _words(title)
    if not words:
        return []
    origin = Market.origin_for(None, me)
    found = [_dict(w, me, origin) for w in _live() if w["owner"] != me and _words(w["title"]) & words]
    found = [w for w in found if w["dist"] is None or w["dist"] <= NEAR_KM]
    return sorted(found, key=lambda w: w["dist"] if w["dist"] is not None else 99)[:3]


@anvil.server.callable
def list_wants(opts=None):
    """What neighbours look for, closest first. opts: lat, lng, label, q (words)."""
    DemoData.ensure_loaded()
    me = C.me()
    opts = opts if isinstance(opts, dict) else {}
    origin = Market.origin_for(opts, me)
    words = [w for w in C.text(opts.get("q"), 80).lower().split(" ") if w]
    out = [_dict(w, me, origin) for w in _live() if all(x in ((w["title"] or "") + " " + (w["note"] or "")).lower() for x in words)]
    out.sort(key=lambda w: w["posted"], reverse=True)
    if origin is not None:
        out.sort(key=lambda w: w["dist"] if w["dist"] is not None else 9e9)
    mine = [w for w in out if w["mine"]]
    return {"wants": [w for w in out if not w["mine"]][:80], "mine": mine, "origin": {"label": origin["label"]} if origin else None}


@anvil.server.callable(require_user=True)
def post_want(title, max_price=None, note=""):
    me = C.require_adult()
    if C.table("wants") is None:
        return C.fail(C.NOT_YET)
    if not C.has_spot(me):
        return C.fail("Set your area first, so neighbours know how far away you are.")
    title, note = C.text(title, 60), C.text(note, 300, multiline=True)
    if len(title) < 2:
        return C.fail("Say what you're looking for, like \"small desk\".")
    if C.has_contact(title + " " + note):
        return C.fail("Everybody can read this: leave out phone numbers, emails and links. People answer you here.")
    if max_price not in (None, ""):
        if isinstance(max_price, bool) or not isinstance(max_price, (int, float)) or max_price != max_price or not 0 <= max_price <= 100000:
            return C.fail("That amount doesn't look right.")
    else:
        max_price = None
    if C.rate_limited("want", 10, 3600):
        return C.fail("That's a lot of posts in one hour. Please try again later.")
    if not _post(me, title, max_price, note):
        return C.fail("You can look for %d things at once. Close one first." % MAX_OPEN)
    return C.ok()


@tables.in_transaction
def _post(me, title, max_price, note):
    now = C.now()
    if len([w for w in app_tables.wants.search(owner=me, status="open") if w["until"] > now]) >= MAX_OPEN:
        return False
    app_tables.wants.add_row(owner=me, key=C.token(10), title=title, note=note, max_price=max_price, area=me["spot_label"], lat=me["spot_lat"],
                             lng=me["spot_lng"], status="open", created=now, until=now + dt.timedelta(days=DAYS), hidden=False, is_demo=False)
    return True


def _want(key):
    wants = C.table("wants")
    return wants.get(key=key) if wants is not None and isinstance(key, str) and key else None


@anvil.server.callable(require_user=True)
def close_want(key):
    """Found it (or not looking any more). Admins can take any post down."""
    me = C.require_user()
    w = _want(key)
    if w is not None:
        if w["owner"] != me and not C.is_admin(me):
            return C.fail("That's not your post.")
        w["status"] = "closed"
    return C.ok()


@anvil.server.callable(require_user=True)
def answer_want(key, listing_key):
    """ "I have one": the seller answers with one of their items; it becomes a normal chat about that item."""
    me = C.require_adult()
    w = _want(key)
    if w is None or w["status"] != "open" or w["hidden"] or w["until"] < C.now():
        return C.fail("They aren't looking for this any more.")
    if w["owner"] == me:
        return C.fail("That's your own post.")
    if w["owner"]["enabled"] is False and not w["is_demo"]:
        return C.fail("This person isn't taking messages.")
    r = Holds.settle(Market.listing_by_key(listing_key))
    if r is None or r["owner"] != me or r["status"] != "active" or r["hidden"]:
        return C.fail("Pick something you have for sale.")
    if C.rate_limited("answer_want", 20, 3600):
        return C.fail("That's a lot of answers in one hour. Please try again later.")
    return C.ok(chat=_answer(w["key"], r["key"], me))


@tables.in_transaction
def _answer(key, listing_key, me):
    w, r = C.must(app_tables.wants.get(key=key)), C.must(app_tables.listings.get(key=listing_key))
    c, new = Chat.chat_for(r, w["owner"])
    if new:
        mode, price = Market.price_now(r)
        cost = "it's free" if mode == "free" else "make me an offer" if mode == "offer" else "it's $%g" % price
        Chat._add(c, me, "Hi! You're looking for \u201c%s\u201d. I have this one: \u201c%s\u201d, %s." % (w["title"], r["title"], cost))
    return c["key"]


@anvil.server.callable(require_user=True)
def report_want(key, reason, details=""):
    me = C.require_user()
    w = _want(key)
    if w is None or w["hidden"]:
        return C.fail("This post isn't there any more.")
    if w["owner"] == me:
        return C.fail("That's your own post.")
    if reason not in Market.REPORT_REASONS:
        return C.fail("Pick a reason.")
    if not C.has_col("reports", "want"):
        return C.fail(C.NOT_YET)
    if C.rate_limited("report", 10, 3600):
        return C.fail("You've sent a lot of reports this hour. Please try again later.")
    if app_tables.reports.get(want=w, reporter=me, status="open"):
        return C.ok(already=True)
    app_tables.reports.add_row(want=w, listing=None, reporter=me, reason=reason, details=C.text(details, 600, multiline=True), status="open",
                               created=C.now(), is_demo=False)
    if len({x["reporter"].get_id() for x in app_tables.reports.search(want=w, status="open") if x["reporter"]}) >= Market.AUTO_HIDE_REPORTS:
        w.update(hidden=True, hidden_reason="Hidden while we look at reports from other members.")
    return C.ok()
