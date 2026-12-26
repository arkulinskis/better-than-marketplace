from anvil import *

from ._anvil_designer import BundleTemplate
from ... import btm, router, state


class Bundle(BundleTemplate):
    """Somebody's things as a street of cards you can pile up, and one offer for the whole pile (Pages/Sale, Pages/Seller).
    load(items, pick): pick=False just shows the cards (your own page). Server: make_offer; opens the chat it lands in."""

    def __init__(self, **properties):
        super().__init__(**properties)
        self.items: list = []
        self.on: list = []
        self.typed = False
        self.cards.add_event_handler("x-tick", self._tick)
        state.set_control_attr(self.amount_box, "inputmode", "decimal")
        state.set_control_attr(self.amount_box, "min", "0")
        state.set_control_attr(self.amount_box, "aria-label", "Your offer for all of it, in dollars")
        self.pile.visible = False

    def load(self, items, pick=True):
        live = len([i for i in items if i.get("status") == "active"])
        self.items, self.on = [dict(i, _pick=pick and live > 1) for i in items], []
        self.cards.items = self.items
        self._draw()

    def _tick(self, key, card, **event_args):
        if key in self.on:
            self.on.remove(key)
        elif len(self.on) >= 20:
            state.toast("20 things in one offer is the most.")
            return
        else:
            self.on.append(key)
        card.set_on(key in self.on)
        self._draw()

    def _draw(self):
        things = [i for i in self.items if i["key"] in self.on]
        self.pile.visible = bool(things)
        btm.dom(self).classList.toggle("piled", bool(things))
        if not things:
            self.typed = False
            return
        total = sum(i.get("price") or 0 for i in things)
        open_price = [i for i in things if btm.price_mode(i) == "offer"]
        self.dom_nodes["count"].textContent = state.plural(len(things), "thing") + (", " + btm.money(total) + " together" if total else "")
        self.dom_nodes["names"].textContent = ", ".join(i["title"] for i in things) + (". Some have no price: add what you'd give." if open_price else "")
        if not self.typed:
            self.amount_box.text = "%g" % total

    @handle("amount_box", "change")
    def amount_box_change(self, **event_args):
        self.typed = self.amount_box.text not in (None, "")

    @handle("send_button", "click")
    def send_button_click(self, **event_args):
        if not state.me():
            btm.remember_here()
            state.toast("Join (it's free) to send your offer.")
            router.go("auth", "signup")
            return
        me = state.me() or {}
        if not me.get("adult") and not btm.age_gate():
            return
        try:
            amount = float(self.amount_box.text)
        except (TypeError, ValueError):
            state.toast("Type what you'd pay for everything together.", "error")
            return
        self.send_button.enabled = False
        try:
            r = state.call("make_offer", list(self.on), amount)
        finally:
            self.send_button.enabled = True
        if r is not None:
            state.toast("Offer sent.", "ok")
            router.go("messages", r["chat"])
