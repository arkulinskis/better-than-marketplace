from anvil import *

from ._anvil_designer import PickMineTemplate
from ... import state


class PickMine(PickMineTemplate):
    """Which of my things do I mean? Closes with the item's key (Pages/Wanted: "I have one")."""

    def __init__(self, title="Which one?", text="", **properties):
        super().__init__(**properties)
        self.title.text, self.text.text = title, text
        state.heading(self.title, 2)
        d = state.call("my_listings")
        items = list(d["lists"]["active"]) if d else []
        self.rows.add_event_handler("x-pick", self._pick)
        self.rows.items = items
        self.none.visible = not items

    def _pick(self, key, **event_args):
        self.raise_event("x-close-alert", value=key)

    def sell_click(self, event):
        self.raise_event("x-close-alert", value=None)
