from anvil import *

from ._anvil_designer import WantRowTemplate
from ... import btm, state


class WantRow(WantRowTemplate):
    """A wanted note on the notice board. Raises x-have(want), x-report(want) or x-close(want)."""

    def __init__(self, **properties):
        super().__init__(**properties)
        w = self.item
        most = w.get("max_price")
        self.dom_nodes["title"].textContent = w["title"]
        self.note_box.visible = bool(w.get("note"))
        self.dom_nodes["note"].textContent = w.get("note") or ""
        cost = "" if most is None else "for free" if most == 0 else "up to " + btm.money(most)
        where = btm.dist(w["dist"]) + " away" if w.get("dist") is not None else w.get("area") or ""
        mine = bool(w.get("mine"))
        left = ("%d days left" % w["days_left"]) if mine else state.ago(w.get("posted"))
        self.dom_nodes["who"].textContent = " · ".join(x for x in ("You" if mine else w["name"], cost, where, left, "demo" if w.get("demo") else "") if x)
        self.have_button.visible = not mine
        self.report_button.visible = not mine and bool(state.me())
        self.close_button.visible = mine
        state.set_control_attr(self.have_button, "aria-label", "I have one: " + w["title"])
        state.set_control_attr(self.report_button, "aria-label", "Report: " + w["title"])

    @handle("have_button", "click")
    def have_button_click(self, **event_args):
        self.parent.raise_event("x-have", want=self.item)

    @handle("report_button", "click")
    def report_button_click(self, **event_args):
        self.parent.raise_event("x-report", want=self.item)

    @handle("close_button", "click")
    def close_button_click(self, **event_args):
        self.parent.raise_event("x-close", want=self.item)
