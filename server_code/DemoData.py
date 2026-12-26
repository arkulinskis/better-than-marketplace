"""Demo content, so the app never looks empty. Loaded automatically the first time anyone opens the app
(ensure_loaded), removed or reloaded from Admin -> Demo data. Removing it is remembered: it doesn't come back.

Demo sellers have is_demo=True and @example.com emails; they can't sign in (no password). Every demo row
is flagged is_demo=True, so remove() deletes exactly what load() added (plus real people's chats with demo
sellers, and their saves / reports of demo items, which would otherwise point at nothing).
The listings' pictures are drawn (DemoArt.py), around Montréal neighbourhoods.
"""
import datetime as dt

import anvil
import anvil.tables as tables
from anvil.tables import TransactionConflict, app_tables

from . import common as C
from . import DemoArt

# name, email, area, lat, lng
DEMO_USERS = [
    ("Maya Chen", "maya.demo@example.com", "Mile End", 45.5246, -73.5996),
    ("Théo Martin", "theo.demo@example.com", "Plateau-Mont-Royal", 45.5223, -73.5795),
    ("Inès Ozola", "ines.demo@example.com", "Verdun", 45.4592, -73.5689),
    ("Sam Okafor", "sam.demo@example.com", "Rosemont", 45.5436, -73.5778),
    ("Léa Tremblay", "lea.demo@example.com", "Villeray", 45.5441, -73.6232),
    ("Jonah Weiss", "jonah.demo@example.com", "Outremont", 45.5168, -73.6071),
    ("Priya Nair", "priya.demo@example.com", "Notre-Dame-de-Grâce", 45.4727, -73.6198),
    ("Lucas Moreau", "lucas.demo@example.com", "Saint-Henri", 45.4788, -73.5852),
]
# seller, title, art, price_mode, price, note, hours ago, status, photos
DEMO_LISTINGS = [
    (0, "Yellow velvet armchair", "armchair", "price", 85, "Super comfy, a tiny mark on the left arm. You carry it down (2nd floor, no elevator).", 2, "active", 3),
    (1, "Road bike, 54 cm", "bike", "price", 220, "Shifts smoothly, new tubes in September. Helmet included if you want it.", 5, "active", 3),
    (2, "Monstera in terracotta pot", "plant", "price", 30, "Big and happy, just too big for my window.", 1, "active", 2),
    (3, "Acoustic guitar", "guitar", "offer", None, "Plays fine, needs new strings. Make me an offer!", 9, "active", 2),
    (4, "Film camera (35 mm)", "camera", "price", 140, "Tested with a roll last month, photos came out great.", 26, "active", 3),
    (5, "Box of paperbacks", "books", "free", None, "About 30 novels, mostly mysteries. Take the whole box.", 3, "active", 2),
    (6, "White sneakers, size 9", "sneakers", "price", 25, "Worn twice. Wrong size for me.", 30, "active", 2),
    (7, "Teal teapot", "teapot", "price", 12, "", 4, "active", 1),
    (0, "Record player", "turntable", "price", 95, "Belt drive, built-in preamp. Two records thrown in.", 48, "active", 3),
    (1, "Floor lamp", "lamp", "price", 20, "Warm light, bulb included.", 7, "active", 2),
    (2, "Round brass mirror", "mirror", "price", 45, "60 cm across.", 52, "reserved", 2),
    (3, "Skateboard", "skateboard", "price", 35, "Good for cruising around the park.", 12, "active", 2),
    (4, "Small wooden desk", "desk", "price", 60, "Fits in a corner, one drawer. Easy to take apart.", 70, "active", 2),
    (5, "Moka pot (6 cups)", "mokapot", "price", 15, "", 20, "active", 1),
    (6, "Wooden stool", "stool", "free", None, "Sturdy. Free to whoever comes first.", 6, "active", 2),
    (7, "Retro toaster", "toaster", "price", 18, "Two slots, still toasts evenly.", 33, "active", 2),
    (0, "Over-ear headphones", "headphones", "price", 40, "Wired, great sound, comes with the case.", 15, "active", 2),
    (1, "Blue backpack", "backpack", "price", 22, "Laptop sleeve inside.", 90, "active", 2),
    (2, "Set of three vases", "vases", "offer", None, "Handmade, sold together.", 40, "active", 3),
    (3, "Winter boots, size 8", "boots", "price", 50, "Warm to -30. One season of use.", 11, "active", 2),
    (4, "Bookshelf", "shelf", "price", 55, "Three shelves, 90 cm tall.", 60, "reserved", 2),
    (5, "Board game night bundle", "boardgame", "price", 28, "Three games, all pieces there.", 8, "active", 2),
    (6, "Coral kettle", "kettle", "price", 14, "Stovetop, whistles loudly.", 100, "active", 1),
    (7, "Road bike (older)", "bike", "price", 120, "Steel frame, a few scratches, rides great.", 200, "sold", 2),
    (0, "Velvet armchair (green)", "armchair", "price", 70, "", 300, "sold", 1),
    (0, "Writing desk", "desk", "price", 75, "Solid pine, one drawer. The legs come off in two minutes.", 10, "active", 2),
    (0, "Tall shelf", "shelf", "price", 40, "Holds a lot of cookbooks.", 13, "active", 2),
    (0, "Reading lamp", "lamp", "price", 25, "", 14, "active", 1),
    (0, "Kitchen stool", "stool", "free", None, "Wobbles a little.", 16, "active", 1),
    (5, "Houseplant cuttings", "plant", "free", None, "Pothos and spider plant cuttings, bring a jar.", 240, "sold", 1),
]
DEMO_SIZES = {"Yellow velvet armchair": (78, 92, 84), "Writing desk": (120, 74, 60), "Tall shelf": (80, 190, 30), "Small wooden desk": (100, 75, 55),
              "Bookshelf": (80, 90, 28), "Road bike, 54 cm": (170, 100, 45), "Round brass mirror": (60, 60, 4)}
# Maya is moving: her things on one page, two of them getting cheaper every day (title: (start, floor))
DEMO_MOVE = (0, "Maya's moving sale", "Leaving for Halifax. Everything has to find a new home. Second floor, I help carry.",
             ["Yellow velvet armchair", "Record player", "Over-ear headphones", "Writing desk", "Tall shelf", "Reading lamp", "Kitchen stool"])
DEMO_SALE = "mayamoving"   # the address of the demo moving sale stays the same: #sale/mayamoving
DEMO_PLANS = {"Writing desk": (110, 45), "Tall shelf": (60, 20)}
# who, title, most they'd pay, note
DEMO_WANTS = [(1, "Small bookshelf", 40, "Under 80 cm wide, it goes beside a door."), (4, "Kids bike, 16 inch", 60, ""),
              (6, "Desk lamp", 20, "Warm light if possible."), (3, "Moving boxes", 0, "Any size, I pick up tonight."), (2, "Office chair", 50, "")]
# Finished pickups per demo seller (their "Showed up to n of n pickups"); (seller, no-shows) gets that many misses.
DEMO_PICKUPS = [5, 3, 7, 2, 4, 6, 1, 3]
DEMO_NOSHOWS = {3: 1}
# Tables that hold demo rows (each has an is_demo column). Children before parents.
DEMO_TABLES = ["messages", "chats", "reports", "saves", "photos", "listings"]
NEW_TABLES = ["meetups", "moves", "slots", "wants"]  # may not exist until the user accepts the schema change


def state():
    s = C.get_setting("demo", "never")  # "never" | "loading:<time>" | "loaded" | "removed"
    return "loading" if str(s).startswith("loading") else s


def ensure_loaded():
    """Call from the app's main data callables: loads the demo once, unless an admin removed it."""
    s = str(C.get_setting("demo", "never"))
    if s in ("loaded", "removed"):
        return
    if _claim():
        load()


@tables.in_transaction
def _claim():
    """One visitor loads the demo, however many arrive at once (a load that died is taken over after two minutes)."""
    s = str(C.get_setting("demo", "never"))
    if s.startswith("loading:"):
        if (C.now() - dt.datetime.fromisoformat(s.split(":", 1)[1])).total_seconds() < 120:
            return False
    elif s != "never":
        return False
    C.set_setting("demo", "loading:" + C.now().isoformat())
    return True


def _photo(owner, art, variant, created):
    img = anvil.BlobMedia("image/svg+xml", DemoArt.svg(art, variant).encode("utf-8"), name=art + ".svg")
    return app_tables.photos.add_row(owner=owner, listing=None, key=C.token(24), image=img, thumb=img,
                                     created=created, is_demo=True)


def load():
    remove(remember=False)
    users = []
    for i, (name, email, area, lat, lng) in enumerate(DEMO_USERS):
        u = app_tables.users.get(email=email) or app_tables.users.add_row(email=email, enabled=False)
        u.update(display_name=name, is_demo=True, signed_up=C.now() - dt.timedelta(days=40 + 37 * i),
                 adult_confirmed_at=C.now(), spot_label=area, spot_lat=lat, spot_lng=lng)
        C.public_key(u)
        users.append(u)
    for who, title, art, mode, price, note, hours, status, n in DEMO_LISTINGS:
        u = users[who]
        when = C.now() - dt.timedelta(hours=hours)
        photos = [_photo(u, art, v, when) for v in range(n)]
        r = app_tables.listings.add_row(owner=u, key=C.token(10), title=title, price=float(price) if price is not None else None,
                                        price_mode=mode, note=note, status=status, area=u["spot_label"], lat=u["spot_lat"],
                                        lng=u["spot_lng"], photo_keys=[p["key"] for p in photos], created=when, bumped=when,
                                        sold_at=when + dt.timedelta(hours=20) if status == "sold" else None,
                                        views=7 + (hours * 3) % 41, hidden=False, is_demo=True)
        for p in photos:
            p["listing"] = r
    _pickups(users)
    _moving(users)
    C.set_setting("demo", "loaded")
    return counts()


def _moving(users):
    """Maya's moving sale with pick-up times, measurements on furniture, and a few wanted posts."""
    now = C.now()
    if C.has_col("listings", "size"):
        for title, (w, h, d) in DEMO_SIZES.items():
            for r in app_tables.listings.search(title=title, is_demo=True):
                r["size"] = {"w": w, "h": h, "d": d}
    who, title, note, things = DEMO_MOVE
    if C.table("moves") is not None and C.has_col("listings", "plan"):
        today = C.today_in(C.HOME_TZ)
        m = app_tables.moves.add_row(owner=users[who], key=DEMO_SALE, title=title, note=note, until=(today + dt.timedelta(days=8)).isoformat(),
                                     tz=C.HOME_TZ, status="open", views=31, created=now, updated=now, is_demo=True)
        for name in things:
            r = C.must(app_tables.listings.get(title=name, is_demo=True))
            r["move"] = m
            if name in DEMO_PLANS:
                start, floor = DEMO_PLANS[name]
                r.update(price=float(start), plan={"start": float(start), "floor": float(floor), "from": (today - dt.timedelta(days=6)).isoformat(),
                                                   "until": (today + dt.timedelta(days=8)).isoformat(), "tz": C.HOME_TZ, "free": True})
    if C.table("slots") is not None:
        day = now.replace(hour=22, minute=0, second=0, microsecond=0)
        for d in (1, 2, 4):
            for half in (0, 1, 2):
                app_tables.slots.add_row(owner=users[who], start=day + dt.timedelta(days=d, minutes=30 * half), minutes=30, place="Laurier metro, main entrance",
                                         place_lat=45.5277, place_lng=-73.5866, taken=None, created=now, is_demo=True)
    if C.table("wants") is not None:
        for i, (who, title, most, note) in enumerate(DEMO_WANTS):
            u = users[who]
            app_tables.wants.add_row(owner=u, key=C.token(10), title=title, note=note, max_price=float(most) if most else None, area=u["spot_label"],
                                     lat=u["spot_lat"], lng=u["spot_lng"], status="open", created=now - dt.timedelta(hours=5 * i + 2),
                                     until=now + dt.timedelta(days=3650), hidden=False, is_demo=True)


def _pickups(users):
    """Finished pickups between demo people, so demo sellers show a pickup record."""
    try:
        for i, n in enumerate(DEMO_PICKUPS):
            for k in range(n):
                when = C.now() - dt.timedelta(days=3 + 9 * k + i)
                buyer = users[(i + k + 1) % len(users)]
                seller_mark = "met"
                buyer_mark = "noshow" if k < DEMO_NOSHOWS.get(i, 0) else "met"
                app_tables.meetups.add_row(chat=None, buyer=buyer, seller=users[i], proposer=buyer, at=when,
                                           place="Metro station entrance", status="confirmed", buyer_mark=buyer_mark,
                                           seller_mark=seller_mark, created=when - dt.timedelta(days=1), updated=when,
                                           is_demo=True)
    except AttributeError:
        pass  # no meetups table yet


def remove(remember=True):
    demo_users = list(app_tables.users.search(is_demo=True))
    demo_listings = list(app_tables.listings.search(is_demo=True))
    # real rows that point at demo rows: chats with demo sellers, saves / reports of demo items
    for c in app_tables.chats.search():
        if c["is_demo"] or c["seller"] in demo_users or c["buyer"] in demo_users or c["listing"] in demo_listings:
            try:
                for m in app_tables.meetups.search(chat=c):
                    m.delete()
            except TransactionConflict:
                raise
            except AttributeError:
                pass
            for m in app_tables.messages.search(chat=c):
                m.delete()
            from . import Pickup
            Pickup.delete_for_chats([c])
            c.delete()
    for t in (app_tables.saves, app_tables.reports):
        for x in t.search():
            if x["listing"] in demo_listings or (x["listing"] is None and C.col(C.col(x, "want", {}), "is_demo")):
                x.delete()
    for name in NEW_TABLES:
        try:
            for r in getattr(app_tables, name).search(is_demo=True):
                r.delete()
        except AttributeError:   # not there yet
            pass
    for name in DEMO_TABLES:
        for r in getattr(app_tables, name).search(is_demo=True):
            r.delete()
    for u in demo_users:
        u.delete()
    if remember:
        C.set_setting("demo", "removed")
    return counts()


def counts():
    out = {"users": len(app_tables.users.search(is_demo=True))}
    for name in ["listings", "photos"]:
        out[name] = len(getattr(app_tables, name).search(is_demo=True))
    return out
