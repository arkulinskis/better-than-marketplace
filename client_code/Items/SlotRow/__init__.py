from anvil import *

from ._anvil_designer import SlotRowTemplate
from ... import btm, router, state


class SlotRow(SlotRowTemplate):
    """One of my pick-up times: free (with a remove button) or who comes for what. Raises x-slots(slots) after a removal."""

    def __init__(self, **properties):
        super().__init__(**properties)
        s = self.item
        booked = bool(s.get("chat"))
        self.dom_nodes["when"].textContent = btm.when(s["start"])
        things = ", ".join(s.get("things") or [])
        self.dom_nodes["who"].textContent = ("%s: %s" % (s["buyer"], things)) if booked else "Free · " + (s.get("place") or "")
        btm.dom(self).classList.toggle("booked", booked)
        self.chat_link.visible, self.delete_button.visible = booked, not booked
        state.set_control_attr(self.delete_button, "aria-label", "Remove " + btm.when(s["start"]))
        if booked:
            state.set_attr(self.chat_link, "href", router.href("messages", s["chat"]))

    @handle("delete_button", "click")
    def delete_button_click(self, **event_args):
        r = state.call("delete_slot", self.item["id"])
        if r is not None:
            self.parent.raise_event("x-slots", slots=r["slots"])
