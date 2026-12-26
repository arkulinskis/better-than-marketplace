# Better Than Marketplace

A local marketplace for adults where selling takes about 30 seconds: snap a photo with your phone, give it a name, done. No categories, no forms, no fees. Anyone can browse what neighbours sell, sorted by distance; members (18+, with a selling spot) post items, chat with buyers and sellers, save things they like, and mark items reserved or sold. Built on [Anvil](https://anvil.works).

- **App repo:** github.com/arkulinskis/better-than-marketplace (branch `master`). Anvil pulls `master`.
- **Live:** https://marketplace.arkvital.com

## What it does

**For everyone (no account needed):**
- **Landing page:** "Snap it. Name it. Sold.", a small 3D room whose things you can sell off (buttons beside it do the same), how it works, a live strip of what's for sale, "why it's better", FAQ.
- **Browse** (`#browse`, `#browse/<words>`): photo cards with price stickers, nearest first when a spot is known (the member's selling spot, or a spot picked in this browser: map, "use my location" or place search). Filters: Free, Under $20, New today; distance 1-25 km or anywhere; sort nearest / newest / cheapest; search; Show more.
- **Item** (`#item/<key>`): swipeable photos (tap to zoom), price, area + distance, a ~1 km circle on the map, the seller (member since, sold / for sale), the seller's note, safety tips, more from the seller, Share.
- **Seller page** (`#seller/<key>`): what they sell now and what they sold in the last 30 days, plus their pickup record ("Showed up to 7 of 7 pickups").
- Sign-up with email, password and **date of birth (18+ only)**, the feedback form, Privacy & Terms (`#legal`).

**For members:**
- **Sell** (`#sell`): first-time setup (18+ check if needed, "where do you sell from"), then a big camera button. Photos are shrunk on the phone and upload while you type; only a name is required, price is optional (or Free / Make an offer; quick $5-$100 chips, and a **price helper**: "Similar near you: 2 sold for $15-$40" from the app's own listings within 25 km, with a one-tap "Use $20"), note optional. Confetti, then "Snap the next thing" for rapid posting. `#sell/<key>` edits (photos, cover, name, price, note).
- **Chats** (`#messages`): one chat per item and buyer, quick replies ("Is it still available?", "Would you take $68?"), live updates every 4 s, unread badge on the Chats tab, All / Buying / Selling.
  - **Still-available auto-answer:** a new chat that opens with "Is this still available?" gets an instant note from the item's live status (for sale / reserved).
  - **Pickup plan:** propose a day, time and public place ("Find a safe spot nearby" lists police stations, libraries, metro stations and malls around the item, from OpenStreetMap); the other side confirms; On my way / Running late / Can't make it; afterwards "We met" / "They didn't show" builds each member's pickup record (sellers can mark the item sold right there).
- **My stuff** (`#mine`): for sale / reserved / sold with views and chats, one-tap Reserve / Sold / Back on sale, Bump to the top (once a day), edit, delete; Saved items (hearts).
- Save (heart) anywhere, report a listing, profile with selling spot and public page link.

**For somebody moving out** (one-time $5 for the extras, only once a Stripe key is set; everything above stays free):
- **Room sweep** (`#sweep`): film a room or pick photos; a detector on the phone (D-FINE-S, Apache 2.0, about 10.5 MB, loaded from the app on this page only) suggests one draft per thing with a cropped picture. Tap a thing yourself to add it, drag the frame to crop. People, pictures on the wall, screens and papers are covered. The film never leaves the device; only pictures of things with a yes are uploaded. 12 sweep items are free.
- **Moving sale** (`#move`; public page `#sale/<key>`, share link `/sale/<key>` with a preview): one page for everything with a last day, area only. Poster with a QR code, price tags and a pick-up list to print (`#poster/<key>`).
- **Falling prices**: today's price is worked out from the plan at every read, in the seller's time zone, never below the lowest price; buyers never get the plan. An agreed price in a chat stays.
- **Pick-up times**: the seller offers times, a buyer taps one, one winner per time. A no-show frees the thing after an hour of grace, when somebody next looks.
- **Bundle offer**: several things of one seller, one amount, one yes. What sells meanwhile is taken out and the buyer is asked again.
- **Give away** (`#giveaway`): free for a neighbour first, then places in Montréal that take donations (`client_code/places.py`, with the date they were read).

**Also new:** wanted notes (`#wanted`), "Will it fit?" for a door, stairs or a car in cm or inches (`#fit`, `#fit/<item>`), a link for a friend with the time and place of a meeting (`#meet/<token>`, ends after it), and pickups done plus usual reply time beside a name when there are enough of them.

**For admins** (`#admin`; your admin email (App Secret `admin_emails`) becomes an admin on first sign-in):
- **Overview:** people, items for sale, sold, chats, open reports, hidden items, new feedback.
- **Listings:** every listing (all / reported / hidden / sold, search), hide / show, delete.
- **Reports:** members' reports with the item; it's fine (un-hide) / hide it / delete it. Three open reports from different people hide an item automatically.
- **Feedback inbox:** New / Read / Done, private notes.
- **Users:** search, make admin, disable an account.
- **Demo data:** 8 fictional sellers around Montréal neighbourhoods with 26 listings (drawn pictures); remove or reload it.

## Setting it up in Anvil (once)

1. In the Anvil editor: **Create app → Clone from GitHub**, and paste `https://github.com/arkulinskis/better-than-marketplace`.
2. **Users** service: email + password and "Continue with Google", sign-up allowed (already set in `anvil.yaml`; check it).
3. Open the app in the editor. If it shows a **Schema Mismatch** alert, choose **"The schema of the source code is correct"** so Anvil creates the tables.
4. **Run** it and sign up with **your admin email** (App Secret `admin_emails`) straight away (that account becomes the admin).
5. **Publish** (Publish → public URL, or your own domain).

<!-- libraries:start -->
## Libraries and outside services

What this project uses besides its own code. Generated by `APP_MAKER/tools/libraries.py`; to change it, edit `APP_MAKER/libraries/catalog.py` and re-run the script.

| Name | How it gets in | Used here for |
|---|---|---|
| [Leaflet](https://leafletjs.com) 1.9.4 | Loaded from a CDN | A light, simple interactive map: pan, zoom, pins and pop-ups. |
| [Nominatim](https://nominatim.org) | Outside web service | OpenStreetMap's address search: turns an address into a map position, and back. |
| [OpenStreetMap tiles](https://operations.osmfoundation.org/policies/tiles/) | Outside web service | The free map pictures behind the Leaflet maps. |
| [Overpass API](https://wiki.openstreetmap.org/wiki/Overpass_API) | Outside web service | Asks OpenStreetMap questions like "every café within 500 m of here". |
| [YouTube embeds](https://developers.google.com/youtube/player_parameters) | Outside web service | Plays a YouTube video inside the page (the privacy-friendlier youtube-nocookie address). |
| [Google Fonts](https://fonts.google.com) | Loaded from a CDN | Bricolage Grotesque, Inter |

**Built into the browser:** Canvas 2D, Geolocation, Web Share, localStorage, Clipboard, File downloads (Blob).

**Anvil platform:** Anvil, Anvil Data Tables, Anvil JS bridge (anvil.js), Anvil Secrets, Anvil Users, Anvil Email, Anvil Google service, Anvil HTTP, Anvil timezones (anvil.tz).

**Build and test tools (not shipped):** axe-core, Node.js, Headless Chrome (DevTools Protocol), PyYAML.

<!-- libraries:end -->

## Working on it

See `.claude/skills/betterthanmarketplace/SKILL.md`. In short:

```
python -I tools/check.py --ui                    # syntax, server tests, headless UI tests → ALL CHECKS PASSED
python -I tools/preview/devserver.py 8765        # the app on in-memory data: http://localhost:8765/  (?as=ana#browse, ?as=admin#admin)
python tools/deploy.py                           # dry run (needs PyYAML, so no -I)
python tools/deploy.py --push "Message"          # deploy: commit + push to GitHub, Anvil pulls it
```

## Project layout

```
web/            the interface: core.js/core.css (shared engine + design tokens), app.js (header, footer), pages/*.html
client_code/    Main.py (the only Anvil form: bridge to the server, sign-in), legal.py
server_code/    common.py, Accounts.py, Feedback.py, Admin.py, DemoData.py, legal_server.py, and the app's own modules
assets/         icon.svg + generated PNG icons, pictures (served at _/theme/<name>)
tools/          sync_to_anvil.py (settings + table schema), deploy.py, check.py, preview/ (dev server, UI tests, screenshots), testing/
```
