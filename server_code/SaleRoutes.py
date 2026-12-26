"""/sale/<key>: a moving sale as a plain web page.

The app's own addresses (#sale/...) can't have a link preview: a building's group chat only sees what the server sends.
This page carries the title, the picture and the deadline for the preview, lists the things for people without
JavaScript, and takes everybody else straight to the app's #sale/<key>. Public facts only (Moves.public_sale).
"""
import html

import anvil
import anvil.server

from . import common as C
from . import Moves

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def day_text(iso):
    d = C.parse_day(iso)
    return "%s %d" % (MONTHS[d.month - 1], d.day) if d else ""


def price_text(it):
    if it["status"] == "sold":
        return "Sold"
    if it["price_mode"] == "free":
        return "Free"
    if it["price_mode"] == "offer" or it["price"] is None:
        return "Make an offer"
    return ("$%d" if it["price"] == int(it["price"]) else "$%.2f") % it["price"]


def page(key, origin):
    """(status, html) for one sale."""
    e = lambda v: html.escape(str(v or ""), quote=True)  # noqa: E731
    d = Moves.public_sale(key)
    if d is None:
        return 404, ("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Not found</title>"
                     "<body style='font:18px system-ui;padding:40px'><h1>This moving sale is over</h1><p><a href='%s/'>See what neighbours sell</a></p>" % e(origin))
    there = [it for it in d["items"] if it["status"] != "sold"]
    cover = next((it["cover"] for it in there if it["cover"]), None)
    image = "%s/_/api/photo?k=%s" % (origin, cover) if cover and not d["demo"] else origin + "/_/theme/og-image.png"
    where = " in " + d["area"] if d["area"] else ""
    n = len([it for it in there if it["status"] == "active"])
    if d["over"]:
        about = "This moving sale%s is over." % where
    else:
        about = "%d thing%s to pick up%s by %s: %s." % (n, "" if n == 1 else "s", where, day_text(d["until"]),
                                                       ", ".join("%s (%s)" % (it["title"], price_text(it)) for it in there[:4]) or "come back soon")
    app = "%s/#sale/%s" % (origin, key)
    rows = "".join("<li><b>%s</b> %s%s</li>" % (e(it["title"]), e(price_text(it)), " (reserved)" if it["status"] == "reserved" else "") for it in d["items"])
    return 200, """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(title)s</title><meta name="description" content="%(about)s"><meta name="robots" content="noindex">
<meta property="og:type" content="website"><meta property="og:site_name" content="Better Than Marketplace"><meta property="og:title" content="%(title)s">
<meta property="og:description" content="%(about)s"><meta property="og:url" content="%(url)s"><meta property="og:image" content="%(image)s">
<meta name="twitter:card" content="summary_large_image">
<script>location.replace(%(app_js)s)</script>
<style>body{font:18px/1.5 system-ui,sans-serif;margin:0;background:#fff7ec;color:#1e1a16}main{max-width:640px;margin:auto;padding:32px 20px}
a{color:#bf3a1a}li{margin:6px 0}.go{display:inline-block;background:#ff5a36;color:#1e1a16;border:2px solid #1e1a16;border-radius:99px;padding:12px 20px;font-weight:700;text-decoration:none}</style>
</head><body><main><h1>%(title)s</h1><p>%(about)s</p><p><a class="go" href="%(app)s">See the photos</a></p><ul>%(rows)s</ul></main></body></html>""" % {
        "title": e(d["title"]), "about": e(about), "url": e("%s/sale/%s" % (origin, key)), "image": e(image), "app": e(app),
        "app_js": '"%s"' % e(app), "rows": rows}


ROUTE = getattr(anvil.server, "route", None)
if ROUTE:
    @ROUTE("/sale/:key")
    def moving_sale(key="", **params):
        status, text = page(key, (anvil.server.get_app_origin() or "").rstrip("/"))
        return anvil.server.HttpResponse(status, anvil.BlobMedia("text/html; charset=utf-8", text.encode("utf-8")),
                                         headers={"Cache-Control": "public, max-age=300"})
