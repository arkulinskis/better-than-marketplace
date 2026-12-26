from anvil import *

from ._anvil_designer import MiniRowTemplate
from ... import btm


class MiniRow(MiniRowTemplate):
    """One of my things as a button: photo, name, price. A click raises x-pick(key)."""

    def __init__(self, **properties):
        super().__init__(**properties)
        it = self.item
        if it.get("cover"):
            self.dom_nodes["img"].src = btm.photo(it["cover"], True)
        self.dom_nodes["name"].textContent = "%s, %s" % (it["title"], btm.price(it))

    def pick_click(self, event):
        self.parent.raise_event("x-pick", key=self.item["key"])
