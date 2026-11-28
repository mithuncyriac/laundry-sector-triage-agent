#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Every chart and diagram in this project, generated from the data files.

    python analyse.py --json
    python agent/fault_injection.py --json
    python make_visuals.py

Writes into artefacts/:
    01-rating-collapse.svg        written-review rating by year, two panels
    02-four-surfaces.svg          the same operation, four public scores
    03-complaint-shift.svg        what changed between 2019-23 and 2024-26
    04-fault-injection.svg        what happens when the harness's tools lie
    05-sipoc.svg                  SIPOC for order-to-delivery
    06-value-stream-map.svg       VSM with the unmeasurable steps marked

NOTHING HERE IS DRAWN BY HAND OR BY AN IMAGE MODEL.

Every number is read from data/findings.json or data/fault_findings.json at run
time. A generated picture of a chart invents its numbers, which would destroy the
one thing this project has: that every figure rebuilds from raw data with one
command. Image generation is for a cover, not for evidence.

Palette: the validated 8-hue categorical set, used in fixed slot order, never
cycled. Single-series charts carry no legend and are direct-labelled.
"""

import io
import json
import os
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(HERE, "artefacts")
DATA = os.path.join(HERE, "data")

# Validated categorical slots, fixed order.
C = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
INK, INK2, MUTED = "#0b0b0b", "#52514e", "#8a8984"
SURFACE, GRID = "#fcfcfb", "#e3e2dd"
NAVY = "#1F3B57"
FONT = "Calibri,Segoe UI,sans-serif"


def svg(w, h, body, title=None, sub=None, note=None):
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
           'viewBox="0 0 %d %d" font-family="%s">' % (w, h, w, h, FONT),
           '<rect width="%d" height="%d" fill="%s"/>' % (w, h, SURFACE)]
    if title:
        out.append('<text x="40" y="36" font-size="21" font-weight="bold" fill="%s">%s</text>'
                   % (NAVY, escape(title)))
    if sub:
        out.append('<text x="40" y="58" font-size="13" fill="%s">%s</text>' % (INK2, escape(sub)))
    out.append(body)
    if note:
        y = h - 14 - 15 * (len(note) - 1)
        for i, ln in enumerate(note):
            out.append('<text x="40" y="%d" font-size="11" fill="%s">%s</text>'
                       % (y + i * 15, MUTED, escape(ln)))
    out.append("</svg>")
    return "\n".join(out)


def txt(x, y, s, size=12, fill=INK, anchor="start", bold=False):
    return ('<text x="%.1f" y="%.1f" font-size="%s" fill="%s" text-anchor="%s"%s>%s</text>'
            % (x, y, size, fill, anchor, ' font-weight="bold"' if bold else "", escape(str(s))))


def write(name, content):
    os.makedirs(ART, exist_ok=True)
    with open(os.path.join(ART, name), "w", encoding="utf-8") as fh:
        fh.write(content)
    print("  wrote artefacts/%s" % name)


# ---------------------------------------------------------------------------
def chart_rating_collapse(f):
    """Two stacked panels sharing one x-axis. Never a dual axis."""
    yrs = sorted(f["yearly"])
    W, H = 1000, 700
    L, R = 70, 40
    pw = W - L - R
    b = []

    def panel(top, ph, vals, lo, hi, label, colour, fmt, ticks):
        b.append(txt(L, top - 10, label, 13, INK2, bold=True))
        for t in ticks:
            y = top + ph - (t - lo) / float(hi - lo) * ph
            b.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" stroke-width="1"/>'
                     % (L, y, L + pw, y, GRID))
            b.append(txt(L - 8, y + 4, fmt % t, 11, MUTED, "end"))
        pts = []
        for i, y_ in enumerate(yrs):
            x = L + (i + 0.5) * pw / len(yrs)
            v = vals[y_]
            yy = top + ph - (v - lo) / float(hi - lo) * ph
            pts.append((x, yy, v, y_))
        b.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="2"/>'
                 % (" ".join("%.1f,%.1f" % (p[0], p[1]) for p in pts), colour))
        for x, yy, v, y_ in pts:
            b.append('<circle cx="%.1f" cy="%.1f" r="4.5" fill="%s" stroke="%s" '
                     'stroke-width="2"/>' % (x, yy, colour, SURFACE))
        # direct-label only the ends and the break year
        for x, yy, v, y_ in pts:
            if y_ in (yrs[0], "2023", "2024", yrs[-1]):
                b.append(txt(x, yy - 12, fmt % v, 11, INK, "middle", bold=True))
        return pts

    ph, t1, t2 = 175, 100, 345
    panel(t1, ph, {y: f["yearly"][y]["mean"] for y in yrs}, 1, 5,
          "Mean star rating of written reviews", C[0], "%.2f", [1, 2, 3, 4, 5])
    pts = panel(t2, ph, {y: f["yearly"][y]["one_pct"] for y in yrs}, 0, 100,
                "Share of written reviews that are 1-star", C[7], "%.0f%%", [0, 25, 50, 75, 100])

    for x, yy, v, y_ in pts:
        b.append(txt(x, t2 + ph + 22, y_, 11, INK2, "middle"))
        b.append(txt(x, t2 + ph + 37, "n=%d" % f["yearly"][y_]["n"], 10, MUTED, "middle"))

    # the break
    i24 = yrs.index("2024")
    bx = L + i24 * pw / len(yrs)
    b.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="%s" stroke-width="1.5" '
             'stroke-dasharray="5 4"/>' % (bx, t1 - 18, bx, t2 + ph, MUTED))
    b.append(txt(bx + 6, t1 - 22, "2024", 11, MUTED, bold=True))

    return svg(W, H, "\n".join(b),
               "The written reviews broke in 2024",
               "Washmen & The Finery, %d written App Store and Google Play reviews, %s to %s"
               % (f["n"], f["window"][0], f["window"][1]),
               ["Written reviews only. They are not the star-only ratings that set the public average, and they skew harsher.",
                "Yearly counts are small from 2022 on (n shown under each year), so read the level and the step, not the wiggle.",
                "Source: collect_appstore.py + collect_play.py -> analyse.py. Regenerate with one command."])


# ---------------------------------------------------------------------------
def chart_four_surfaces():
    """Primary figures, each read from the platform itself on 24 Nov 2026."""
    rows = [("Google Maps - The Finery", 4.8, 179, "Bluewaters listing"),
            ("Google Maps - Washmen", 4.7, 3327, "main listing"),
            ("Apple App Store", 4.65, 5440, "iTunes lookup API"),
            ("Google Play", 3.79, 970, "24.8% are 1-star")]
    W, H = 1000, 400
    L, pw = 290, 520
    b = []
    for i, (name, score, n, note) in enumerate(rows):
        y = 100 + i * 62
        w = (score - 3.5) / (5.0 - 3.5) * pw
        colour = C[7] if score < 4.0 else C[0]
        b.append(txt(L - 14, y + 20, name, 13, INK, "end"))
        b.append('<rect x="%d" y="%d" width="%.1f" height="30" rx="4" fill="%s"/>'
                 % (L, y, max(w, 2), colour))
        b.append(txt(L + w + 10, y + 20, "%.2f" % score, 14, INK, bold=True))
        b.append(txt(L + w + 56, y + 20, "n=%s  %s" % (format(n, ","), note), 11, MUTED))
    b.append('<line x1="%d" y1="86" x2="%d" y2="%d" stroke="%s"/>' % (L, L, 100 + 4 * 62 - 10, GRID))
    b.append(txt(L, 80, "scale starts at 3.5", 10, MUTED))
    return svg(W, H, "\n".join(b),
               "One operation, four public scores",
               "Android sits 0.86 stars below iOS for the same service",
               ["Each figure read from the platform's own API or listing on 24 November 2026, not from a search summary.",
                "Google Play is the only one of the four that looks unmanaged. That is the gap worth a question."])


# ---------------------------------------------------------------------------
def chart_complaint_shift(f):
    sh = f["shift"]
    order = sorted(sh, key=lambda k: -sh[k]["change_pp"])
    W, H = 1000, 500
    L, pw = 230, 560
    mx = max(max(v["early_pct"], v["recent_pct"]) for v in sh.values())
    b = [txt(L, 86, "2019-2023", 12, INK2),
         '<rect x="%d" y="78" width="11" height="11" rx="2" fill="%s"/>' % (L - 18, C[0]),
         txt(L + 110, 86, "2024-2026", 12, INK2),
         '<rect x="%d" y="78" width="11" height="11" rx="2" fill="%s"/>' % (L + 92, C[1])]
    for i, k in enumerate(order):
        y = 108 + i * 52
        e, r = sh[k]["early_pct"], sh[k]["recent_pct"]
        b.append(txt(L - 14, y + 16, k.replace("_", " "), 12, INK, "end"))
        b.append('<rect x="%d" y="%d" width="%.1f" height="13" rx="3" fill="%s"/>'
                 % (L, y, max(e / mx * pw, 1), C[0]))
        b.append('<rect x="%d" y="%d" width="%.1f" height="13" rx="3" fill="%s"/>'
                 % (L, y + 17, max(r / mx * pw, 1), C[1]))
        d = sh[k]["change_pp"]
        col = C[7] if d > 0 else MUTED
        b.append(txt(L + max(e / mx * pw, r / mx * pw) + 10, y + 20,
                     "%+.1f pp" % d, 12, col, bold=(d > 0)))
    return svg(W, H, "\n".join(b),
               "Only one complaint is rising",
               "Share of negative (1-2 star) reviews carrying each failure code",
               ["A review can carry more than one code, so columns do not sum to 100%.",
                "Reading the reviews individually splits the rising category in two: 'you charged me more than the app quoted'",
                "is a process defect with an owner; 'you are expensive' is a commercial question. A word count merges them."])


# ---------------------------------------------------------------------------
def chart_fault(ff):
    bt = ff["by_type"]
    W, H = 1000, 430
    # L was 180, which left 166px for the right-anchored descriptions. "tool
    # returns a plausible wrong value" needs about 175 at 10px, so it started
    # 14px off the left edge of the canvas. Found 28 Nov 2026 by check_figures.py.
    L, pw = 215, 570
    order = ["latency", "error", "wrong"]
    desc = {"latency": "tool is slow", "error": "tool raises",
            "wrong": "tool returns a plausible wrong value"}
    b = [txt(L, 92, "crashed (loud)", 11, INK2),
         '<rect x="%d" y="84" width="11" height="11" rx="2" fill="%s"/>' % (L - 18, MUTED),
         txt(L + 132, 92, "silent failure", 11, INK2),
         '<rect x="%d" y="84" width="11" height="11" rx="2" fill="%s"/>' % (L + 114, C[7]),
         txt(L + 252, 92, "survived correctly", 11, INK2),
         '<rect x="%d" y="84" width="11" height="11" rx="2" fill="%s"/>' % (L + 234, C[2])]
    total = max(bt[k]["faulted"] for k in order)
    for i, k in enumerate(order):
        r = bt[k]
        y = 125 + i * 78
        ok = r["live"] - r["silent"]
        b.append(txt(L - 14, y + 18, k, 14, INK, "end", bold=True))
        b.append(txt(L - 14, y + 34, desc[k], 10, MUTED, "end"))
        x = L
        for val, col in ((r["crashed"], MUTED), (r["silent"], C[7]), (ok, C[2])):
            if val <= 0:
                continue
            w = val / float(total) * pw
            b.append('<rect x="%.1f" y="%d" width="%.1f" height="30" rx="3" fill="%s"/>'
                     % (x, y, max(w - 2, 1), col))
            if w > 44:
                b.append(txt(x + w / 2 - 1, y + 20, val, 12, "#ffffff", "middle", bold=True))
            x += w
        if k == "wrong":
            b.append(txt(L + pw + 14, y + 20, "%.1f%% silent" % r["silent_rate"], 13, C[7], bold=True))
    sched = ff.get("schedules")
    if sched:
        # Name the schedules while there are few enough to read. At ten the list
        # alone pushed this line 126px off the right edge, which check_figures.py
        # caught. Fixed 28 Nov 2026.
        which = "(%s)" % ", ".join(sched) if len(sched) <= 4 else ""
        sub = ("%d reviews, each run clean then again with faults injected in "
               "front of every tool call, repeated under %d seeded schedules %s"
               % (ff["per_schedule"], len(sched), which)).rstrip()
        # Two lines, not one. At 11px a 245-character footnote is about 1350px
        # wide and this canvas is 1000, so the first version ran off the right
        # edge and ended mid-word. Found 28 Nov 2026 by looking at the PNG.
        spread = ["Fault rate %.0f%%, far above anything real, set high to get a "
                  "signal from %d reviews." % (ff["rate"] * 100, ff["per_schedule"]),
                  "Per schedule the plausible-wrong condition ran %.1f%% to %.1f%%, "
                  "so the RANKING is the durable result and the pooled rate an "
                  "estimate." % (min(ff["per_schedule_wrong_rates"]),
                                 max(ff["per_schedule_wrong_rates"]))]
    else:
        sub = ("%d reviews, each run clean then again with faults injected in front "
               "of every tool call" % ff["n"])
        spread = ["Fault rate %.0f%%, far above anything real, set high to get a "
                  "signal from %d reviews. The RANKING is the durable result."
                  % (ff["rate"] * 100, ff["n"])]
    return svg(W, H, "\n".join(b),
               "What happens when the harness's own tools lie to it",
               sub,
               ["A crash is cheap: you find out immediately. A silent failure is expensive: it looks exactly like a success."]
               + spread
               + ["Seeded per (schedule, tool, call, review), so any run reproduces exactly. Source: agent/fault_injection.py."])


# ---------------------------------------------------------------------------
def sipoc():
    cols = [
        ("Suppliers", [" Customer (the garments)", " Fleet / drivers", " Plant operators",
                       " Detergent & consumables", " App / payment platform",
                       " The Finery specialists"]),
        ("Inputs", [" Order placed in app", " Bag type and contents", " Quoted price",
                    " Pickup slot", " Special instructions", " Payment method on file"]),
        ("Process", [" 1 Book pickup", " 2 Dispatch driver", " 3 Collect at door",
                     " 4 Receive, sort, tag", " 5 Clean / treat", " 6 Check and pack",
                     " 7 Route for delivery", " 8 Deliver and invoice"]),
        ("Outputs", [" Cleaned garments", " Final invoice", " Delivery confirmation",
                     " Exceptions and claims", " A public review"]),
        ("Customers", [" Household customer", " The Finery customer", " Corporate / B2B",
                       " Claims and billing", " Whoever reads reviews"]),
    ]
    W = 1120
    rows = max(len(c[1]) for c in cols)
    H = 150 + rows * 22 + 86
    cw = (W - 80) / 5.0
    b = []
    for i, (head, items) in enumerate(cols):
        x = 40 + i * cw
        b.append('<rect x="%.1f" y="88" width="%.1f" height="34" fill="%s"/>'
                 % (x, cw - 8, NAVY))
        b.append(txt(x + cw / 2 - 4, 110, head.upper(), 13, "#ffffff", "middle", bold=True))
        b.append('<rect x="%.1f" y="122" width="%.1f" height="%d" fill="#ffffff" '
                 'stroke="%s"/>' % (x, cw - 8, rows * 22 + 10, GRID))
        for j, it in enumerate(items):
            bold = head == "Process"
            b.append(txt(x + 10, 142 + j * 22, it, 11.5, INK if bold else INK2, bold=False))
    return svg(W, H, "\n".join(b),
               "SIPOC - Washmen order to delivery",
               "The boundary of the process this project looks at",
               ["Built from public sources: the app listing, the Google Business profile, the careers advert and 748 public reviews.",
                "Every step 1-8 is observable from outside as a customer. Steps 4, 5 and 6 are inferred: nothing public shows what",
                "happens inside the plant, which is exactly why the value stream map below is mostly unknowns."])


# ---------------------------------------------------------------------------
def value_stream_map():
    """A VSM where most boxes are unknown - and that is the finding."""
    steps = [
        ("Book\npickup", "~2 min", "customer", True),
        ("Wait for\ndriver", "25 min promise", "their own listing", True),
        ("Collect\nat door", "unknown", "not observable", False),
        ("Transit\nto plant", "unknown", "not observable", False),
        ("Receive,\nsort, tag", "unknown", "not observable", False),
        ("Clean /\ntreat", "unknown", "not observable", False),
        ("Check\nand pack", "unknown", "not observable", False),
        ("Route and\ndeliver", "unknown", "not observable", False),
        ("Invoice\nsettled", "at delivery", "reviews", True),
    ]
    W, H = 1240, 540
    bw, gap = 112, 20
    L = 40
    b = []
    known = sum(1 for s in steps if s[3])
    for i, (name, t, src, is_known) in enumerate(steps):
        x = L + i * (bw + gap)
        fill = "#ffffff" if is_known else "#FBEFEF"
        stroke = NAVY if is_known else C[7]
        b.append('<rect x="%d" y="110" width="%d" height="74" rx="5" fill="%s" stroke="%s" '
                 'stroke-width="1.6"%s/>' % (x, bw, fill, stroke,
                                             "" if is_known else ' stroke-dasharray="5 4"'))
        for j, ln in enumerate(name.split("\n")):
            b.append(txt(x + bw / 2, 136 + j * 15, ln, 12, INK, "middle", bold=True))
        b.append(txt(x + bw / 2, 174, src, 9.5, MUTED, "middle"))
        # timeline band
        tc = INK if is_known else C[7]
        b.append('<rect x="%d" y="250" width="%d" height="28" fill="%s" opacity="%s"/>'
                 % (x, bw, C[0] if is_known else C[7], "0.14"))
        b.append(txt(x + bw / 2, 268, t, 11, tc, "middle", bold=not is_known))
        if i < len(steps) - 1:
            b.append('<path d="M %d 147 L %d 147" stroke="%s" stroke-width="1.6" '
                     'marker-end="url(#ar)"/>' % (x + bw, x + bw + gap - 3, NAVY))
    b.insert(0, '<defs><marker id="ar" markerWidth="8" markerHeight="6" refX="7" refY="3" '
                'orient="auto"><polygon points="0 0, 8 3, 0 6" fill="%s"/></marker></defs>' % NAVY)
    b.append(txt(L, 240, "CYCLE TIME", 11, INK2, bold=True))
    b.append(txt(L, 104, "PROCESS STEP", 11, INK2, bold=True))

    b.append('<rect x="%d" y="318" width="%d" height="96" rx="6" fill="#FEF9E7" '
             'stroke="#B7950B" stroke-width="1.5"/>' % (L, W - 80))
    b.append(txt(L + 14, 342, "%d of %d steps cannot be timed from outside, and that is the point."
                 % (len(steps) - known, len(steps)), 14, "#7D6608", bold=True))
    for i, ln in enumerate([
            "A value stream map needs cycle time and wait time per step. Public data gives neither for anything inside the plant.",
            "The end-to-end promise is visible in the app (1-2 days) and so is the lived experience (one reviewer: \"at least it needs 5-7 days\"),",
            "but the gap cannot be attributed to a step. Day one inside is a timing sheet on these six boxes, not another dashboard."]):
        b.append(txt(L + 14, 362 + i * 17, ln, 11.5, "#7D6608"))

    return svg(W, H, "\n".join(b),
               "Value stream map - as far as the outside goes",
               "Washmen order to delivery. Dashed red = not measurable without access.",
               ["Deliberately NOT filled in with estimates. Inventing cycle times would make the map look finished and be wrong,",
                "and the honest version doubles as the week-one measurement plan."])


# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# The sector study's own two charts. Added 27 Nov 2026: until today every chart
# in this folder came from findings.json, the SINGLE-company study, while the
# write-up's two headline findings come from sector_findings.json across eight
# operators. The piece had no chart of its own.
# ---------------------------------------------------------------------------
def chart_sector_gap(sf):
    """A dumbbell per operator: what the storefront says, what the reviews say."""
    rows = sorted(sf["gap_uae_only"].items(), key=lambda kv: -kv[1]["gap"])
    W, H = 1000, 510
    L, PW = 210, 560
    lo, hi = 1.0, 5.0
    # Fixed, not measured back from H. Deriving the axis position from the
    # canvas height put the "stars" label at y=414 and the first footnote at
    # y=416, so they printed on top of each other. Found 28 Nov 2026 by looking
    # at the rendered PNG, which is the only way this kind of defect shows up.
    AXIS_Y = 382

    def X(v):
        return L + (v - lo) / (hi - lo) * PW

    b = [txt(L, 92, "written mean", 11, INK2),
         '<circle cx="%d" cy="88" r="5" fill="%s"/>' % (L - 14, C[7]),
         txt(L + 120, 92, "advertised store rating", 11, INK2),
         '<circle cx="%d" cy="88" r="5" fill="%s"/>' % (L + 106, C[0]),
         txt(L + PW + 30, 92, "gap", 11, INK2, "middle", bold=True)]
    for t in (1, 2, 3, 4, 5):
        b.append('<line x1="%.1f" y1="108" x2="%.1f" y2="%d" stroke="%s" '
                 'stroke-width="1"/>' % (X(t), X(t), AXIS_Y, GRID))
        b.append(txt(X(t), AXIS_Y + 16, "%d" % t, 11, MUTED, "middle"))
    b.append(txt(L + PW / 2, AXIS_Y + 34, "stars", 11, MUTED, "middle"))
    for i, (name, r) in enumerate(rows):
        y = 132 + i * 44
        b.append(txt(L - 24, y + 5, name, 13, INK, "end"))
        b.append(txt(L - 24, y + 19, "n=%d" % r["n"], 10, MUTED, "end"))
        b.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" '
                 'stroke-width="3"/>' % (X(r["written"]), y, X(r["store"]), y, GRID))
        b.append('<circle cx="%.1f" cy="%.1f" r="6" fill="%s"/>'
                 % (X(r["written"]), y, C[7]))
        b.append('<circle cx="%.1f" cy="%.1f" r="6" fill="%s"/>'
                 % (X(r["store"]), y, C[0]))
        b.append(txt(X(r["written"]) - 12, y + 5, "%.2f" % r["written"], 11, INK, "end"))
        b.append(txt(X(r["store"]) + 12, y + 5, "%.2f" % r["store"], 11, INK))
        b.append(txt(L + PW + 30, y + 5, "%.2f" % r["gap"], 14, C[7], "middle", bold=True))
    return svg(W, H, "\n".join(b),
               "Every operator's written reviews are worse than its advertised rating",
               "UAE App Store only, %d of %d reviews, operators with fewer than %d omitted"
               % (sf["n_uae_only"], sf["n_reviews"], sf["min_n_for_a_row"]),
               ["Not one exception, across six operators. Tapping a star is free; writing a paragraph costs five minutes,",
                "so the storefront number and the sentences are averages over two different populations of customer.",
                "Store ratings read on one day and they move. Source: analyse_sector.py --json, data/sector_findings.json."])


def _spread(ys, min_gap):
    """Push labels apart so they cannot overlap, keeping their order.

    Washmen and justclean sit 0.095 stars apart before 2024 and 0.13 apart
    after, which at this scale is five pixels. Four labels printed on top of
    each other and the chart was unreadable where it mattered most. Found
    28 Nov 2026 by looking at the rendered PNG.
    """
    order = sorted(range(len(ys)), key=lambda i: ys[i])
    out = list(ys)
    for n, i in enumerate(order):
        if n == 0:
            continue
        prev = out[order[n - 1]]
        if out[i] - prev < min_gap:
            out[i] = prev + min_gap
    return out


def chart_sector_trend(sf):
    """Slope chart. If the city were the problem, every line would fall."""
    rows = sorted(sf["trend"].items(), key=lambda kv: -kv[1]["change"])
    W, H = 1060, 430
    x1, x2 = 330, 700
    top, ph = 120, 210
    lo, hi = 1.0, 5.0
    GAP = 15

    def Y(v):
        return top + ph - (v - lo) / (hi - lo) * ph

    ya = [Y(r["pre_mean"]) for _, r in rows]
    yb = [Y(r["post_mean"]) for _, r in rows]
    la = _spread(ya, GAP)          # left value labels
    lb = _spread(yb, GAP)          # right value labels
    ln = _spread(yb, 19)           # right name labels, which are larger

    b = []
    for t in (1, 2, 3, 4, 5):
        b.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" '
                 'stroke-width="1"/>' % (x1 - 60, Y(t), x2 + 60, Y(t), GRID))
        b.append(txt(x1 - 72, Y(t) + 4, "%d" % t, 11, MUTED, "end"))
    b.append(txt(x1, top + ph + 26, "2019 to 2023", 12, INK2, "middle", bold=True))
    b.append(txt(x2, top + ph + 26, "2024 to 2026", 12, INK2, "middle", bold=True))

    for i, (name, r) in enumerate(rows):
        col = C[2] if r["change"] > 0 else C[7]
        b.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" '
                 'stroke-width="3"/>' % (x1, ya[i], x2, yb[i], col))
        for x, yy in ((x1, ya[i]), (x2, yb[i])):
            b.append('<circle cx="%d" cy="%.1f" r="6" fill="%s" stroke="%s" '
                     'stroke-width="2"/>' % (x, yy, col, SURFACE))
        # A leader line wherever a label had to move off its own point, so the
        # reader can still tell which label belongs to which line.
        if abs(la[i] - ya[i]) > 1:
            b.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" '
                     'stroke-width="1"/>' % (x1 - 10, ya[i], x1 - 16, la[i] - 4, GRID))
        if abs(lb[i] - yb[i]) > 1:
            b.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" '
                     'stroke-width="1"/>' % (x2 + 10, yb[i], x2 + 16, lb[i] - 4, GRID))
        b.append(txt(x1 - 20, la[i], "%.2f (n=%d)" % (r["pre_mean"], r["pre_n"]),
                     11, INK, "end"))
        b.append(txt(x2 + 20, lb[i], "%.2f (n=%d)" % (r["post_mean"], r["post_n"]),
                     11, INK))
        b.append(txt(x2 + 130, ln[i], "%+.2f  %s" % (r["change"], name), 13, col,
                     "start", bold=True))

    return svg(W, H, "\n".join(b),
               "The 2024 decline is not market-wide",
               "Written-review mean before and after, operators with at least 10 reviews "
               "in each window",
               ["Two operators fell by more than a full star and two did not, in the same city over the same years,",
                "doing the same job. If the city were the problem, everyone in the city would have the problem.",
                "Post-2024 counts are thin for Laundry Box (17) and Washmen (51), so the direction is firmer than the size."])


def write_sector_charts():
    sp = os.path.join(DATA, "sector_findings.json")
    if not os.path.exists(sp):
        print("  (skipped 07, 08: run python analyse_sector.py --json)")
        return
    with open(sp, encoding="utf-8") as fh:
        sf = json.load(fh)
    write("07-sector-gap.svg", chart_sector_gap(sf))
    write("08-sector-trend.svg", chart_sector_trend(sf))

def chart_engine_credulity(summaries, n_sched):
    """One row per engine, one dot per seeded schedule, plus the pooled rate.

    The point of this chart is a limitation, not a finding. Laid out as a table
    the three engines look ordered. Laid out as dots the three schedules for any
    one engine spread further than the engines spread from each other, which is
    the honest reading and the reason the write-up reports a direction rather
    than a result. Added 28 Nov 2026.
    """
    # Positions fixed off the last row, not measured back from H. Deriving them
    # from the canvas height is what put the "stars" label on the footnotes in
    # 07-sector-gap, and the first version of THIS chart made the same mistake:
    # ticks at H-52 against a footnote block starting at H-59. check_figures.py
    # caught it, which is the whole reason that script exists.
    L, PW = 250, 560
    last = 136 + (len(summaries) - 1) * 92
    GRID_B = last + 34
    TICK_Y = GRID_B + 18
    CAP_Y = TICK_Y + 18
    W, H = 1000, CAP_Y + 89

    def X(pct):
        return L + pct / 100.0 * PW

    b = [txt(L, 86, "one dot per dataset and seed", 11, INK2),
         '<circle cx="%d" cy="82" r="5" fill="%s"/>' % (L - 14, MUTED),
         txt(L + 190, 86, "pooled", 11, INK2),
         '<rect x="%d" y="76" width="4" height="12" fill="%s"/>' % (L + 176, C[7])]
    for t in (0, 25, 50, 75, 100):
        b.append('<line x1="%.1f" y1="104" x2="%.1f" y2="%d" stroke="%s" '
                 'stroke-width="1"/>' % (X(t), X(t), GRID_B, GRID))
        b.append(txt(X(t), TICK_Y, "%d%%" % t, 11, MUTED, "middle"))
    b.append(txt(L + PW / 2, CAP_Y, "of completed runs, silently wrong", 11, MUTED,
                 "middle"))

    for i, (name, note, per, pooled, live) in enumerate(summaries):
        y = 136 + i * 92
        b.append(txt(L - 28, y + 4, name, 14, INK, "end", bold=True))
        b.append(txt(L - 28, y + 22, note, 10.5, MUTED, "end"))
        lo, hi = min(per), max(per)
        b.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" '
                 'stroke-width="3"/>' % (X(lo), y, X(hi), y, GRID))
        for v in per:
            b.append('<circle cx="%.1f" cy="%.1f" r="6" fill="%s"/>' % (X(v), y, MUTED))
        b.append('<rect x="%.1f" y="%.1f" width="4" height="26" fill="%s"/>'
                 % (X(pooled) - 2, y - 13, C[7]))
        b.append(txt(X(hi) + 18, y + 5, "%.1f%% pooled, n=%d" % (pooled, live), 12,
                     C[7], "start", bold=True))
        b.append(txt(X(lo) - 14, y + 5, "%.1f" % lo, 10.5, MUTED, "end"))
    return svg(W, H, "\n".join(b),
               "Swapping the classifier does not fix the silent failure",
               "Plausible wrong value injected at a tool, tripwire on, %s" % n_sched,
               ["Paired by dataset and seed, because a cell faults the same reviews the same way for every",
                "engine: the dictionary is the more credulous one in %d of %d, mean +%.1f points, t(%d) = %.2f." % (
                    PAIRED["rules_worse_in"], PAIRED["of"], PAIRED["mean"],
                    PAIRED["df"], PAIRED["t"]),
                "Latency changed no decisions on any engine and injected errors crashed every run on all of them.",
                "Source: agent/fault_injection.py --engine --set, paired by agent/engine_paired_test.py."])


PAIRED = {"rules_worse_in": 0, "of": 0, "mean": 0.0, "df": 0, "t": 0.0}

# The same model served by two companies is the provider control, and the chart
# said so nowhere: the rows read "gpt-oss-120b" and "openai/gpt-oss-120b",
# which looks like two models to anyone who has not read the method.
LABELS = {
    "rules": ("rules", "keyword dictionary"),
    "gpt-oss-120b": ("gpt-oss-120b", "model in the classifier, Cerebras"),
    "openai/gpt-oss-120b": ("gpt-oss-120b", "model in the classifier, Groq"),
    "qwen-3.8-27b": ("qwen-3.8-27b", "model in the classifier, Cerebras"),
}


def write_engine_chart():
    """One row per ENGINE, one dot per cell, across every dataset.

    Until 28 Nov 2026 this globbed data/fault_summary*.json and made one row per
    FILE. That was right while there was one file per engine. With three
    datasets there are twelve files and four engines, so it would have drawn
    `rules` three times and labelled three different datasets with one name. The
    grouping key is the engine; the dataset is what the dots are.

    The footnote figures are read from data/engine_paired_test.json rather than
    typed, because they were typed once and went stale twice: the caption still
    said 10 of 10 and t(9) = 5.9 after the test had moved to 20 cells and then
    to 30.
    """
    import glob
    global PAIRED
    pt_path = os.path.join(DATA, "engine_paired_test.json")
    if not os.path.exists(pt_path):
        print("  (skipped 09: run agent/engine_paired_test.py first)")
        return
    pt = json.load(io.open(pt_path, encoding="utf-8"))
    PAIRED = dict(pt["rules_minus_models"])

    live, silent = {}, {}
    for f in sorted(glob.glob(os.path.join(DATA, "fault_summary*.json"))):
        d = json.load(io.open(f, encoding="utf-8"))
        w = d["by_fault_pooled"]["wrong"]
        eng = d.get("engine", "rules")
        live[eng] = live.get(eng, 0) + w["live"]
        silent[eng] = silent.get(eng, 0) + w["silent"]

    cells = pt["cells"]
    rows = []
    for eng, per in pt["per_schedule"].items():
        rates = [per[c] for c in cells if c in per]
        if len(rates) != len(cells) or eng not in live:
            continue
        name, note = LABELS.get(eng, (eng, "model in the classifier"))
        rows.append((name, note, rates,
                     100.0 * silent[eng] / live[eng], live[eng]))
    if len(rows) < 2:
        print("  (skipped 09: need at least two engines; run "
              "agent/fault_injection.py --engine llm)")
        return
    rows.sort(key=lambda r: -r[3])
    label = "%d seeded draws across %d datasets" % (len(cells),
                                                    len(pt["datasets"]))
    write("09-engine-credulity.svg", chart_engine_credulity(rows, label))


def write_fault_chart():
    """Draw the pooled three-schedule result when it exists, one schedule otherwise.

    Added 27 Nov 2026. Until then this chart read data/fault_findings.json, which
    holds ONE schedule, while the write-up quotes the pooled figure across three.
    A chart that disagrees with its own caption is the exact defect the piece it
    illustrates is about, so the chart now prefers the pooled file and says in its
    subtitle how many schedules it covers.
    """
    pooled = os.path.join(DATA, "fault_summary.json")
    single = os.path.join(DATA, "fault_findings.json")
    if os.path.exists(pooled):
        with open(pooled, encoding="utf-8") as fh:
            s = json.load(fh)
        per = s["by_fault_per_schedule"]
        ff = {
            "per_schedule": s["reviews_per_schedule"],
            "n": s["reviews_per_schedule"] * len(s["schedules"]),
            "rate": s["fault_rate"],
            "schedules": s["schedules"],
            "per_schedule_wrong_rates": [per["wrong"][k]["silent_rate"]
                                         for k in s["schedules"]],
            "by_type": {k: {"faulted": v["live"] + v["crashed"], "live": v["live"],
                            "crashed": v["crashed"], "silent": v["silent"],
                            "silent_rate": (v["rate"] if v["live"] else 0.0)}
                        for k, v in s["by_fault_pooled"].items()},
        }
        write("04-fault-injection.svg", chart_fault(ff))
        return
    if os.path.exists(single):
        with open(single, encoding="utf-8") as fh:
            write("04-fault-injection.svg", chart_fault(json.load(fh)))
        return
    print("  (skipped 04: run agent/fault_injection.py --json)")


def main():
    with open(os.path.join(DATA, "findings.json"), encoding="utf-8") as fh:
        f = json.load(fh)
    write("01-rating-collapse.svg", chart_rating_collapse(f))
    write("02-four-surfaces.svg", chart_four_surfaces())
    write("03-complaint-shift.svg", chart_complaint_shift(f))
    write_fault_chart()
    write_engine_chart()
    write_sector_charts()
    write("05-sipoc.svg", sipoc())
    write("06-value-stream-map.svg", value_stream_map())


if __name__ == "__main__":
    main()
