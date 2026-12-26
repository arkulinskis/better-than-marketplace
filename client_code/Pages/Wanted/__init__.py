from anvil import *
import anvil.server

from ._anvil_designer import WantedTemplate
from ... import btm, router, state


class Wanted(WantedTemplate):
    """#wanted (for everyone): notes from neighbours who look for something, closest first. Members pin their own and
    answer with something they sell, which opens a chat. Server: Wants.py."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.posting = False
        state.set_control_attr(self.title_box, "maxlength", "60")
        state.set_control_attr(self.note_box, "maxlength", "300")
        state.set_control_attr(self.max_box, "min", "0")
        state.set_control_attr(self.max_box, "inputmode", "decimal")
        for panel in (self.mine, self.rows):
            panel.add_event_handler("x-have", self._have)
            panel.add_event_handler("x-report", self._report)
            panel.add_event_handler("x-close", self._close)
        self._load()

    def _load(self):
        r = anvil.server.call("list_wants", btm.opts())
        self.mine_box.visible, self.mine.items = bool(r["mine"]), r["mine"]
        self.rows.items = r["wants"]
        self.nothing.visible = not r["wants"]
        where = r.get("origin")
        self.dom_nodes["near_title"].textContent = "Wanted near " + where["label"] if where and where.get("label") else "Wanted nearby"

    def _joined(self):
        if not state.me():
            btm.remember_here()
            state.toast("Join (it's free) first.")
            router.go("auth", "signup")
            return False
        return bool((state.me() or {}).get("adult") or btm.age_gate())

    def form_submit(self, event):
        event.preventDefault()
        self._post()

    @handle("post_button", "click")
    def post_button_click(self, **event_args):
        self._post()

    def _post(self):
        if self.posting:   # the button and Enter both end here, and a button in a form sends both
            return
        self.posting = True
        try:
            self._post_note()
        finally:
            self.posting = False

    def _post_note(self):
        if len((self.title_box.text or "").strip()) < 2:
            state.focus(self.title_box)
            state.toast("Say what you're looking for.")
            return
        if not self._joined():
            return
        if not (state.me() or {}).get("spot") and not btm.edit_spot(buying=True):
            return
        self.post_button.enabled = False
        try:
            r = state.call("post_want", self.title_box.text, self.max_box.text, self.note_box.text or "")
        finally:
            self.post_button.enabled = True
        if r is not None:
            self.title_box.text = self.note_box.text = self.max_box.text = ""
            state.toast("Pinned. Answers come to your chats.", "ok")
            self._load()

    def _have(self, want, **event_args):
        if not self._joined():
            return
        from ...Dialogs.PickMine import PickMine
        key = alert(PickMine("Which one do you have?", "%s is looking for \u201c%s\u201d. Your answer opens a chat about the thing you pick." % (want["name"], want["title"])),
                    buttons=[], role="app-dialog", dismissible=True)
        if key:
            r = state.call("answer_want", want["key"], key)
            if r is not None:
                router.go("messages", r["chat"])

    def _report(self, want, **event_args):
        from ...Dialogs.Report import Report
        if alert(Report(want["key"], fn="report_want", title="Report this note"), buttons=[], role="app-dialog", dismissible=True):
            state.toast("Thanks. We'll take a look.", "ok")
            self._load()

    def _close(self, want, **event_args):
        if state.call("close_want", want["key"]) is not None:
            state.toast("Taken down.", "ok")
            self._load()
