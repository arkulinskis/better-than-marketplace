from anvil import *

from ._anvil_designer import PricePlanTemplate
from ... import btm, state


class PricePlan(PricePlanTemplate):
    """An item's falling price: lowest price, last day, free afterwards. it = an owner's card (with "plan").
    Server: set_price_plan. Closes with True when something changed."""

    def __init__(self, it, until=None, **properties):
        super().__init__(**properties)
        self.it = it
        plan = it.get("plan") or {}
        price = it.get("price") or 0
        state.heading(self.title, 2)
        self.text.text = "\u201c%s\u201d costs %s today." % (it["title"], btm.money(price))
        self.floor_box.text = "%g" % (plan.get("floor") or max(1, round(price * 0.5)))
        state.set_control_attr(self.floor_box, "min", "1")
        state.set_control_attr(self.floor_box, "inputmode", "decimal")
        box = self.dom_nodes["last_day"]
        box.min, box.value = btm.iso_day(1), plan.get("until") or until or btm.iso_day(7)
        if str(box.value) < btm.iso_day(1):
            box.value = btm.iso_day(7)
        box.addEventListener("input", self._draw)
        self.free_box.checked = bool(plan.get("free", True))
        self.stop_button.visible = bool(plan)
        self.save_button.text = "Change it" if plan else "Start"
        self._draw()

    def _floor(self):
        try:
            return float(self.floor_box.text)
        except (TypeError, ValueError):
            return None

    @handle("floor_box", "change")
    def floor_box_change(self, **event_args):
        self._draw()

    @handle("free_box", "change")
    def free_box_change(self, **event_args):
        self._draw()

    def _draw(self, *args):
        """A little staircase: today, about halfway, the last day, after."""
        floor, last = self._floor(), str(self.dom_nodes["last_day"].value or "")
        price = self.it.get("price") or 0
        n = btm.days_left(last) if last else 0
        good = floor is not None and 1 <= floor < price and n > 0
        node = self.dom_nodes["steps"]
        node.hidden = not good
        if good:
            points = [("Today", btm.money(price), 1.0)]
            if n > 2:
                half = n // 2
                points.append((btm.day(btm.iso_day(half)), btm.money(int(price - (price - floor) * half / float(n) + 0.5)), 1 - (1 - floor / price) * half / n))
            points.append((btm.day(last), btm.money(floor), floor / price))
            if self.free_box.checked:
                points.append(("After", "Free", 0.06))
            node.innerHTML = "".join('<span style="--h:%d%%"><b>%s</b><i></i><small>%s</small></span>' % (max(6, h * 100), p, d) for d, p, h in points)

    def _send(self, *args):
        r = state.call("set_price_plan", self.it["key"], *args)
        if r is not None:
            self.raise_event("x-close-alert", value=True)

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        floor = self._floor()
        price = self.it.get("price") or 0
        self.error.visible = floor is None or not 1 <= floor < price
        self.error.text = "The lowest price has to be between $1 and %s." % btm.money(price)
        if not self.error.visible:
            self._send(floor, str(self.dom_nodes["last_day"].value or ""), bool(self.free_box.checked), btm.tz())

    @handle("stop_button", "click")
    def stop_button_click(self, **event_args):
        self._send()
