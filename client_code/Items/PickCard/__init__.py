from anvil import *

from ._anvil_designer import PickCardTemplate
from ... import state
from ..Card import Card


class PickCard(PickCardTemplate):
    """A card with a tick, for one offer on several things (Components/Bundle). item = a card dict + _on, _pick.
    Raises x-tick(key)."""

    def __init__(self, **properties):
        super().__init__(**properties)
        it = self.item
        self.slot.add_component(Card(item=it))
        self.tick.visible = bool(it.get("_pick")) and it.get("status") == "active" and not it.get("mine")
        self.set_on(bool(it.get("_on")))

    def set_on(self, on):
        self.tick.classes["on"] = on
        state.set_attr(self.tick, "aria-pressed", "true" if on else "false")
        state.set_attr(self.tick, "aria-label", ("Leave out " if on else "Take ") + self.item["title"])
        self.dom_nodes["text"].textContent = "In your pile" if on else "Take it"

    def tick_click(self, event):
        self.parent.raise_event("x-tick", key=self.item["key"], card=self)
