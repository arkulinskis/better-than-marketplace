from anvil import *

from ._anvil_designer import ReportTemplate
from ... import state


class Report(ReportTemplate):
    """Report a listing (or a wanted note: fn="report_want") to the moderators. Closes with True when sent."""

    def __init__(self, key, fn="report_listing", title="Report this item", **properties):
        super().__init__(**properties)
        self._key, self._fn = key, fn
        self.title.text = title
        state.heading(self.title, 2)
        state.set_control_attr(self.details_box, "maxlength", "600")

    @handle("cancel_button", "click")
    def cancel_button_click(self, **event_args):
        self.raise_event("x-close-alert", value=False)

    @handle("send_button", "click")
    def send_button_click(self, **event_args):
        reason = "other"
        for rb in (self.r_prohibited, self.r_scam, self.r_offensive, self.r_wrong, self.r_other):
            if rb.selected:
                reason = rb.value
        self.send_button.enabled = False
        try:
            r = state.call(self._fn, self._key, reason, self.details_box.text or "")
        finally:
            self.send_button.enabled = True
        if r is not None:
            self.raise_event("x-close-alert", value=True)
