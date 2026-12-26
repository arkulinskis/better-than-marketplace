"""What lifetime access means in THIS app (Lifetime.py is the same in every app; this file is the app's own).

    APP_NAME   shown on the offer and on the Stripe receipt
    FREE       what everyone gets (shown on the offer, so people see what they keep)
    PAID       what the one-time price unlocks (shown on the offer); keep each line short
    PRICE      the one-time price in US dollars
    CAPS       fair-use limits for lifetime buyers per month, e.g. {"scans": 20} (check with Lifetime.within_cap)
    FREE_CAPS  the same limits for free users, e.g. {"scans": 3}
Written by tools/lifetime_rollout.py from APP_MAKER/money/lifetime/plan.json; edit freely afterwards.
"""
APP_NAME = "Better Than Marketplace"
FREE = [
    "Sell as much as you like, no fees and no ads",
    "Your moving sale page, its link and a poster with a QR code",
    "Falling prices per item, pick-up times, bundle offers, wanted posts, \"Will it fit?\"",
    "Everything that keeps you safe",
    "12 things from room sweeps",
]
PAID = [
    "Room sweep for the whole home, without the limit of 12",
    "One tap that brings every price down by moving day",
    "Printed price tags with a QR code for every item",
    "Two more poster designs, and a pick-up sheet for the day",
]
PRICE = 5
CAPS = {}
FREE_CAPS = {}
