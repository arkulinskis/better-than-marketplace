from anvil import *
import anvil.js
import anvil.server
from anvil.js import window

from ._anvil_designer import MoveTemplate
from ... import btm, lifetime, router, state


class Move(MoveTemplate):
    """#move (members): run a moving sale. Its page, last day, things, falling prices for all of it, pick-up times.
    Server: my_move, save_move, move_items, end_move, plan_home (Moves.py), slots (Slots.py)."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.saving = False
        self.d: dict = {}
        self.scene = None
        self.editing = False
        self.rows.add_event_handler("x-changed", self._reload)
        self.rows.add_event_handler("x-out", self._out)
        self.slots.add_event_handler("x-slots", self._slots)
        self.percent_box.items = [("%d%% of the price" % n, n) for n in (70, 60, 50, 40, 30)]
        self.percent_box.selected_value = 50
        state.set_control_attr(self.title_box, "maxlength", "60")
        state.set_control_attr(self.note_box, "maxlength", "400")
        me = state.me() or {}
        ready = bool(me.get("adult") and me.get("spot"))
        self.need.visible = not ready
        if not ready:
            self.running.visible = self.form.visible = self.body.visible = False
            return
        self._reload()

    def leave(self):
        if self.scene is not None:
            self.scene.dispose()
            self.scene = None

    def _reload(self, **event_args):
        d = state.call("my_move")
        if d is not None:
            self._draw(d)

    def _draw(self, d):
        self.d = d
        s, items = d["sale"], d["items"]
        self.intro.visible, self.running.visible, self.body.visible = s is None, s is not None, s is not None
        self.form.visible = s is None or self.editing
        if self.form.visible:
            self._fill()
        if s is None:
            return
        left = len(items)
        self.dom_nodes["title"].textContent = s["title"]
        self.dom_nodes["by"].textContent = "Your last day has passed" if s["over"] else "Everything out by " + btm.day(s["until"], True)
        self.dom_nodes["left"].textContent = "" if s["over"] else btm.left_text(s["until"])
        self.by_box.classes["over"] = s["over"]
        score = ["%d to go" % left, "%d gone" % len(d["sold"])]
        if d["earned"]:
            score.append(btm.money(d["earned"]) + " so far")
        if s["views"]:
            score.append(state.plural(s["views"], "visit"))
        self.dom_nodes["score"].textContent = " · ".join(score)
        state.set_attr(self.poster_link, "href", router.href("poster", s["key"]))
        state.set_attr(self.see_link, "href", router.href("sale", s["key"]))
        self.dom_nodes["items_title"].textContent = "In your sale" if left else "What goes?"
        self.rows.items = [dict(i, _until=s["until"]) for i in items]
        self.nothing.visible = not left
        self.outside_box.visible = bool(d["outside"])
        n = len(d["outside"])
        self.dom_nodes["outside_text"].textContent = "%s for sale %s on this page." % (state.plural(n, "other thing"), "isn't" if n == 1 else "aren't")
        self.outside_button.text = "Put it in too" if n == 1 else "Put them in too"
        can_plan = [i for i in items if i["status"] == "active" and i["price_mode"] == "price" and not i.get("plan")]
        self.plan_box.visible = bool(can_plan) and not s["over"]
        self.dom_nodes["plan_hint"].textContent = "Setting a falling price on one thing is free. All of them in one tap is part of lifetime access." if lifetime.badge() else "%s will start today." % state.plural(len(can_plan), "thing")
        self._slots(d["slots"])
        self._room(items, d["sold"])

    def _slots(self, slots, **event_args):
        self.d["slots"] = slots
        self.slots.items = slots
        self.dom_nodes["slots_text"].textContent = ("Buyers pick one with a tap. If somebody doesn't show up, the thing goes back on sale by itself an hour later." if slots else
                                                    "Put out a few times and buyers pick one with a tap, instead of ten messages each.")

    def _room(self, items, sold):
        """The 3D room next to the title: my own things in it, the sold ones gone."""
        make = getattr(window, "BMND", None)
        if make is None:
            return
        self.leave()
        things = [{"title": i["title"], "tag": btm.price(i), "held": bool(i.get("held")), "size": i.get("size")} for i in items[:14]]
        self.scene = make.mine(self.dom_nodes["scene"], btm.js(things))

    # ---- the page's own text
    def _fill(self):
        s = self.d["sale"]
        box = self.dom_nodes["until"]
        box.min, box.max = btm.iso_day(0), btm.iso_day(180)
        box.value = s["until"] if s else btm.iso_day(14)
        self.title_box.text = s["title"] if s else ""
        self.note_box.text = s["note"] if s else ""
        n = len(self.d["outside"])
        self.all_box.visible = s is None and n > 0
        self.all_box.text = "Put in the %s I already sell" % (state.plural(n, "thing") if n > 1 else "thing")
        self.save_button.text = "Save" if s else "Make the page"
        self.cancel_button.visible = s is not None

    def edit_click(self, event):
        self.editing = not self.editing
        self._draw(self.d)
        if self.editing:
            btm.dom(self.form).scrollIntoView({"block": "center"})

    @handle("cancel_button", "click")
    def cancel_button_click(self, **event_args):
        self.editing = False
        self._draw(self.d)

    def form_submit(self, event):
        event.preventDefault()
        self._save()

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        self._save()

    def _save(self):
        if self.saving:   # a button in a form sends the click and the form
            return
        self.saving = True
        fresh = self.d["sale"] is None
        self.save_button.enabled = False
        try:
            d = state.call("save_move", self.title_box.text or "", str(self.dom_nodes["until"].value or ""), self.note_box.text or "", btm.tz(),
                           bool(fresh and self.all_box.visible and self.all_box.checked))
        finally:
            self.save_button.enabled = True
            self.saving = False
        if d is not None:
            self.editing = False
            state.toast("Your page is ready." if fresh else "Saved.", "ok")
            self._draw(d)
            window.scrollTo(0, 0)

    # ---- the things in it
    def _out(self, key, **event_args):
        d = state.call("move_items", [key], False)
        if d is not None:
            state.toast("Out of the moving sale. It stays for sale.")
            self._draw(d)

    @handle("outside_button", "click")
    def outside_button_click(self, **event_args):
        d = state.call("move_items", [i["key"] for i in self.d["outside"]], True)
        if d is not None:
            self._draw(d)

    @handle("plan_button", "click")
    def plan_button_click(self, **event_args):
        if not lifetime.gate("Falling prices for the whole home"):
            return
        d = state.call("plan_home", int(self.percent_box.selected_value or 50), bool(self.free_box.checked), btm.tz())
        if d is not None:
            state.toast("%s now %s down." % (state.plural(d["planned"], "price"), "comes" if d["planned"] == 1 else "come"), "ok")
            self._draw(d)

    @handle("slot_button", "click")
    def slot_button_click(self, **event_args):
        from ...Dialogs.SlotMaker import SlotMaker
        before = self.d["slots"]
        r = alert(SlotMaker(place=before[-1]["place"] if before else "", last=self.d["sale"]["until"]), buttons=[], role="app-dialog", dismissible=True)
        if r:
            self._slots(r["slots"])

    @handle("share_button", "click")
    def share_button_click(self, **event_args):
        s = self.d["sale"]
        btm.share_link(s["title"], "%s: everything must go by %s." % (s["title"], btm.day(s["until"])), s["link"])

    @handle("end_button", "click")
    def end_button_click(self, **event_args):
        if confirm("The link stops working. Things you haven't sold stay for sale by themselves.", title="End the moving sale?",
                   buttons=[("Keep it", False), ("End it", True)], role="app-dialog"):
            d = state.call("end_move")
            if d is not None:
                self.leave()
                self._draw(d)
