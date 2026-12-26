import json

from anvil import *
import anvil.js
import anvil.server
from anvil.js import window

from ._anvil_designer import SweepTemplate
from ... import btm, lifetime, state


class Sweep(SweepTemplate):
    """#sweep (members): a film or photos of a room -> one draft per thing -> the person's yes -> listings.
    The engine is BM.sweep in bm.js: film, photos and the detector stay on this device; this form only gets small
    pictures of the drafts, and uploads the ones that got a yes (upload_photo + create_listing, one by one).
    Without the detector (old browser, no connection) the same page works by tapping things in the picture."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        me = state.me() or {}
        ready = bool(me.get("adult") and me.get("spot"))
        self.alive, self.busy, self.drafts, self.posted = True, False, [], 0
        self.sheet: dict = {}   # view = BM.sweep's handle, once there are pictures
        self.need.visible, self.start.visible = not ready, ready
        self.work.visible = self.review.visible = self.after.visible = False
        self.dom_nodes["film_input"].addEventListener("change", self._chosen)
        self.dom_nodes["photo_input"].addEventListener("change", self._chosen)
        for name, f in (("x-show", self._show), ("x-crop", self._crop), ("x-no", self._no), ("x-cover", self._cover), ("x-changed", self._count)):
            self.rows.add_event_handler(name, f)
        self.sweep = {"used": 0, "free": 12, "unlocked": True}
        self.has_sale = False
        if ready:
            d = state.call("my_move")
            if d:
                self.sweep, self.has_sale = d["sweep"], bool(d["sale"])
        self.sale_box.visible = self.has_sale
        self._quota()

    def leave(self):
        self.alive = False
        if self.sheet:
            self.sheet["view"].close()

    def _quota(self):
        s = self.sweep
        left = max(0, s["free"] - s["used"])
        self.dom_nodes["quota"].textContent = "" if s["unlocked"] else (
            "%d of your %d free sweep items left. Snapping things one by one is always free." % (left, s["free"]))

    def film_click(self, event):
        self.dom_nodes["film_input"].click()

    def photos_click(self, event):
        self.dom_nodes["photo_input"].click()

    def again_click(self, event):
        self.after.visible, self.start.visible = False, True

    # ---- reading the room
    def _say(self, text, part):
        if self.alive:
            self.dom_nodes["work_text"].textContent = text
            self.dom_nodes["bar"].style.width = "%d%%" % int(part * 100)

    def _chosen(self, event):
        box = event.target
        if not getattr(box, "files").length or self.busy:
            return
        files = window.Array["from"](getattr(box, "files"))
        box.value = ""
        self.busy = True
        self.start.visible = self.after.visible = False
        self.work.visible = self.review.visible = True
        self.dom_nodes["lead"].hidden = True
        if not self.sheet:
            self.sheet["view"] = window.BM.sweep(self.dom_nodes["view"], self._from_view)
        self._say("Reading…", 0.02)
        try:
            r = json.loads(self.sheet["view"].open(files, self._say))
        except Exception as e:
            text = str(e).split("Error: ")[-1] or "That didn't work. Pick a few photos instead."
            state.toast(text, "error")
            self.work.visible = False
            self.review.visible, self.start.visible = bool(self.drafts), not self.drafts
            return
        finally:
            self.busy = False
        if not self.alive:
            return
        self.work.visible = False
        known = {d["id"]: d for d in self.drafts}
        self.drafts = [known.get(t["id"]) or dict(t, price="", yes=False, hint=None, state="") for t in r["things"]]
        self.eye = r["eye"]
        self._hints()
        self._rows()
        btm.dom(self).setAttribute("data-sweep", "ready")   # tests wait for this

    def _hints(self):
        ask = [d for d in self.drafts if d.get("hint") is None and d["name"]]
        if not ask:
            return
        try:
            r = anvil.server.call_s("price_hints", [d["name"] for d in ask])
        except Exception:
            return   # a price idea is a nicety
        for d, n in zip(ask, r.get("suggest") or []):
            d["hint"] = n or 0

    def _rows(self):
        self.rows.items = self.drafts
        n = len(self.drafts)
        self.dom_nodes["found"].textContent = (
            "%s. Say yes to what you want to sell." % (state.plural(n, "draft"))
            if n else "We didn't spot anything here. Tap a thing in the picture to add it." if self.eye
            else "The spotter didn't load, so tap the things in the picture yourself.")
        self._count()

    def _yeses(self):
        return [d for d in self.drafts if d.get("yes")]

    def _count(self, id=None, **event_args):
        n = len(self._yeses())
        self.post_button.text = "Put %s up for sale" % state.plural(n, "thing") if n else "Nothing picked yet"
        self.post_button.enabled = bool(n) and not self.busy
        if id is not None and self.sheet:
            d = self._find(id)
            if d:
                self.sheet["view"].name(id, d["name"])
                self.sheet["view"].yes(id, bool(d.get("yes")))

    def _find(self, id):
        return next((d for d in self.drafts if d["id"] == id), None)

    def _row(self, id):
        return next((c for c in self.rows.get_components() if getattr(c, "item")["id"] == id), None)

    # ---- the picture and the list keep each other up to date
    def _from_view(self, kind, id):
        if kind == "picked":
            row = self._row(id)
            if row is not None:
                btm.dom(row).scrollIntoView({"block": "center"})
                state.focus(row.name_box)
            return
        t = json.loads(self.sheet["view"].one(id))
        d = self._find(id)
        if d is None:
            self.drafts.insert(0, dict(t, price="", yes=False, hint=None, state=""))
            self._hints()
        else:
            d.update(src=t["src"], warn=t["warn"])
        self._rows()
        row = self._row(id)
        if row is not None and kind == "added":
            btm.dom(row).scrollIntoView({"block": "center"})
            state.focus(row.name_box)

    def _show(self, id, **event_args):
        self.sheet["view"].show(id)

    def _crop(self, id, **event_args):
        self.sheet["view"].edit(id)

    def _cover(self, id, **event_args):
        d = self._find(id)
        if d:
            t = json.loads(self.sheet["view"].cover(id, not d["cover"]))
            d.update(cover=t["cover"], src=t["src"])
            self._rows()

    def _no(self, id, **event_args):
        self.sheet["view"].remove(id)
        self.drafts = [d for d in self.drafts if d["id"] != id]
        self._rows()

    @handle("add_button", "click")
    def add_button_click(self, **event_args):
        if self.sheet:
            self.sheet["view"].add()

    # ---- posting what got a yes
    @handle("post_button", "click")
    def post_button_click(self, **event_args):
        todo = self._yeses()
        nameless = [d for d in todo if len(d["name"].strip()) < 2]
        if nameless:
            state.toast("One of them still needs a name.", "error")
            row = self._row(nameless[0]["id"])
            if row is not None:
                state.focus(row.name_box)
            return
        s = self.sweep
        if not s["unlocked"] and s["used"] + len(todo) > s["free"]:
            left = max(0, s["free"] - s["used"])
            if not left:
                lifetime.gate("Room sweep for the whole home")
                return
            if not confirm("%d more from sweeps %s free. Post the first %d now?" % (left, "is" if left == 1 else "are", left),
                           buttons=[("Not now", False), ("Post %d" % left, True)], role="app-dialog"):
                lifetime.gate("Room sweep for the whole home")
                return
            todo = todo[:left]
        self.busy, done = True, 0
        for i, d in enumerate(todo):
            if not self.alive:
                return
            self.post_button.enabled = False
            self.post_button.text = "Posting %d of %d…" % (i + 1, len(todo))
            row = self._row(d["id"])
            if row is not None:
                row.set_state("up")
            error, locked = self._post(d)
            if error:
                d["state"] = "err"
                if row is not None:
                    row.set_state("err")
                state.toast(error, "error")
                if locked:
                    self.sweep["unlocked"] = False
                    lifetime.gate("Room sweep for the whole home")
                break
            done += 1
            self.sweep["used"] += 1
            self.sheet["view"].remove(d["id"])
            self.drafts = [x for x in self.drafts if x["id"] != d["id"]]
        self.busy = False
        if not self.alive:
            return
        self.posted += done
        self._quota()
        self._rows()
        if done and not self._yeses():
            btm.confetti()
            self.review.visible, self.after.visible = False, True
            self.dom_nodes["after_title"].textContent = "%s for sale" % state.plural(self.posted, "thing")
            self.dom_nodes["after_text"].textContent = ("Next: share one link for all of it, and let prices come down until you leave."
                                                        if not self.has_sale else "They're on your moving sale page.")
            btm.dom(self.after).scrollIntoView({"block": "center"})

    def _post(self, d):
        """One draft: upload its picture, create the listing. Returns (message or None, locked)."""
        price = d.get("price")
        mode = "offer" if price in ("", None) else "price"
        try:
            pics = self.sheet["view"].upload(d["id"])
            up = anvil.server.call_s("upload_photo", pics.full, pics.thumb)
            if not up.get("ok"):
                return up.get("error"), False
            r = anvil.server.call_s("create_listing", d["name"].strip(), mode, None if mode == "offer" else float(price), "", [up["key"]],
                                    {"via": "sweep", "move": bool(self.has_sale and self.sale_box.checked)})
        except anvil.server.AppOfflineError:
            return "No connection. Your drafts are still here: try again.", False
        return (None, False) if r.get("ok") else (r.get("error"), bool(r.get("locked")))
