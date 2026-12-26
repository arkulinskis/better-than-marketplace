from anvil import *
import anvil.js
import anvil.server
from anvil.js import window

from ._anvil_designer import SaleTemplate
from ... import btm, router, state


class Sale(SaleTemplate):
    """#sale/<key> (for everyone, no account needed to look): everything one person sells before they move, with the
    last pick-up day. Buyers tick several things and make one offer (Components/Bundle). Server: sale_page.
    /sale/<key> (server_code/SaleRoutes.py) is the same page with a link preview; that is the address to share."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        r = anvil.server.call("sale_page", args[0] if args else "", btm.opts())
        ok = bool(r.get("ok"))
        self.missing.visible, self.found.visible = not ok, ok
        if not ok:
            return
        s = self.sale = r["sale"]
        window.document.title = s["title"] + " · Better Than Marketplace"
        self.dom_nodes["title"].textContent = s["title"]
        self.dom_nodes["by"].textContent = "The last pick-up day has passed" if s["over"] else "Everything must go by " + btm.day(s["until"], True)
        self.dom_nodes["left"].textContent = "" if s["over"] else btm.left_text(s["until"])
        self.by_box.classes["over"] = s["over"]
        state.set_attr(self.seller_link, "href", router.href("seller", s["seller"]))
        anvil.js.get_dom_node(self.seller_link).textContent = s["name"]
        facts = [s["area"], btm.signals(s["signals"]), "%d left" % s["left"] + (", %d gone" % s["sold"] if s["sold"] else ""), "demo" if s["demo"] else ""]
        self.dom_nodes["facts"].textContent = " · " + " · ".join(f for f in facts if f)
        self.note_box.visible = bool(s["note"])
        self.dom_nodes["note"].textContent = s["note"]
        self.mine_link.visible = s["mine"]
        tip = ("This is what others see. Buyers can tick several things and send you one offer." if s["mine"] else
               "" if s["over"] or s["left"] < 1 else
               "Take several things and send one offer for the lot." + (" %s has %s to choose from." % (s["name"], state.plural(s["slots"], "pick-up time")) if s["slots"] else ""))
        self.dom_nodes["tip"].textContent = tip
        self.dom_nodes["tip"].hidden = not tip
        self.none.visible = not s["items"]
        self.bundle.load(s["items"], pick=not s["mine"] and not s["over"])

    @handle("share_button", "click")
    def share_button_click(self, **event_args):
        s = self.sale
        btm.share_link(s["title"], "%s: %s in %s, everything must go by %s." % (s["title"], state.plural(s["left"], "thing"), s["area"], btm.day(s["until"])), s["link"])
