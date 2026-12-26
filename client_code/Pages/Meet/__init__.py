from anvil import *
import anvil.server

from ._anvil_designer import MeetTemplate
from ... import btm, state


class Meet(MeetTemplate):
    """#meet/<token> (for the friend somebody sent it to): first name, time and place of one confirmed meeting. Ends
    three hours after it. Nothing about the item, the other person or where anybody is now. Server: meet_page."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        r = anvil.server.call("meet_page", args[0] if args else "")
        ok = bool(r.get("ok"))
        on = ok and r.get("state") == "on"
        self.on.visible, self.off.visible = on, not on
        if not on:
            self.dom_nodes["off_title"].textContent = "No meeting right now" if ok else "This link has ended"
            self.dom_nodes["off_text"].textContent = ("%s's plan changed and isn't agreed yet. Ask them." % r["name"]) if ok else "Links like this stop three hours after the meeting, or when the person switches them off."
            return
        self.dom_nodes["title"].textContent = "%s is meeting somebody" % r["name"]
        self.dom_nodes["when"].textContent = btm.when(r["at"])
        self.dom_nodes["place"].textContent = r["place"]
        self.map_link.visible = r.get("lat") is not None
        if r.get("lat") is not None:
            state.set_attr(self.map_link, "href", "https://www.openstreetmap.org/?mlat=%s&mlon=%s#map=17/%s/%s" % (r["lat"], r["lng"], r["lat"], r["lng"]))
        self.dom_nodes["ends"].textContent = "This page ends %s." % btm.when(r["ends"])
