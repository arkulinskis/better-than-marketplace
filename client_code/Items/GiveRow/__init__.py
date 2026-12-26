from anvil import *

from ._anvil_designer import GiveRowTemplate
from ... import btm, router, state


class GiveRow(GiveRowTemplate):
    """An unsold thing on Give it away: make it free here, or see who might take it (item["_for"]). Raises x-free(keys)."""

    def __init__(self, **properties):
        super().__init__(**properties)
        it = self.item
        state.set_attr(self.pic, "href", router.href("item", it["key"]))
        if it.get("cover"):
            self.dom_nodes["img"].src = btm.photo(it["cover"], True)
        self.dom_nodes["title"].textContent = it["title"]
        self.dom_nodes["where"].textContent = it.get("_for") or ""
        free = it.get("price_mode") == "free"
        self.free_button.visible, self.tag.visible = not free, free
        btm.tag(self.tag, it, "inline")
        state.set_control_attr(self.free_button, "aria-label", "Make it free: " + it["title"])

    @handle("free_button", "click")
    def free_button_click(self, **event_args):
        self.parent.raise_event("x-free", keys=[self.item["key"]])
