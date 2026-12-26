from anvil import *
import anvil.js

from ._anvil_designer import MoveRowTemplate
from ... import btm, router, state


class MoveRow(MoveRowTemplate):
    """One thing in my moving sale: price today, where it is going, who it is kept for. Raises x-changed, x-out(key)."""

    def __init__(self, **properties):
        super().__init__(**properties)
        it = self.item
        href = router.href("item", it["key"])
        state.set_attr(self.pic, "href", href)
        state.set_attr(self.title_link, "href", href)
        anvil.js.get_dom_node(self.title_link).textContent = it["title"]
        if it.get("cover"):
            self.dom_nodes["img"].src = btm.photo(it["cover"], True)
        btm.tag(self.tag, it, "inline")
        btm.was(self.was, it)
        facts = []
        if it.get("held"):
            facts.append("kept for %s" % (it.get("held_name") or "a buyer"))
        elif it["status"] == "reserved":
            facts.append("reserved")
        if it.get("plan"):
            facts.append(btm.plan_text(it["plan"]))
        if it.get("chats"):
            facts.append(state.plural(it["chats"], "chat"))
        self.dom_nodes["facts"].textContent = " · ".join(facts)
        self.chat_link.visible = bool(it.get("held"))
        if it.get("held"):
            state.set_attr(self.chat_link, "href", router.href("messages", it["held"]))
        self.plan_button.visible = it.get("price_mode") == "price" and it["status"] == "active" or bool(it.get("plan"))
        for b, word in ((self.plan_button, "Falling price: "), (self.sold_button, "Sold: "), (self.out_button, "Take out of the sale: ")):
            state.set_control_attr(b, "aria-label", word + it["title"])

    @handle("plan_button", "click")
    def plan_button_click(self, **event_args):
        from ...Dialogs.PricePlan import PricePlan
        if alert(PricePlan(self.item, until=self.item.get("_until")), buttons=[], role="app-dialog", dismissible=True):
            self.parent.raise_event("x-changed")

    @handle("sold_button", "click")
    def sold_button_click(self, **event_args):
        if state.call("set_listing_status", self.item["key"], "sold") is not None:
            btm.confetti()
            self.parent.raise_event("x-changed")

    @handle("out_button", "click")
    def out_button_click(self, **event_args):
        self.parent.raise_event("x-out", key=self.item["key"])
