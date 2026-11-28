#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Washmen: what the fleet can physically do, from the outside.

    python capacity_model.py

Everything below is estimated from numbers Washmen themselves publish, plus one
dated press figure. No internal data. The point is not to be right to the item; it
is to bound the operation, find which assumption the answer actually turns on, and
arrive with a number worth correcting.

STATED INPUTS (sources in SOURCES.md):
    100 vans                         Washmen job advert (Operations Associate)
    600+ people                      same
    4 facilities, 50,000+ sq ft      same. NOTE: their App Store listing instead says
                                     "our 45,000 ft facility", singular. The two
                                     public statements disagree; see SOURCES.md.
    06:45 to 21:45, 7 days           Google Business Profile (15.0 hours)
    "25/Mins Home Pickup"            their own Google Business listing title. The App
                                     Store listing separately promises "same-day
                                     pickup - as quick as 30 minutes".
    ~3,000 items/day                 Zawya, 2017. Nine years old; used only as a floor.

The model is deliberately a van-hours model. In a pickup-and-delivery laundry the
plant can be bought and staffed, but the fleet is the hard constraint and the
25-minute promise is what prices it.
"""

import itertools

# ----------------------------------------------------------------------------
# Inputs. Point estimate first, then the range the sensitivity sweeps.
# ----------------------------------------------------------------------------
VANS = 100
WINDOW_H = 15.0                       # 06:45-21:45, Google Business Profile
STAFF = 600
SQFT = 50000
ITEMS_DAY_2017 = 3000

# Ranges for the sweep
UTILISATION = [0.55, 0.70, 0.85]      # share of the window a van is actually on route
MIN_PER_STOP = [12, 18, 25]           # drive + park + doorstep handover, Dubai traffic
STOPS_PER_ORDER = 2                   # one pickup, one delivery
ITEMS_PER_ORDER = [6, 10, 16]


def stops_per_van_day(util, min_per_stop):
    return (WINDOW_H * 60 * util) / min_per_stop


def main():
    print("=" * 78)
    print("WASHMEN FLEET CAPACITY, ESTIMATED FROM PUBLIC NUMBERS")
    print("=" * 78)
    print("Fixed: %d vans, %.1f h window, %d staff, %s sq ft stated across 4 sites"
          % (VANS, WINDOW_H, STAFF, format(SQFT, ",")))

    # --- point estimate ------------------------------------------------------
    util, mps, ipo = 0.70, 18, 10
    s_van = stops_per_van_day(util, mps)
    stops = s_van * VANS
    orders = stops / STOPS_PER_ORDER
    items = orders * ipo
    print("\n--- POINT ESTIMATE (util %.0f%%, %d min/stop, %d items/order) -------------"
          % (util * 100, mps, ipo))
    print("  stops per van per day      %8.1f" % s_van)
    print("  stops per day, whole fleet %8.0f" % stops)
    print("  ORDERS per day             %8.0f" % orders)
    print("  items per day              %8.0f" % items)
    print("  items per staff member/day %8.1f" % (items / STAFF))
    print("  sq ft per daily item       %8.2f" % (SQFT / items))
    print("  vs the 2017 press figure of %s items/day: %.1fx"
          % (format(ITEMS_DAY_2017, ","), items / ITEMS_DAY_2017))

    # --- sensitivity ---------------------------------------------------------
    print("\n--- SENSITIVITY: ORDERS PER DAY ----------------------------------------")
    print("  util  min/stop   stops/van   orders/day")
    results = []
    for u, m in itertools.product(UTILISATION, MIN_PER_STOP):
        sv = stops_per_van_day(u, m)
        o = sv * VANS / STOPS_PER_ORDER
        results.append(o)
        print("  %4.0f%%  %7d   %9.1f   %10.0f" % (u * 100, m, sv, o))
    lo, hi = min(results), max(results)
    print("\n  Orders per day plausibly %s to %s. The spread is %.1fx, and almost all"
          % (format(int(lo), ","), format(int(hi), ","), hi / lo))
    print("  of it comes from minutes-per-stop, not from utilisation.")

    # --- what the promise costs ---------------------------------------------
    print("\n--- WHAT THE 25-MINUTE PICKUP PROMISE COSTS ----------------------------")
    print("  A tight pickup promise is a route-density tax: you cannot batch stops that")
    print("  must each be served within 25 minutes of the tap. Holding utilisation at")
    print("  70%, every minute added or removed per stop moves daily order capacity by:")
    base = stops_per_van_day(0.70, 18) * VANS / STOPS_PER_ORDER
    for m in (14, 16, 18, 20, 22):
        o = stops_per_van_day(0.70, m) * VANS / STOPS_PER_ORDER
        print("     %2d min/stop -> %6.0f orders/day   (%+.0f vs the %d-min base)"
              % (m, o, o - base, 18))
    d16 = stops_per_van_day(0.70, 16) * VANS / STOPS_PER_ORDER
    d20 = stops_per_van_day(0.70, 20) * VANS / STOPS_PER_ORDER
    print("\n  Two minutes per stop is worth about %.0f orders a day, roughly %.0f%% of"
          % ((d16 - d20) / 2, 100 * ((d16 - d20) / 2) / base))
    print("  the base. That is the prize for anything that shortens a doorstep handover")
    print("  or improves routing, and the cost of anything that lengthens it.")

    # --- what would falsify this --------------------------------------------
    print("\n--- WHAT WOULD PROVE THIS WRONG ----------------------------------------")
    print("  1. Vans are not one-driver or do not run the full window.")
    print("  2. Pickup and delivery are routinely combined in one stop, which would")
    print("     halve stops per order and roughly double the order estimate.")
    print("  3. A large share of volume is B2B or hotel contract work moved in bulk,")
    print("     which never touches a 25-minute consumer promise.")
    print("  4. Lockers, building concierges or retail drop-off carry consumer volume")
    print("     the van model never sees.")
    print("  Any one of these changes the answer by more than the whole sensitivity")
    print("  range above, which is exactly why these are the questions to ask rather")
    print("  than numbers to assert.")
    print("=" * 78)


if __name__ == "__main__":
    main()
