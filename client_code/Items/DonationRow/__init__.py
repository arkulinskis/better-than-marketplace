from anvil import *
import anvil.js

from ._anvil_designer import DonationRowTemplate
from ... import state

WAY = {"home": "They come to you", "drop": "You bring it to them", "dates": "They come on fixed dates"}


class DonationRow(DonationRowTemplate):
    """One organisation from places.py: what they take, how, and which of my things might fit (item["_yours"])."""

    def __init__(self, **properties):
        super().__init__(**properties)
        p = self.item
        state.set_attr(self.link, "href", p["url"])
        anvil.js.get_dom_node(self.link).textContent = p["name"]
        self.dom_nodes["way"].textContent = WAY[p["pickup"]]
        self.dom_nodes["what"].textContent = (p["what"] + " " + p["not"]).strip()
        self.dom_nodes["how"].textContent = p["how"]
        self.for_box.visible = bool(p.get("_yours"))
        self.dom_nodes["yours"].textContent = "Could be for: " + ", ".join(p.get("_yours") or [])
