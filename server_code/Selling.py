"""Selling: photos, posting, editing, reserved / sold, bumping, deleting, and "my stuff".

The phone does the heavy lifting: it shrinks each photo (a full JPEG and a small thumbnail) and uploads it
the moment it's taken (upload_photo), while the seller types the name. create_listing then attaches the
uploaded photos. Photos nobody attached are cleaned up after a day.
Photos are served by the /photo endpoint (Photos.py) under their random key.
"""
import base64
import datetime as dt
import re

import anvil
import anvil.server
from anvil.tables import app_tables
import anvil.tables as tables
import anvil.tables.query as q

from . import common as C
from . import Holds, Lifetime, Market

MAX_PHOTOS = 8
MAX_FULL = 3 * 1024 * 1024
MAX_THUMB = 600 * 1024
MAX_PENDING = 16
MAX_LIVE = 150
FREE_SWEEP = 12       # things one member can post from room sweeps before the one-time price
SWEEP_HOUR = 120      # items and photos per hour while somebody empties a home (40 and 80 otherwise)
MAX_PRICE = 1000000
STATUSES = ("active", "reserved", "sold")


def _image(data_url, limit):
    """data:image/...;base64,... -> BlobMedia, only real JPEG / PNG / WebP pictures."""
    if not isinstance(data_url, str) or not data_url.startswith("data:image/") or ";base64," not in data_url:
        return None
    if len(data_url) > limit * 4 // 3 + 200:
        return None
    try:
        raw = base64.b64decode(data_url.split(",", 1)[1], validate=False)
    except Exception:
        return None
    if raw[:3] == b"\xff\xd8\xff":
        kind = "image/jpeg"
    elif raw[:8] == b"\x89PNG\r\n\x1a\n":
        kind = "image/png"
    elif raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        kind = "image/webp"
    else:
        return None
    if len(raw) > limit:
        return None
    return anvil.BlobMedia(kind, raw, name="photo." + kind.split("/")[1])


def _cleanup_pending(me):
    old = C.now() - dt.timedelta(days=1)
    for p in app_tables.photos.search(owner=me, listing=None):
        if p["created"] < old:
            p.delete()


@anvil.server.callable(require_user=True)
def upload_photo(full, thumb):
    """One photo, straight after it's taken. Returns its key; create_listing / update_listing attach it."""
    me = C.require_adult()
    if C.rate_limited("photo", 160, 3600):
        return C.fail("That's a lot of photos in one hour. Please take a short break.")
    img, th = _image(full, MAX_FULL), _image(thumb, MAX_THUMB)
    if img is None or th is None:
        return C.fail("That picture didn't work. Try another photo (JPEG or PNG).")
    _cleanup_pending(me)
    if len(app_tables.photos.search(owner=me, listing=None)) >= MAX_PENDING:
        return C.fail("Post the item you're working on first, then add more photos.")
    p = app_tables.photos.add_row(owner=me, listing=None, key=C.token(24), image=img, thumb=th, created=C.now(), is_demo=False)
    return C.ok(key=p["key"])


def _fields(title, price_mode, price, note):
    title = C.text(title, 80)
    if len(title) < 2:
        return None, C.fail("Give it a name, like \"Blue armchair\".")
    if price_mode not in Market.PRICE_MODES:
        price_mode = "price" if price not in (None, "") else "offer"
    if price_mode == "price":
        try:
            price = float(price)
        except (TypeError, ValueError):
            return None, C.fail("Type a price, or choose Free or Make an offer.")
        if price != price or price < 0 or price > MAX_PRICE:
            return None, C.fail("That price doesn't look right.")
        price = round(price, 2)
        if price == 0:
            price_mode, price = "free", None
    else:
        price = None
    return {"title": title, "price_mode": price_mode, "price": price, "note": C.text(note, 1000, multiline=True)}, None


def _photos_for(me, keys, listing=None):
    """The photo rows for these keys, in order: the seller's own, unattached or already on this listing."""
    if not isinstance(keys, list) or not keys:
        return None, C.fail("Add at least one photo.")
    if len(keys) > MAX_PHOTOS:
        return None, C.fail("Up to %d photos per item." % MAX_PHOTOS)
    rows = []
    for k in keys:
        p = app_tables.photos.get(key=k) if isinstance(k, str) and k else None
        if p is None or p["owner"] != me or (p["listing"] is not None and p["listing"] != listing):
            return None, C.fail("One of the photos is missing. Take it again?")
        if p not in rows:
            rows.append(p)
    return rows, None


@anvil.server.callable(require_user=True)
def create_listing(title, price_mode, price, note, photo_keys, extra=None):
    """extra (all optional): size {w, h, d} in cm, move: True (put it in my moving sale), via: "sweep"."""
    me = C.require_adult()
    extra = extra if isinstance(extra, dict) else {}
    if not C.has_spot(me):
        return C.fail("Set where you sell from first.")
    fields, problem = _fields(title, price_mode, price, note)
    if problem:
        return problem
    photos, problem = _photos_for(me, photo_keys)
    if problem:
        return problem
    sweep = extra.get("via") == "sweep"
    if sweep and sweep_used(me) >= FREE_SWEEP and not Lifetime.unlocked(me):
        return dict(C.fail("You've posted %d things from room sweeps, which is the free part. Snapping them one by one stays free." % FREE_SWEEP),
                    locked=True)
    if C.rate_limited("sweep_listing", SWEEP_HOUR, 3600) if sweep else C.rate_limited("listing", 40, 3600):
        return C.fail("That's a lot of items in one hour. Please take a break and post the rest later.")
    if len(app_tables.listings.search(owner=me, status=q.any_of("active", "reserved"))) >= MAX_LIVE:
        return C.fail("You have %d items for sale. Mark some as sold first." % MAX_LIVE)
    from . import Moves
    size, problem = _size(extra.get("size"))
    if problem:
        return problem
    now = C.now()
    r = app_tables.listings.add_row(owner=me, key=C.token(10), status="active", area=me["spot_label"], lat=me["spot_lat"],
                                    lng=me["spot_lng"], photo_keys=[p["key"] for p in photos], created=now, bumped=now,
                                    views=0, hidden=False, is_demo=False,
                                    **C.new_cols("listings", size=size, via="sweep" if sweep else None,
                                                 move=Moves.open_move(me) if extra.get("move") is True else None), **fields)
    for p in photos:
        p["listing"] = r
    return C.ok(key=r["key"], posted=len(app_tables.listings.search(owner=me)))


def sweep_used(me):
    return len(app_tables.listings.search(owner=me, via="sweep")) if C.has_col("listings", "via") else 0


def _size(value):
    """{w, h, d} in cm (all three, 1 to 1000) or None."""
    if not isinstance(value, dict) or not any(value.get(k) for k in ("w", "h", "d")):
        return None, None
    out = {}
    for k in ("w", "h", "d"):
        v = value.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not 1 <= v <= 1000:
            return None, C.fail("Give all three measurements, between 1 and 1000 cm, or none.")
        out[k] = round(float(v), 1)
    return out, None


def sell(r):
    """Mark as sold. The price it had that day stays on it; the plan and any reservation end."""
    mode, price = Market.price_now(r)
    r.update(price_mode=mode, price=price, status="sold", sold_at=C.now(),
             **C.new_cols("listings", plan=None, held_chat=None, held_until=None))


def _own(key):
    me = C.require_user()
    r = Market.listing_by_key(key)
    if r is None or r["status"] not in STATUSES:
        return me, None, C.fail("That item doesn't exist any more.")
    if r["owner"] != me:
        return me, None, C.fail("That's not your item.")
    return me, r, None


@anvil.server.callable(require_user=True)
def get_for_edit(key):
    me, r, problem = _own(key)
    if problem:
        return problem
    mode, price = Market.price_now(r)
    return C.ok(item={"key": r["key"], "title": r["title"], "price": price, "price_mode": mode, "plan": Market.owner_plan(r),
                      "size": Market.size_of(r),
                      "note": r["note"] or "", "photo_keys": r["photo_keys"] or [], "status": r["status"]})


@anvil.server.callable(require_user=True)
def update_listing(key, title, price_mode, price, note, photo_keys, extra=None):
    """extra: size {w, h, d} in cm (left out = unchanged). A new price ends the item's price plan, the same one keeps it."""
    me, r, problem = _own(key)
    if problem:
        return problem
    fields, problem = _fields(title, price_mode, price, note)
    if problem:
        return problem
    photos, problem = _photos_for(me, photo_keys, r)
    if problem:
        return problem
    extra = extra if isinstance(extra, dict) else {}
    size, problem = _size(extra.get("size"))
    if problem:
        return problem
    plan = Market.plan_of(r)
    if plan is not None:
        today = C.today_in(plan.get("tz"))   # (yesterday's price too: the form may have been open over midnight)
        if (fields["price_mode"], fields["price"]) in [Market.plan_price(plan, today - dt.timedelta(days=n)) for n in (0, 1)]:
            fields.pop("price_mode"), fields.pop("price")
        else:
            fields.update(C.new_cols("listings", plan=None))
    if "size" in extra:
        fields.update(C.new_cols("listings", size=size))
    keep = {p["key"] for p in photos}
    for p in app_tables.photos.search(listing=r):
        if p["key"] not in keep:
            p.delete()
    for p in photos:
        p["listing"] = r
    r.update(photo_keys=[p["key"] for p in photos], **fields)
    for c in app_tables.chats.search(listing=r):
        c["title"] = fields["title"]
    return C.ok(key=r["key"])


@anvil.server.callable(require_user=True)
def set_listing_status(key, status):
    me, r, problem = _own(key)
    if problem:
        return problem
    if status not in STATUSES:
        return C.fail("Unknown status.")
    _set_status(key, status)
    return C.ok(status=status)


@tables.in_transaction
def _set_status(key, status):
    r = C.must(app_tables.listings.get(key=key))
    c = Holds.chat_of(r)
    if status == "sold":
        sell(r)
        return
    if status == "active":
        Holds.clear(r)
        if c is not None:   # it was kept for somebody: they should hear it from us, not find out at the door
            from . import Chat
            Chat.say(c, "The seller put “%s” back on sale, so it isn't kept for %s any more." % (r["title"], C.first_name(c["buyer"])))
        return
    r.update(status=status, sold_at=None)


@anvil.server.callable(require_user=True)
def bump_listing(key):
    """Back to the top of the feed, once a day."""
    me, r, problem = _own(key)
    if problem:
        return problem
    if r["status"] not in Market.LIVE:
        return C.fail("Only items for sale can be bumped.")
    wait = Market._bump_wait(r)
    if wait:
        return C.fail("You can bump this again in %d hour%s." % (wait, "" if wait == 1 else "s"))
    r["bumped"] = C.now()
    return C.ok()


MAX_PLAN_DAYS = 120


def _make_plan(r, floor, until, then_free, tz):
    """A checked price plan that starts today at the price of today, or a message."""
    mode, price = Market.price_now(r)
    if mode != "price" or not price:
        return None, "Give it a price first, then it can come down by itself."
    tz = C.clean_tz(tz)
    today, last = C.today_in(tz), C.parse_day(until)
    if last is None or not today < last <= today + dt.timedelta(days=MAX_PLAN_DAYS):
        return None, "Pick a last day after today (up to %d days ahead)." % MAX_PLAN_DAYS
    if isinstance(floor, bool) or not isinstance(floor, (int, float)) or floor != floor or not 1 <= floor < price:
        return None, "The lowest price has to be between $1 and the price of today."
    return {"start": price, "floor": round(float(floor), 2), "from": today.isoformat(), "until": last.isoformat(), "tz": tz,
            "free": then_free is True}, None


@anvil.server.callable(require_user=True)
def set_price_plan(key, floor=None, until=None, then_free=False, tz=""):
    """The price comes down a little every midnight (the seller's clock) from today's price to `floor` on the last day;
    after it the item is free if then_free. No floor = stop the plan and keep today's price."""
    me, r, problem = _own(key)
    if problem:
        return problem
    if not C.has_col("listings", "plan"):
        return C.fail(C.NOT_YET)
    if r["status"] == "sold":
        return C.fail("This one is sold.")
    error = _set_plan(key, floor, until, then_free, tz)
    if error:
        return C.fail(error)
    r = C.must(app_tables.listings.get(key=key))
    return C.ok(plan=Market.owner_plan(r), item=Market.card(r, me))


@tables.in_transaction
def _set_plan(key, floor, until, then_free, tz):
    r = C.must(app_tables.listings.get(key=key))
    if floor is None:
        mode, price = Market.price_now(r)
        r.update(plan=None, price_mode=mode, price=price)
        return None
    plan, error = _make_plan(r, floor, until, then_free, tz)
    if plan is not None:
        r.update(plan=plan, price=plan["start"])
    return error


@anvil.server.callable(require_user=True)
def give_away(keys):
    """Make these things free (whatever is still mine and unsold)."""
    me = C.require_user()
    n = _give([k for k in keys if isinstance(k, str)][:MAX_LIVE] if isinstance(keys, list) else [], me)
    return C.ok(n=n)


@tables.in_transaction
def _give(keys, me):
    n = 0
    for k in dict.fromkeys(keys):
        r = app_tables.listings.get(key=k)
        if r is not None and r["owner"] == me and r["status"] in Market.LIVE:
            r.update(price_mode="free", price=None, **C.new_cols("listings", plan=None))
            n += 1
    return n


def delete_listing_row(r):
    """Delete a listing with its photos, saves and reports. Chats stay (with the item's name) but lose the link."""
    for c in app_tables.chats.search(listing=r):
        c["listing"] = None
    for t in (app_tables.photos, app_tables.saves, app_tables.reports):
        for x in t.search(listing=r):
            x.delete()
    r.delete()


@anvil.server.callable(require_user=True)
def delete_listing(key):
    me = C.require_user()
    r = Market.listing_by_key(key)
    if r is None:
        return C.ok()
    if r["owner"] != me and not C.is_admin(me):
        return C.fail("That's not your item.")
    delete_listing_row(r)
    return C.ok()


HINT_RADIUS_KM = 25
HINT_SOLD_DAYS = 180
HINT_SCAN = 3000
HINT_SKIP = {"the", "and", "for", "with", "set", "new", "used", "old", "small", "big", "large", "good", "great", "nice",
             "like", "very", "some", "from", "size", "pair", "box", "lot", "bundle", "item", "les", "des", "une", "pour", "avec"}


def _words(text):
    out = set()
    for w in re.findall(r"[^\W\d_]{3,}", (text or "").lower()):
        if w not in HINT_SKIP:
            out.add(w[:-1] if len(w) > 4 and w.endswith("s") else w)
    return out


def _nice(n):
    """A price people would actually write: whole dollars under $20, fives under $100, tens above."""
    if n < 20:
        return float(max(1, round(n)))
    if n < 100:
        return float(5 * round(n / 5.0))
    return float(10 * round(n / 10.0))


def _spread(prices):
    if not prices:
        return None
    prices = sorted(prices)
    mid = len(prices) // 2
    median = prices[mid] if len(prices) % 2 else (prices[mid - 1] + prices[mid]) / 2.0
    return {"n": len(prices), "low": prices[0], "high": prices[-1], "median": median}


def _similar(asked, me):
    """For each set of words: (sold spread, asking spread, suggested price) from things like it near me. One look
    through the table however many are asked."""
    spot = (me["spot_lat"], me["spot_lng"]) if C.has_spot(me) else None
    since = C.now() - dt.timedelta(days=HINT_SOLD_DAYS)
    sold, live = [[] for _ in asked], [[] for _ in asked]
    for i, r in enumerate(app_tables.listings.search(price_mode="price", hidden=False)):
        if i >= HINT_SCAN:
            break
        if r["price"] is None or r["owner"] == me:
            continue
        have = _words(r["title"])
        hits = [n for n, words in enumerate(asked) if words & have]
        if not hits or (spot and r["lat"] is not None and C.km_between(spot[0], spot[1], r["lat"], r["lng"]) > HINT_RADIUS_KM):
            continue
        mode, price = Market.price_now(r)
        if mode != "price":
            continue
        kind = sold if r["status"] == "sold" and r["sold_at"] and r["sold_at"] >= since else live if r["status"] in Market.LIVE else None
        if kind is None:
            continue
        for n in hits:
            kind[n].append(price)
    out = []
    for n in range(len(asked)):
        s, l = _spread(sold[n]), _spread(live[n])
        middle = None
        if s:
            middle = s["median"]
        elif l:
            middle = l["median"] * 0.9
        out.append((s, l, None if middle is None else _nice(middle)))
    return out


@anvil.server.callable(require_user=True)
def price_hints(titles):
    """A price idea for each of up to 40 names at once (room sweep drafts), None where nothing like it is around."""
    me = C.require_user()
    if not isinstance(titles, list) or C.rate_limited("price_hint", 60, 600):
        return C.ok(suggest=[])
    return C.ok(suggest=[x[2] for x in _similar([_words(C.text(t, 80)) for t in titles[:40]], me)])


@anvil.server.callable(require_user=True)
def price_hint(title):
    """What similar things sold for (last 180 days) and cost now within 25 km of my selling spot, from this app's own
    listings: a shared word in the name is "similar". Suggests the median sold price (or a bit under the asking ones)."""
    me = C.require_user()
    words = _words(C.text(title, 80))
    if not words:
        return C.ok(found=False)
    if C.rate_limited("price_hint", 60, 600):
        return C.ok(found=False)
    s, l, suggest = _similar([words], me)[0]
    from . import Wants
    return C.ok(found=bool(s or l), sold=s, live=l, suggest=suggest, wants=Wants.looking_for(title, me))


@anvil.server.callable(require_user=True)
def my_listings():
    """Everything I sell, by status, with how it's doing."""
    me = C.require_user()
    rows = app_tables.listings.search(tables.order_by("bumped", ascending=False), owner=me)
    out = {"active": [], "reserved": [], "sold": []}
    for r in rows:
        if r["status"] not in out:
            continue
        r = Holds.settle(r)
        c = Market.card(r, me)
        held = Holds.chat_of(r)
        c.update(plan=Market.owner_plan(r), held=held["key"] if held is not None else None,
                 held_name=C.first_name(held["buyer"]) if held is not None else None)
        c.update(views=r["views"] or 0, chats=len(app_tables.chats.search(listing=r)), can_bump=Market._bump_wait(r) == 0,
                 hidden_reason=r["hidden_reason"] if r["hidden"] else None)
        out[r["status"]].append(c)
    out["sold"].sort(key=lambda c: c["sold_at"] or "", reverse=True)
    from . import Moves
    return {"lists": out, "spot": {"label": me["spot_label"]} if C.has_spot(me) else None, "sale": Moves.brief(me),
            "saved": len(app_tables.saves.search(user=me))}
