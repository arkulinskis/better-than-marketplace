from anvil import *
from anvil.js import window

from ._anvil_designer import GiveAwayTemplate
from ... import btm, places, state


class GiveAway(GiveAwayTemplate):
    """#giveaway (members): what didn't sell. Free for a neighbour first (server: give_away), then organisations around
    Montréal from places.py, each with what they take. Nobody is contacted from here."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.rows.add_event_handler("x-free", self._free)
        spot = (state.me() or {}).get("spot")
        near = not spot or places.near(spot["lat"], spot["lng"])
        self.near_box.visible, self.far_box.visible = near, not near
        self.dom_nodes["checked"].textContent = ("We read these on their own pages on %s. They choose what they take and can change it any time, so look or call first. "
                                                 "We have no deal with them and tell them nothing." % places.CHECKED)
        for name, url, why in places.LAST:
            li, a = window.document.createElement("li"), window.document.createElement("a")
            a.textContent = name
            for k, v in (("href", url), ("target", "_blank"), ("rel", "noopener")):
                a.setAttribute(k, v)
            li.append(a, ": " + why + ".")
            self.dom_nodes["last"].appendChild(li)
        self._load()

    def _load(self):
        d = state.call("my_listings")
        self.items = [i for i in (d["lists"]["active"] if d else []) if i["status"] == "active"]
        for i in self.items:
            fits = [str(p["name"]) for p in places.PLACES if places.match(i["title"], p)] if self.near_box.visible else []
            i["_for"] = "Might suit " + " or ".join(fits[:2]) if fits else ""
        self.rows.items = self.items
        self.nothing.visible = not self.items
        self.all_button.visible = len([i for i in self.items if i["price_mode"] != "free"]) > 1
        self.places.items = [dict(p, _yours=[i["title"] for i in self.items if places.match(i["title"], p)][:6]) for p in places.PLACES]

    def _free(self, keys, **event_args):
        r = state.call("give_away", keys)
        if r is not None:
            state.toast("Free now. It shows up under Free." if len(keys) == 1 else "%d things are free now." % r["n"], "ok")
            self._load()

    @handle("all_button", "click")
    def all_button_click(self, **event_args):
        keys = [i["key"] for i in self.items if i["price_mode"] != "free"]
        if confirm("The price goes away on %s. Things kept for a buyer stay as agreed." % state.plural(len(keys), "thing"), title="Make everything free?",
                   buttons=[("Not yet", False), ("Yes, free", True)], role="app-dialog"):
            self._free(keys)
