"""Will it fit? Plain geometry for a box (w, h, d in cm) through a door, round a corner on the stairs, into a car.
No Anvil imports: tools/testing/test_server.py tests it as ordinary Python.

Every answer is {"answer": "yes" | "tight" | "no", "spare": cm to spare on the worst side (negative = too big by that
much), "pose": [across, up, through], "tilt": degrees}. "yes" leaves at least 5 cm, "tight" 0 to 5. Furniture isn't a
box and walls aren't straight, so the page always adds "measure yourself before you pay".
"""
import math

ROOM = 5.0          # cm to spare before it says yes
CEILING = 240.0     # used when nobody typed the height over the stairs

POSES = ((0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0))


def tilted(p, q, wide, high):
    """The spare room (cm) for a p x q rectangle in a wide x high opening, turned the best way, and that angle.
    Turned by t, the rectangle needs p*cos t + q*sin t across and p*sin t + q*cos t up."""
    best, angle = min(wide - p, high - q), 0
    for deg in range(1, 90):
        t = math.radians(deg)
        c, s = math.cos(t), math.sin(t)
        spare = min(wide - (p * c + q * s), high - (p * s + q * c))
        if spare > best + 0.05:
            best, angle = spare, deg
    return best, angle


def _grade(spare):
    return "yes" if spare >= ROOM else "tight" if spare >= 0 else "no"


def _out(spare, pose, tilt=0):
    return {"answer": _grade(spare), "spare": round(spare, 1), "pose": [round(x, 1) for x in pose], "tilt": tilt}


def door(size, wide, high):
    """Carried through a doorway, any side first. An upright way in wins over a tilted one if both have room."""
    best = None
    for a, b, c in POSES:
        p, q, through = size[a], size[b], size[c]
        for spare, tilt in ((min(wide - p, high - q), 0), tilted(p, q, wide, high)):
            score = min(spare, ROOM) * 100 - tilt * 0.5 + spare * 0.01
            if best is None or score > best[0]:
                best = (score, spare, (p, q, through), tilt)
    assert best is not None
    return _out(best[1], best[2], best[3])


def corner(length, depth, first, second):
    """Spare length (cm) when something length x depth on the floor turns a right-angled corner between two passages."""
    over = min(first, second) - depth   # negative: it doesn't even go in sideways
    depth = min(depth, first, second)
    room = min((first - depth * math.cos(t)) / math.sin(t) + (second - depth * math.sin(t)) / math.cos(t)
               for t in (math.radians(d / 2.0) for d in range(2, 179)))
    return min(room - length, over)


def stairs(size, wide, landing, ceiling=None):
    """Up the stairs and round the turn: the stairs' width, the landing's depth, the height over the steps."""
    ceiling = ceiling or CEILING
    best = None
    for a, b, c in POSES:
        length, up, depth = size[a], size[b], size[c]
        if length < depth:
            continue
        spare = min(corner(length, depth, wide, landing), ceiling - up)
        if best is None or spare > best[0] + 0.05:
            best = (spare, (depth, up, length))
    assert best is not None
    return _out(best[0], best[1])


def car(size, wide, high, deep):
    """Through the boot opening and in, with the boot closed behind it."""
    best = None
    for a, b, c in POSES:
        p, q, through = size[a], size[b], size[c]
        for spare, tilt in ((min(wide - p, high - q), 0), tilted(p, q, wide, high)):
            spare = min(spare, deep - through)
            score = min(spare, ROOM) * 100 - tilt * 0.5 + spare * 0.01
            if best is None or score > best[0]:
                best = (score, spare, (p, q, through), tilt)
    assert best is not None
    return _out(best[1], best[2], best[3])


def to_cm(value, unit):
    return round(value * 2.54, 1) if unit == "in" else round(float(value), 1)


def from_cm(cm, unit):
    """As people write it: whole centimetres, or inches to the half."""
    if unit == "in":
        n = round(cm / 2.54 * 2) / 2.0
        return int(n) if n == int(n) else n
    return int(round(cm))


def text(size, unit="cm"):
    """'120 x 75 x 60 cm' (wide, high, deep)."""
    return "%s \u00d7 %s \u00d7 %s %s" % tuple([from_cm(size[k], unit) for k in ("w", "h", "d")] + [unit])
