from anvil import *

from ._anvil_designer import DraftRowTemplate
from ... import btm, state


class DraftRow(DraftRowTemplate):
    """One draft from a room sweep: the cropped picture, a suggested name, a price, and the yes it needs.
    item (kept up to date by this row): id, name, price ("" = make an offer), yes, src, warn, cover, by, score, hint, state.
    Raises x-show, x-crop, x-no, x-cover, x-changed (all with id)."""

    def __init__(self, **properties):
        super().__init__(**properties)
        it = self.item
        self.dom_nodes["img"].src = it["src"]
        self.name_box.text, self.price_box.text = it["name"], it.get("price", "")
        state.set_control_attr(self.name_box, "maxlength", "80")
        state.set_control_attr(self.name_box, "aria-label", "Name")
        state.set_control_attr(self.price_box, "aria-label", "Price in dollars, empty means make an offer")
        state.set_control_attr(self.price_box, "inputmode", "decimal")
        state.set_control_attr(self.price_box, "min", "0")
        state.set_attr(self.pic, "aria-label", "Show %s in the room" % (it["name"] or "this thing"))
        self.warn_box.visible = bool(it.get("warn"))
        covered = bool(it.get("cover"))
        warn = [w for w in it.get("warn") or [] if w != "the screen itself"]
        text = ("%s is in this picture, so we covered it." if covered else "%s is in this picture. Everybody will see it.") % " and ".join(warn) if warn else ""
        if "the screen itself" in (it.get("warn") or []):
            text = (text + " Is the screen off?").strip()
        self.dom_nodes["warn"].textContent = text[:1].upper() + text[1:]
        self.cover_button.visible = bool(warn)
        self.cover_button.text = "Show it" if covered else "Cover it"
        self.hint_box.visible = bool(it.get("hint"))
        if it.get("hint"):
            self.dom_nodes["hint"].textContent = "Similar near you: about %s." % btm.money(it["hint"])
            self.use_button.text = "Use " + btm.money(it["hint"])
        self._yes()

    def _yes(self):
        on, st = bool(self.item.get("yes")), self.item.get("state") or ""
        btm.dom(self).classList.toggle("on", on)
        self.yes.classes["on"] = on
        state.set_attr(self.yes, "aria-pressed", "true" if on else "false")
        self.dom_nodes["yes_text"].textContent = {"up": "Posting…", "err": "Try again"}.get(st) or ("Will be posted" if on else "Yes, sell it")

    def set_state(self, value):
        self.item["state"] = value
        self._yes()

    def _tell(self, event):
        self.parent.raise_event(event, id=self.item["id"])

    def yes_click(self, event):
        if not (self.name_box.text or "").strip() and not self.item.get("yes"):
            state.focus(self.name_box)
            state.toast("Give it a name first.")
            return
        self.item["yes"], self.item["state"] = not self.item.get("yes"), ""
        self._yes()
        self._tell("x-changed")

    def _price(self):
        self.item["price"] = "" if self.price_box.text is None else self.price_box.text
        self._tell("x-changed")

    @handle("name_box", "change")
    def name_box_change(self, **event_args):
        self.item["name"] = self.name_box.text or ""
        self._tell("x-changed")

    @handle("price_box", "change")
    def price_box_change(self, **event_args):
        self._price()

    @handle("use_button", "click")
    def use_button_click(self, **event_args):
        self.price_box.text = "%g" % self.item["hint"]
        self._price()

    @handle("cover_button", "click")
    def cover_button_click(self, **event_args):
        self._tell("x-cover")

    def show_click(self, event):
        self._tell("x-show")

    @handle("crop_button", "click")
    def crop_button_click(self, **event_args):
        self._tell("x-crop")

    @handle("no_button", "click")
    def no_button_click(self, **event_args):
        self._tell("x-no")
