"""One offer for one or more things of one seller ("the desk and the chair for $40"), accepted or refused as a whole.

An offer lives in the chat about its first item. Accepted: every item is kept for the buyer (Holds.py) at the agreed
amount, whatever a price plan does afterwards. If something went to somebody else meanwhile, it is taken out, the
amount shrinks in proportion and the buyer has to say yes to the rest first: nobody is held to a deal they didn't see.

status: open -> accepted -> done (sold) or ended (hold ran out, called off) · declined · withdrawn · changed (the buyer
must confirm) · gone (nothing left)
"""
import anvil.server
import anvil.tables as tables
from anvil.tables import app_tables

from . import common as C
from . import Chat, Holds, Market, Selling

MAX_ITEMS = 20


def _money(n):
    return "$%d" % n if n == int(n) else "$%.2f" % n


def _latest(c):
    offers = C.table("offers")
    if offers is None:
        return None
    for o in offers.search(tables.order_by("created", ascending=False), chat=c):
        return o
    return None


def accepted(c):
    offers = C.table("offers")
    if offers is None or c is None:
        return None
    for o in offers.search(chat=c, status="accepted"):
        return o
    return None


def offer_dict(c, me):
    """The offer card in a chat. Only the seller hears that an offer is under their lowest price."""
    o = _latest(c)
    if o is None or o["status"] == "withdrawn":
        return None
    seller = c["seller"] == me
    items, total, lowest, planned = [], 0.0, 0.0, False
    for x in o["items"] or []:
        r = app_tables.listings.get(key=x["key"])
        mode, price = Market.price_now(r) if r is not None else (None, None)
        keys = (r["photo_keys"] or []) if r is not None else []
        items.append({"key": x["key"], "title": x["title"], "cover": keys[0] if keys else None, "price": price, "price_mode": mode,
                      "gone": r is None or r["status"] == "sold" or not Holds.free_for(r, c)})
        total += price or 0
        p = Market.plan_of(r) if r is not None else None
        planned = planned or p is not None
        lowest += p["floor"] if p is not None else (price or 0)
    out = {"key": o["key"], "status": o["status"], "amount": o["amount"], "mine": o["buyer"] == me, "items": items, "total": total}
    if seller:
        out["below"] = lowest if planned and o["status"] == "open" and o["amount"] < lowest else None
    held = Holds.held_by(c)
    out["until"] = C.iso(C.col(held[0], "held_until")) if held and o["status"] == "accepted" else None
    return out


def _reply(chat_key, me, m=None):
    c = C.must(app_tables.chats.get(key=chat_key))
    return C.ok(chat=chat_key, offer=offer_dict(c, me), message=Chat._msg(m, me) if m is not None else None,
                status=c["listing"]["status"] if c["listing"] is not None else "gone")


@anvil.server.callable(require_user=True)
def make_offer(listing_keys, amount):
    """Offer one amount for these things. They must all be one person's, and all still there."""
    me = C.require_adult()
    if C.table("offers") is None:
        return C.fail(C.NOT_YET)
    keys = []
    for k in listing_keys if isinstance(listing_keys, list) else []:
        if isinstance(k, str) and k not in keys:
            keys.append(k)
    if not keys:
        return C.fail("Pick at least one thing.")
    if len(keys) > MAX_ITEMS:
        return C.fail("Up to %d things in one offer." % MAX_ITEMS)
    if isinstance(amount, bool) or not isinstance(amount, (int, float)) or amount != amount or not 0 <= amount <= Selling.MAX_PRICE:
        return C.fail("Type what you'd pay for everything together.")
    rows = [Holds.settle(Market.listing_by_key(k)) for k in keys]
    if any(not Market.can_see(r, me) for r in rows):
        return C.fail("One of these isn't available any more. Pick again.")
    seller = rows[0]["owner"]
    if any(r["owner"] != seller for r in rows):
        return C.fail("One offer goes to one seller.")
    if seller == me:
        return C.fail("Those are your own things.")
    if seller["enabled"] is False and not seller["is_demo"]:
        return C.fail("This seller isn't taking messages.")
    if C.rate_limited("offer", 20, 3600):
        return C.fail("That's a lot of offers in one hour. Give people time to answer.")
    chat, message, error = _make(keys, me, round(float(amount), 2))
    return C.fail(error) if error else _reply(chat, me, message)


@tables.in_transaction
def _make(keys, me, amount):
    found = [app_tables.listings.get(key=k) for k in keys]
    if None in found:
        return None, None, "One of these isn't available any more. Pick again."
    rows = [C.must(r) for r in found]
    c = None
    for r in rows:
        c = c or app_tables.chats.get(listing=r, buyer=me)
    gone = [r for r in rows if not Holds.free_for(r, c)]
    if gone:
        return None, None, "%s %s gone already. Take it out and send the rest." % (Holds.names(gone), "is" if len(gone) == 1 else "are")
    if c is None:
        c, _ = Chat.chat_for(rows[0], me)
    if accepted(c) is not None:
        return None, None, "You already have a deal with this seller in this chat. Pick those up first."
    for o in app_tables.offers.search(chat=c):
        if o["status"] in ("open", "changed"):
            o.update(status="withdrawn", updated=C.now())
    now = C.now()
    app_tables.offers.add_row(key=C.token(14), chat=c, buyer=me, seller=rows[0]["owner"], amount=amount, status="open", created=now, updated=now,
                              items=[{"key": r["key"], "title": r["title"], "price": Market.price_now(r)[1] or 0} for r in rows], is_demo=False)
    text = "I'd like to take %s, if they're free." if amount == 0 else "My offer: " + _money(amount) + " for %s."
    return c["key"], Chat._add(c, me, text % Holds.names(rows)), None


SELLER = ("accept", "decline", "sold")
BUYER = ("withdraw", "confirm")


@anvil.server.callable(require_user=True)
def answer_offer(offer_key, action):
    """accept | decline | sold (the seller) · withdraw | confirm a changed offer (the buyer) · cancel an agreed deal (either)."""
    me = C.require_adult()
    o = C.table("offers").get(key=offer_key) if C.table("offers") is not None and isinstance(offer_key, str) else None
    if o is None or me not in (o["buyer"], o["seller"]) or o["chat"] is None:
        return C.fail("That offer doesn't exist any more.")
    if action not in SELLER + BUYER + ("cancel",) or (action in SELLER and o["seller"] != me) or (action in BUYER and o["buyer"] != me):
        return C.fail("That doesn't work here.")
    if C.rate_limited("answer_offer", 60, 3600):
        return C.fail("That's a lot of answers. Wait a little and try again.")
    chat_key = o["chat"]["key"]
    m, error = _answer(offer_key, me, action)
    return C.fail(error) if error else _reply(chat_key, me, m)


@tables.in_transaction
def _answer(offer_key, me, action):
    o = C.must(app_tables.offers.get(key=offer_key))
    c, now = o["chat"], C.now()
    want = {"accept": ("open",), "decline": ("open", "changed"), "withdraw": ("open", "changed"), "confirm": ("changed",),
            "cancel": ("accepted",), "sold": ("accepted",)}[action]
    if o["status"] not in want:
        return None, "This offer has been answered already."
    titles = [x["title"] for x in o["items"]]
    if action == "decline":
        o.update(status="declined", updated=now)
        return Chat._add(c, me, "Thanks, but I'll pass on %s." % _money(o["amount"])), None
    if action == "withdraw":
        o.update(status="withdrawn", updated=now)
        return Chat._add(c, me, "I took back my offer."), None
    if action == "confirm":
        o.update(status="open", updated=now)
        return Chat._add(c, me, "%s for %s works for me." % (_money(o["amount"]), Holds.names(titles))), None
    if action == "cancel":
        plan = None
        from . import Pickup
        if C.table("meetups") is not None:
            plan = Pickup.open_plan(c)
        if plan is not None and not plan["buyer_mark"] and not plan["seller_mark"]:
            plan.update(status="cancelled", updated=now)
        Pickup._free_slots(c)
        Holds.release(c)
        o.update(status="ended", updated=now)
        return Chat._add(c, me, "Sorry, the deal is off for me."), None
    if action == "sold":
        for r in Holds.held_by(c):
            Selling.sell(r)
        o.update(status="done", updated=now)
        return Chat._add(c, me, "Sold for %s. Enjoy!" % _money(o["amount"])), None
    # accept: only what is really still there
    left, gone = [], []
    for x in o["items"]:
        r = app_tables.listings.get(key=x["key"])
        (left if r is not None and not r["hidden"] and Holds.free_for(r, c) else gone).append((x, r))
    if not left:
        o.update(status="gone", updated=now)
        Chat.say(c, "Everything in this offer went to somebody else meanwhile.")
        return None, None
    if gone:
        whole, rest = sum(x["price"] for x in o["items"]), sum(x["price"] for x, _ in left)
        amount = float(int(o["amount"] * rest / whole + 0.5)) if whole else o["amount"]
        o.update(status="changed", amount=amount, items=[x for x, _ in left], updated=now)
        out = Holds.names([x["title"] for x, _ in gone])
        Chat.say(c, "%s %s gone meanwhile, so the offer is now %s for %s. %s, is that still OK for you?" % (
            out, "is" if len(gone) == 1 else "are", _money(amount), Holds.names([x["title"] for x, _ in left]), C.first_name(o["buyer"])))
        return None, None
    o.update(status="accepted", updated=now)
    from . import Pickup
    plan = Pickup.open_plan(c) if C.table("meetups") is not None else None
    until = plan["at"] + Holds.GRACE if plan is not None and plan["status"] == "confirmed" and plan["at"] > now else now + Holds.DEAL
    for _, r in left:
        Holds.hold(r, c, until)
    return Chat._add(c, me, "Deal: %s for %s. Let's agree on a pick-up time." % (_money(o["amount"]), Holds.names(titles))), None
