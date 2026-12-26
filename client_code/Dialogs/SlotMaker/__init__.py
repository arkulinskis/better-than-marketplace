import json

from anvil import *
from anvil.js import window

from ._anvil_designer import SlotMakerTemplate
from ... import btm, state


class SlotMaker(SlotMakerTemplate):
    """Put out pick-up times: some days, from-until, one buyer every 30 minutes, one place. Server: add_slots.
    Closes with the server's reply ({slots}) or None."""

    def __init__(self, place="", last=None, **properties):
        super().__init__(**properties)
        state.heading(self.title, 2)
        self._pos = None
        self._on = set()
        me = state.me() or {}
        self._spot = me.get("spot")
        self.find_button.visible = bool(self._spot)
        self.results_box.visible = False
        self.results.add_event_handler("x-pick", self._picked)
        self.place_box.text = place
        state.set_control_attr(self.place_box, "maxlength", "120")
        node = self.dom_nodes["days"]
        count = 14 if not last else max(1, min(14, btm.days_left(last) + 1))
        late = window.Date().getHours() >= 19
        for i in range(count):
            b = window.document.createElement("button")
            b.className = "bm-day"
            b.setAttribute("type", "button")
            b.textContent = "Today" if i == 0 else "Tomorrow" if i == 1 else btm.day(btm.iso_day(i))
            b.setAttribute("data-i", str(i))
            b.setAttribute("aria-pressed", "false")
            b.addEventListener("click", self._day)
            node.appendChild(b)
            if i == (1 if late and count > 1 else 0):
                self._toggle(b)
        hours = [(window.Date(2000, 0, 1, h // 2, 30 * (h % 2)).toLocaleTimeString([], {"hour": "numeric", "minute": "2-digit"}), h) for h in range(14, 45)]
        self.from_box.items, self.to_box.items = hours[:-1], hours[1:]
        self.from_box.selected_value, self.to_box.selected_value = 34, 38   # 5 pm to 7 pm
        self.every_box.items = [("15 minutes", 15), ("30 minutes", 30), ("hour", 60)]
        self.every_box.selected_value = 30
        self._count()

    def _toggle(self, b):
        i = int(b.getAttribute("data-i"))
        self._on ^= {i}
        b.classList.toggle("on", i in self._on)
        b.setAttribute("aria-pressed", "true" if i in self._on else "false")

    def _day(self, event):
        self._toggle(event.currentTarget)
        self._count()

    def _starts(self):
        out, now = [], window.Date.now()
        step = int(self.every_box.selected_value or 30)
        for i in sorted(self._on):
            for m in range(int(self.from_box.selected_value or 0) * 30, int(self.to_box.selected_value or 0) * 30, step):
                d = window.Date()
                d.setDate(d.getDate() + i)
                d.setHours(m // 60, m % 60, 0, 0)
                if d.getTime() > now + 30 * 60000:
                    out.append(d.toISOString())
        return out

    def _count(self, **event_args):
        n = len(self._starts())
        self.save_button.text = "Add %d time%s" % (n, "" if n == 1 else "s") if n else "Add times"

    @handle("from_box", "change")
    def from_box_change(self, **event_args):
        self._count()

    @handle("to_box", "change")
    def to_box_change(self, **event_args):
        self._count()

    @handle("every_box", "change")
    def every_box_change(self, **event_args):
        self._count()

    @handle("find_button", "click")
    def find_button_click(self, **event_args):
        spot = self._spot or {}
        self.find_button.enabled = False
        try:
            found = json.loads(window.BTM.safeSpots(spot["lat"], spot["lng"]))
            self.results.items = found
            self.results_note.text = "Tap one to use it." if found else "Nothing close by on the map. Type a busy public place instead."
        except Exception:
            self.results_note.text = "The map service didn't answer. Type a busy public place instead."
        finally:
            self.find_button.enabled = True
        self.results_box.visible = True

    def _picked(self, place, **event_args):
        self.place_box.text = place.get("name") or place.get("kind") or ""
        self._pos = (place.get("lat"), place.get("lng"))
        self.results_box.visible = False

    @handle("place_box", "change")
    def place_box_change(self, **event_args):
        self._pos = None

    @handle("cancel_button", "click")
    def cancel_button_click(self, **event_args):
        self.raise_event("x-close-alert", value=None)

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        starts, place = self._starts(), (self.place_box.text or "").strip()
        problem = ("Pick a day and times that are still to come." if not starts else
                   "Say where to meet: a public place is best." if not place else
                   "That's more than 40 times. Pick fewer days." if len(starts) > 40 else "")
        self.error.text, self.error.visible = problem, bool(problem)
        if problem:
            return
        lat, lng = self._pos or (None, None)
        r = state.call("add_slots", starts, int(self.every_box.selected_value), place, lat, lng)
        if r is not None:
            state.toast("%d time%s added." % (r["added"], "" if r["added"] == 1 else "s"), "ok")
            self.raise_event("x-close-alert", value=r)
