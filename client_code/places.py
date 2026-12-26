"""Where unsold things can go in and around Montréal: organisations that collect or accept donations.

Facts only, each read on the organisation's own page on the date in CHECKED. The app never contacts them: the person
follows the link or calls. Nothing here is a partner. When a page changes, change it here and move the date.
    takes: words matched against item names (see match()); pickup: "home" they come to you, "drop" you bring it,
    "dates" they come on fixed days.
"""
CHECKED = "26 December 2026"
MONTREAL = (45.53, -73.62)
NEAR_KM = 45

BIG = ("sofa", "couch", "loveseat", "armchair", "chair", "table", "desk", "dresser", "nightstand", "bed", "mattress", "crib", "bedside", "fridge", "stove", "oven")
SMALL = ("lamp", "book", "toy", "game", "dish", "plate", "pot", "pan", "cup", "glass", "kettle", "toaster", "blender", "microwave", "tv", "shoe", "boot", "sneaker",
         "clothes", "coat", "bag", "backpack", "bedding", "cushion", "skate", "ball", "speaker", "headphone", "clock", "vase", "frame", "teapot", "suitcase", "record")

PLACES = [
    {"name": "The Welcome Collective", "url": "https://www.welcomecollective.org/en/donate", "pickup": "home",
     "what": "Beds up to queen size, sofas under 200 cm, armchairs, kitchen tables and chairs, dressers, small desks, fridges and stoves, for families who just arrived.",
     "how": "Fill in their item donation form and choose the truck. They ask for a contribution from $50 for a pick-up, on weekdays.",
     "not": "No bookshelves, large desks, sofa beds, recliners, washers or mirrors.",
     "takes": BIG + ("fan", "air conditioner"), "refuses": ("sofa bed", "shelf", "bookcase", "futon", "recliner", "washer", "dryer", "mirror", "cabinet")},
    {"name": "L'Entraide les ami(e)s de Montréal", "url": "https://www.entraide-montreal.com/cueillette", "pickup": "home",
     "what": "Furniture and things for the home in good condition. They collect in Greater Montréal, Laval and on the South Shore.",
     "how": "Call 514 846-9222 on weekdays from 8 to 5. Ask what a pick-up costs.", "not": "",
     "takes": BIG + ("shelf", "bookcase", "cabinet", "lamp", "mirror", "rug", "stool", "bench", "wardrobe", "drawer", "sofa bed"), "refuses": ()},
    {"name": "Renaissance", "url": "https://renaissancequebec.ca/give-articles/", "pickup": "drop",
     "what": "Clothes, shoes, books, toys, games, lamps, TVs, small appliances, kitchen things, bedding, bikes and sports gear.",
     "how": "Bring it to one of their donation centres. They collect at home in some areas only: their page checks your postal code.",
     "not": "No large furniture and no mattresses.", "takes": SMALL + ("bike", "bicycle", "skateboard"), "refuses": ()},
    {"name": "Cyclo Nord-Sud", "url": "https://cyclonordsud.org", "pickup": "drop", "what": "Bikes, for people in other countries who need one to work or study.",
     "how": "Their site lists the collections. They ask for a contribution per bike.", "not": "", "takes": ("bike", "bicycle", "velo", "v\u00e9lo"), "refuses": ()},
    {"name": "Sollicité, RebutRécup collections", "url": "https://www.sollicite.org/calendrier-rebutrecup", "pickup": "dates",
     "what": "Furniture and things for the home, collected for free in one borough at a time.",
     "how": "Only on the dates in their calendar. The 2026 dates are over, so look for the 2027 ones.", "not": "",
     "takes": BIG + ("shelf", "bookcase", "cabinet", "lamp", "stool", "bench"), "refuses": ()},
]
LAST = [
    ("The city's écocentres", "https://montreal.ca/sujets/ecocentres", "for what nobody can use any more"),
    ("Bulky items collection", "https://montreal.ca/demarches/connaitre-les-modalites-de-la-collecte-des-encombrants-et-de-residus-de-construction",
     "the city's days for large things on the curb"),
    ("211 Québec", "https://www.211qc.ca/assistance-materielle-et-logement/dons-articles-usages", "more places near you; call first, many have a waiting list"),
]


def near(lat, lng):
    """Is this point around Montréal? (A flat map is good enough at this distance.)"""
    return (((lat - MONTREAL[0]) * 111.2) ** 2 + ((lng - MONTREAL[1]) * 78.0) ** 2) ** 0.5 <= NEAR_KM


def match(title, place):
    """The thing's own word decides, the last one it knows: a "desk lamp" is a lamp, a "bookshelf" is no book."""
    text = (title or "").lower()
    for cut in (" with ", " for ", ",", "("):
        text = text.split(cut)[0]
    known = [w for p in PLACES for w in tuple(p["takes"]) + tuple(p["refuses"])]
    found = ""
    for i, word in enumerate(text.replace("-", " ").split()):
        for w in known:
            if word in (w, w + "s", w + "es", w[:-1] + "ves" if w.endswith("f") else w):
                found = w
        if word in ("bookshelf", "bookshelves", "bookcase"):
            found = "bookcase"
    found = next((w for w in known if " " in w and w in text), found)
    return bool(found) and found in place["takes"] and found not in place["refuses"]
