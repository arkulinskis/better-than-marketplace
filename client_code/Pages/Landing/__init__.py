from anvil import *
import anvil.server
from anvil.js import window

from ._anvil_designer import LandingTemplate
from ... import btm, state

# The app's video on the Addanapp YouTube channel (APP_MAKER/youtube/manifest.json), shown in the Watch section.
YT_VIDEO = "KQIVvAPHmTQ"
# The step-by-step how-to video (APP_MAKER/youtube/watch_both.py), the second frame in the Watch section.
YT_HOWTO = "NtaPOzF5fM8"


class Landing(LandingTemplate):
    """#landing (Persuade; also "How it works" for members): the furnished 3D room (tap a thing and it goes to
    the neighbour at the door, BMND.room in bm-nd.js; the same as buttons), the Watch section (the YouTube video), how it works, a live strip of what's for sale (server: browse),
    why it's better, features, questions. Static copy lives in the template."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        me = state.me()
        self.guest_cta.visible = self.band_guest.visible = not me
        self.member_cta.visible = self.band_member.visible = bool(me)
        self.dom_nodes["yt_cover"].addEventListener("click", self._play)
        self.dom_nodes["yt_cover_howto"].addEventListener("click", self._play_howto)
        make = getattr(window, "BMND", None)
        self.scene = make.room(self.dom_nodes["room"], self.dom_nodes["till"]) if make is not None else None
        self._load_live()

    def leave(self):
        if self.scene is not None:
            self.scene.dispose()

    def _load_live(self):
        try:
            d = anvil.server.call("browse", btm.opts(sort="near" if btm.where() else "new", limit=8))
        except Exception:
            self.live_panel.items, self.live_empty.visible = [], False
            return
        if d.get("origin"):
            self.live_where.text = "For sale near %s, closest first." % d["origin"]["label"]
        self.live_panel.items = d["items"]
        self.live_empty.visible = not d["items"]

    def _play(self, event):
        """Swap the video's cover for YouTube's player (privacy-enhanced); nothing loads from YouTube before this click."""
        self.dom_nodes["yt_frame"].innerHTML = (
            '<iframe src="https://www.youtube-nocookie.com/embed/' + YT_VIDEO + '?autoplay=1&rel=0&playsinline=1" '
            'title="Better Than Marketplace video" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" '
            'allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe>')


    def _play_howto(self, event):
        """Swap the how-to video's cover for YouTube's player (privacy-enhanced); nothing loads from YouTube before this click."""
        self.dom_nodes["yt_frame_howto"].innerHTML = (
            '<iframe src="https://www.youtube-nocookie.com/embed/' + YT_HOWTO + '?autoplay=1&rel=0&playsinline=1" '
            'title="Better Than Marketplace how-to video" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" '
            'allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe>')