from anvil import *
import anvil.server
from anvil.js import window

from ._anvil_designer import FitTemplate
from ... import btm, fit, router, state

WAYS = {   # labels of the three boxes, keys kept in the browser, the hint
    "door": (("Opening width", "Opening height", ""), ("w", "h"), "Measure the open doorway between the frame and the open door, not the door itself."),
    "stairs": (("Stairs width", "Landing depth", "Height above"), ("w", "l", "c"), "Width between the wall and the rail. Landing: how deep it is where you turn. Height above the steps is optional."),
    "car": (("Opening width", "Opening height", "Depth inside"), ("w", "h", "d"), "The boot's opening, and how far in you can go with the seats down."),
}


class Fit(FitTemplate):
    """#fit and #fit/<item key> (for everyone): does it go through my door, round my stairs, into my car? The sums are in
    fit.py, the picture in bm-nd.js. What the buyer types stays in this browser (store key "fit")."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        kept = state.store_get("fit")
        kept = window.JSON.parse(kept) if kept else None
        self.unit = str(kept.unit) if kept and kept.unit in ("cm", "in") else "cm"
        self.way = str(kept.way) if kept and kept.way in WAYS else "door"
        self.mine: dict = {}
        for way in WAYS:   # centimetres
            self.mine[way] = {k: self._number(kept[way][k]) for k in WAYS[way][1]} if kept and kept[way] else {}
        self.size: dict = {"w": None, "h": None, "d": None}
        self.scene = None
        key = args[0] if args else ""
        self.back_link.visible = bool(key)
        if key:
            state.set_attr(self.back_link, "href", router.href("item", key))
            r = anvil.server.call("get_listing", key, btm.opts())
            if r.get("ok"):
                it = r["item"]
                if it.get("size"):
                    self.size = {k: float(it["size"][k]) for k in ("w", "h", "d")}
                    self.dom_nodes["about"].textContent = "\u201c%s\u201d is %s, says the seller." % (it["title"], fit.text(it["size"], self.unit))
                else:
                    self.dom_nodes["about"].textContent = "The seller of \u201c%s\u201d gave no sizes. Ask in the chat, then type them here." % it["title"]
        for box in (self.w_box, self.h_box, self.d_box, self.a_box, self.b_box, self.c_box):
            state.set_control_attr(box, "inputmode", "decimal")
            state.set_control_attr(box, "min", "1")
            box.add_event_handler("change", self._typed)
        if getattr(window, "BMND", None) is not None:
            self.scene = window.BMND.fit(self.dom_nodes["scene"])
        self._fill()
        self._answer()

    def leave(self):
        if self.scene is not None:
            self.scene.dispose()

    @staticmethod
    def _number(v):
        try:
            return float(v) if v is not None and float(v) > 0 else None
        except (TypeError, ValueError):
            return None

    def _fill(self):
        """Write the kept centimetres into the boxes, in the chosen unit."""
        for unit, el in (("cm", self.u_cm), ("in", self.u_in)):
            el.classes["on"] = unit == self.unit
        for way, el in (("door", self.w_door), ("stairs", self.w_stairs), ("car", self.w_car)):
            el.classes["on"] = way == self.way
        show = lambda cm: "" if not cm else "%g" % fit.from_cm(cm, self.unit)  # noqa: E731
        self.w_box.text, self.h_box.text, self.d_box.text = [show(self.size[k]) for k in ("w", "h", "d")]
        labels, keys, tip = WAYS[self.way]
        for node, label in zip(("a_text", "b_text", "c_text"), labels):
            self.dom_nodes[node].textContent = label
        self.c_field.visible = len(keys) > 2
        self.presets.visible = self.way == "door"
        self.dom_nodes["tip"].textContent = tip
        for box, k in zip((self.a_box, self.b_box, self.c_box), keys):
            box.text = show(self.mine[self.way].get(k))

    def _typed(self, **event_args):
        cm = lambda box: fit.to_cm(self._number(box.text) or 0, self.unit) or None  # noqa: E731
        self.size = {"w": cm(self.w_box), "h": cm(self.h_box), "d": cm(self.d_box)}
        self.mine[self.way] = {k: cm(box) for box, k in zip((self.a_box, self.b_box, self.c_box), WAYS[self.way][1])}
        self._keep()
        self._answer()

    def _keep(self):
        state.store_set("fit", window.JSON.stringify(btm.js(dict(self.mine, unit=self.unit, way=self.way))))

    def unit_click(self, event):
        self.unit = str(event.currentTarget.getAttribute("data-unit"))
        self._keep()
        self._fill()
        self._answer()

    def way_click(self, event):
        self.way = str(event.currentTarget.getAttribute("data-way"))
        self._keep()
        self._fill()
        self._answer()

    def preset_click(self, event):
        """A door sold as 30 inches leaves about 5 cm less when it stands open; 203 cm is the usual height."""
        self.mine["door"] = {"w": round(int(event.currentTarget.getAttribute("data-door")) * 2.54 - 5), "h": 200.0}
        self._keep()
        self._fill()
        self._answer()

    def _answer(self):
        s, m = self.size, self.mine[self.way]
        need = [k for k in WAYS[self.way][1] if not (self.way == "stairs" and k == "c")]
        ready = all(s.values()) and all(m.get(k) for k in need)
        self.answer.classes["yes"] = self.answer.classes["tight"] = self.answer.classes["no"] = False
        if not ready:
            self.dom_nodes["verdict"].textContent = "Type the sizes and you'll see it here."
            self.dom_nodes["why"].textContent = ""
            self._show(None)
            return
        size = (s["w"], s["h"], s["d"])
        if self.way == "door":
            r = fit.door(size, m["w"], m["h"])
        elif self.way == "stairs":
            r = fit.stairs(size, m["w"], m["l"], m.get("c"))
        else:
            r = fit.car(size, m["w"], m["h"], m["d"])
        self.answer.classes[r["answer"]] = True
        spare = "%g %s" % (fit.from_cm(abs(r["spare"]), self.unit), "cm" if self.unit == "cm" else "in")
        self.dom_nodes["verdict"].textContent = {"yes": "Yes, it should fit", "tight": "It will be tight", "no": "No, it's too big"}[r["answer"]]
        across, up, through = ["%g" % fit.from_cm(x, self.unit) for x in r["pose"]]
        how = "Turn it so the %s side goes across and the %s side stands up" % (across, up)
        if r["tilt"] >= 3:
            how += ", then tip it by about %d degrees" % r["tilt"]
        self.dom_nodes["why"].textContent = ("Short by %s, whichever way you turn it. Do the legs or doors come off?" % spare if r["answer"] == "no" else
                                             how + ". That leaves %s." % (spare if r["spare"] >= 0.5 else "nothing to spare"))
        self._show(r)

    def _show(self, r):
        if self.scene is None:
            return
        m = self.mine[self.way]
        self.scene.set(btm.js({"way": self.way, "size": [self.size[k] or 0 for k in ("w", "h", "d")], "hole": m, "result": r}))
