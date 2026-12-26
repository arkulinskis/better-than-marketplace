from anvil import *
from anvil.js import window

from ._anvil_designer import PosterTemplate
from ... import btm, lifetime, router, state

HINTS = {"poster": "Letter or A4. It shows your area, never your address. Prices can change, so people scan for today's.",
         "tags": "Eight to a page: cut them out and tape one on each thing. The code opens that thing.",
         "day": "For you, not for the wall: who comes when, for what, and how much they agreed to pay."}


class Poster(PosterTemplate):
    """#poster (members): paper for my moving sale: a lobby poster with a QR code (three designs, the first is free),
    price tags and the list of booked pick-ups (lifetime access). Always black on white, also from dark mode."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        d = state.call("my_move")
        self.d = d or {}
        ok = bool(d and d["sale"])
        self.missing.visible, self.bar.visible = not ok, ok
        self.kind, self.look, self.codes = "poster", "plain", {}
        if ok:
            self._draw()

    # ---- building the paper with real nodes (names are other people's words: never as HTML)
    def _el(self, tag, cls="", text=None, into=None):
        el = window.document.createElement(tag)
        el.className = cls
        if text is not None:
            el.textContent = text
        if into is not None:
            into.appendChild(el)
        return el

    def _qr(self, url, into):
        box = self._el("div", "bm-qr", into=into)
        if url not in self.codes:
            self.codes[url] = str(window.BM.qr(url))
        box.innerHTML = self.codes[url]   # our own SVG
        return box

    def _draw(self):
        for name, el in (("poster", self.k_poster), ("tags", self.k_tags), ("day", self.k_day)):
            el.classes["on"] = self.kind == name
        for name, el in (("plain", self.l_plain), ("photos", self.l_photos), ("tear", self.l_tear)):
            el.classes["on"] = self.look == name
        self.looks.visible = self.kind == "poster"
        self.dom_nodes["hint"].textContent = HINTS[self.kind]
        paper = self.dom_nodes["paper"]
        paper.replaceChildren()
        paper.className = "bm-paper bm-paper-" + self.kind + (" bm-look-" + self.look if self.kind == "poster" else "")
        getattr(self, "_" + self.kind)(paper)

    def _poster(self, paper):
        s, items = self.d["sale"], [i for i in self.d["items"] if i["status"] == "active"]
        spot = (state.me() or {}).get("spot") or {}
        self._el("p", "bm-p-kind", "Moving sale" if "moving" not in s["title"].lower() else "For sale", paper)
        self._el("h2", "bm-p-title", s["title"], paper)
        self._el("p", "bm-p-by", "Everything must go by " + btm.day(s["until"], True), paper)
        row = self._el("div", "bm-p-main", into=paper)
        if self.look == "photos":
            grid = self._el("div", "bm-p-photos", into=row)
            for i in [x for x in items if x.get("cover")][:6]:
                fig = self._el("figure", into=grid)
                img = self._el("img", into=fig)
                img.src, img.alt = btm.photo(i["cover"], True), ""
                self._el("figcaption", text="%s, %s" % (i["title"], btm.price(i)), into=fig)
        else:
            ul = self._el("ul", "bm-p-list", into=row)
            for i in items[:12]:
                li = self._el("li", into=ul)
                self._el("span", text=i["title"], into=li)
                self._el("b", text=btm.price(i), into=li)
            if len(items) > 12:
                self._el("li", "more", "and %d more" % (len(items) - 12), ul)
        side = self._el("div", "bm-p-side", into=row)
        self._qr(s["link"], side)
        self._el("p", text="Scan to see everything, today's prices and pick-up times.", into=side)
        if s["note"]:
            self._el("p", "bm-p-note", s["note"], paper)
        self._el("p", "bm-p-foot", " · ".join(x for x in (spot.get("label") or "", str(s["link"]).split("//")[-1]) if x), paper)
        if self.look == "tear":
            strips = self._el("div", "bm-p-strips", into=paper)
            for _ in range(8):
                st = self._el("div", into=strips)
                self._qr(s["link"], st)
                self._el("span", text=s["title"], into=st)

    def _tags(self, paper):
        for i in self.d["items"]:
            tag = self._el("div", "bm-p-tag", into=paper)
            words = self._el("div", into=tag)
            self._el("b", "bm-p-price", btm.price(i), words)
            self._el("span", text=i["title"], into=words)
            self._qr("%s/#item/%s" % (btm.origin(), i["key"]), tag)

    def _day(self, paper):
        booked = [x for x in self.d["slots"] if x.get("chat")]
        self._el("h2", "bm-p-title", "Who comes when", paper)
        if not booked:
            self._el("p", text="Nobody has booked a pick-up time yet.", into=paper)
            return
        table = self._el("table", into=paper)
        head = self._el("tr", into=self._el("thead", into=table))
        for w in ("", "When", "Who", "What", "Agreed", "Where"):
            self._el("th", text=w, into=head)
        body = self._el("tbody", into=table)
        for x in booked:
            tr = self._el("tr", into=body)
            self._el("td", "bm-p-box", "", tr)
            total = x.get("total")
            for v in (btm.when(x["start"]), x["buyer"], ", ".join(x["things"]), "" if total is None else btm.money(total), x["place"]):
                self._el("td", text=v, into=tr)

    # ---- choosing and printing
    def kind_click(self, event):
        self.kind = str(event.currentTarget.getAttribute("data-kind"))
        self._draw()

    def look_click(self, event):
        self.look = str(event.currentTarget.getAttribute("data-look"))
        self._draw()

    @handle("print_button", "click")
    def print_button_click(self, **event_args):
        """Everything can be looked at; printing the first poster design is free, the rest is part of lifetime access."""
        if (self.kind != "poster" or self.look != "plain") and not lifetime.gate({"tags": "Price tags", "day": "The pick-up list"}.get(self.kind, "More poster designs")):
            return
        window.print()
