from anvil import *

from ._anvil_designer import SlotChipTemplate
from ... import btm


class SlotChip(SlotChipTemplate):
    """One of the seller's free pick-up times: item = {id, start, minutes}. A click raises x-slot(slot, label)."""

    def __init__(self, **properties):
        super().__init__(**properties)
        self.label = btm.when(self.item["start"])
        self.dom_nodes["when"].textContent = self.label

    def pick_click(self, event):
        self.parent.raise_event("x-slot", slot=self.item["id"], label=self.label)
