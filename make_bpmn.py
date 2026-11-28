#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Draw the as-is Washmen order journey, with the failure points sized by what the
public reviews actually say.

    python analyse.py --json && python make_bpmn.py

Reads  data/findings.json  (so the diagram can never drift from the analysis)
Writes artefacts/washmen-order-journey-as-is.drawio   -> open at app.diagrams.net

Every red marker carries its share of recent negative reviews and the change on the
earlier window, straight from the data. Nothing on the diagram is hand-typed.
"""

import json
import os
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
FIND = os.path.join(HERE, "data", "findings.json")
OUT = os.path.join(HERE, "artefacts", "washmen-order-journey-as-is.drawio")

LANES = ["Customer", "Fleet (100 vans)", "Plant (4 sites)", "Support"]
LANE_H = 150
LANE_X, LANE_Y, LANE_W = 40, 40, 2040
HDR = 40

# (id, label, lane index, x, width)
STEPS = [
    ("s1",  "Open app,\nbook pickup",            0,   60, 150),
    ("s2",  "Driver dispatched\n25-min promise", 1,  250, 170),
    ("s3",  "Pickup\nat the door",               1,  460, 150),
    ("s4",  "Transport\nto facility",            1,  650, 150),
    ("s5",  "Receive,\nsort and tag",            2,  840, 150),
    ("s6",  "Clean\n(volume or Finery)",         2, 1030, 170),
    ("s7",  "Check\nand pack",                   2, 1240, 150),
    ("s8",  "Route\nfor delivery",               1, 1430, 150),
    ("s9",  "Deliver\nand invoice",              1, 1620, 150),
    ("s10", "Inspect\nthe order",                0, 1810, 150),
]
FLOW = [("s1", "s2"), ("s2", "s3"), ("s3", "s4"), ("s4", "s5"), ("s5", "s6"),
        ("s6", "s7"), ("s7", "s8"), ("s8", "s9"), ("s9", "s10")]

# Which failure code is evidenced at which step.
MARKERS = [
    ("s1",  "app_or_tech",          "App or booking fails"),
    ("s3",  "late_or_noshow",       "Late or no-show at pickup"),
    ("s5",  "missing_or_lost",      "Item missing or lost"),
    ("s6",  "damaged",              "Garment damaged"),
    ("s7",  "clean_quality",        "Not actually clean"),
    ("s9",  "billing_or_price",     "Billing or price dispute"),
    ("s10", "support_unresponsive", "Complaint goes unanswered"),
]

STYLE_LANE = ("swimlane;html=1;startSize=40;horizontal=0;fontSize=13;fontStyle=1;"
              "fillColor=#F5F7FA;strokeColor=#9AA7B4;swimlaneFillColor=#FFFFFF;")
STYLE_POOL = ("swimlane;html=1;startSize=0;horizontal=0;fillColor=none;"
              "strokeColor=#9AA7B4;")
STYLE_STEP = ("rounded=1;whiteSpace=wrap;html=1;fontSize=12;fillColor=#FFFFFF;"
              "strokeColor=#1F3B57;strokeWidth=1.5;verticalAlign=middle;")
STYLE_EDGE = ("edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;strokeColor=#1F3B57;"
              "strokeWidth=1.5;endArrow=block;endFill=1;")
STYLE_LINK = ("endArrow=none;dashed=1;html=1;strokeColor=#C0392B;strokeWidth=1.2;")
STYLE_TITLE = ("text;html=1;fontSize=17;fontStyle=1;align=left;fontColor=#1F3B57;"
               "verticalAlign=middle;")
STYLE_NOTE = ("text;html=1;fontSize=11;align=left;verticalAlign=top;fontColor=#444444;")


def marker_style(change_pp):
    """Rising failure modes are filled solid; falling ones are outlined."""
    if change_pp > 0:
        return ("rounded=1;whiteSpace=wrap;html=1;fontSize=10;fillColor=#C0392B;"
                "fontColor=#FFFFFF;strokeColor=#8E2B20;strokeWidth=1.5;align=left;"
                "spacingLeft=6;verticalAlign=top;spacingTop=4;")
    return ("rounded=1;whiteSpace=wrap;html=1;fontSize=10;fillColor=#FDEDEC;"
            "fontColor=#7B241C;strokeColor=#C0392B;dashed=1;align=left;"
            "spacingLeft=6;verticalAlign=top;spacingTop=4;")


def cell(cid, value, style, x, y, w, h, parent="1", vertex=True):
    return ('        <mxCell id="%s" value="%s" style="%s" vertex="1" parent="%s">\n'
            '          <mxGeometry x="%d" y="%d" width="%d" height="%d" as="geometry"/>\n'
            '        </mxCell>\n' % (cid, escape(value), style, parent, x, y, w, h))


def edge(eid, src, tgt, style, parent="1"):
    return ('        <mxCell id="%s" style="%s" edge="1" parent="%s" source="%s" target="%s">\n'
            '          <mxGeometry relative="1" as="geometry"/>\n'
            '        </mxCell>\n' % (eid, style, parent, src, tgt))


def main():
    with open(FIND, encoding="utf-8") as fh:
        f = json.load(fh)
    shift = f["shift"]
    rec_n = f["shift_windows"]["recent_n"]
    rec_lo, rec_hi = f["shift_windows"]["recent"][0], f["shift_windows"]["recent"][-1]
    reply = f["reply"]

    x = []
    x.append('<mxfile host="app.diagrams.net" type="device">\n')
    x.append('  <diagram name="As-is order journey" id="asis">\n')
    x.append('    <mxGraphModel dx="1600" dy="900" grid="0" gridSize="10" guides="1" '
             'tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" '
             'pageWidth="2200" pageHeight="1300" math="0" shadow="0">\n')
    x.append('      <root>\n        <mxCell id="0"/>\n        <mxCell id="1" parent="0"/>\n')

    # Title and provenance
    x.append(cell("title", "Washmen & The Finery: as-is customer order journey, "
                           "with failure points from public reviews",
                  STYLE_TITLE, LANE_X, 0, 1600, 30))
    prov = ("Failure markers show each category's share of the %d negative (1-2 star) "
            "reviews in %s-%s, and the change in percentage points against 2019-2023. "
            "SOLID RED = rising. Outlined = falling.\n"
            "Source: %d App Store + Play reviews collected %s to %s by collect_appstore.py "
            "and collect_play.py; coded and validated by analyse.py (keyword dictionary "
            "separates 1-star from 5-star at %.2fx, PASS).\n"
            "Self-selected reviewers, not customers. No order id, city, facility or service "
            "line exists in any public review, so no marker can be tied to a site or a route."
            % (rec_n, rec_lo, rec_hi,
               f["n"], f["window"][0], f["window"][1], f["validation"]["ratio"]))
    x.append(cell("prov", prov, STYLE_NOTE, LANE_X, 1000, 1180, 90))

    # Pool and lanes
    pool_h = LANE_H * len(LANES)
    x.append('        <mxCell id="pool" value="" style="%s" vertex="1" parent="1">\n'
             '          <mxGeometry x="%d" y="%d" width="%d" height="%d" as="geometry"/>\n'
             '        </mxCell>\n' % (STYLE_POOL, LANE_X, LANE_Y, LANE_W, pool_h))
    for i, name in enumerate(LANES):
        x.append('        <mxCell id="lane%d" value="%s" style="%s" vertex="1" parent="pool">\n'
                 '          <mxGeometry x="0" y="%d" width="%d" height="%d" as="geometry"/>\n'
                 '        </mxCell>\n'
                 % (i, escape(name), STYLE_LANE, i * LANE_H, LANE_W, LANE_H))

    # Steps, positioned inside their lane
    for sid, label, lane, sx, sw in STEPS:
        x.append(cell(sid, label, STYLE_STEP, sx, 45, sw, 56, parent="lane%d" % lane))

    for i, (a, b) in enumerate(FLOW):
        x.append(edge("e%d" % i, a, b, STYLE_EDGE))

    # Failure markers, hung below the pool
    my = LANE_Y + pool_h + 40
    for i, (sid, cat, label) in enumerate(MARKERS):
        s = shift[cat]
        step = next(t for t in STEPS if t[0] == sid)
        mx_ = step[3] + LANE_X - 10
        txt = "%s\n%.1f%% of recent negatives  (%+.1f pp)" % (label, s["recent_pct"],
                                                              s["change_pp"])
        mid = "m%d" % i
        x.append(cell(mid, txt, marker_style(s["change_pp"]), mx_, my, 200, 58))
        x.append(edge("ml%d" % i, sid, mid, STYLE_LINK))

    # The two findings that sit off the process line
    x.append(cell("k1",
                  "Support loop is open, not closed\n"
                  "%d of %d negative Play reviews got any reply (%.1f%%). "
                  "The complaint stream is a failure log nobody reads back."
                  % (reply["replied_neg"], reply["play_neg_n"], reply["reply_neg_pct"]),
                  "rounded=1;whiteSpace=wrap;html=1;fontSize=11;fillColor=#FEF9E7;"
                  "strokeColor=#B7950B;strokeWidth=1.5;align=left;spacingLeft=8;"
                  "verticalAlign=top;spacingTop=6;",
                  LANE_X, my + 90, 560, 76))
    x.append(cell("k2",
                  "Two brands, one listing\n"
                  "Washmen and The Finery share one app listing. Only %d of %d pooled "
                  "reviews name The Finery, so a premium brand inherits a volume brand's "
                  "written-complaint stream."
                  % (f["finery"]["n"], f["n"]),
                  "rounded=1;whiteSpace=wrap;html=1;fontSize=11;fillColor=#EBF5FB;"
                  "strokeColor=#1F3B57;strokeWidth=1.5;align=left;spacingLeft=8;"
                  "verticalAlign=top;spacingTop=6;",
                  LANE_X + 620, my + 90, 560, 76))

    x.append('      </root>\n    </mxGraphModel>\n  </diagram>\n</mxfile>\n')

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("".join(x))
    print("  wrote %s" % os.path.relpath(OUT, HERE))

    write_svg(f, shift, reply, rec_n, rec_lo, rec_hi)


# ----------------------------------------------------------------------------
# A plain SVG of the same diagram, so it can be looked at or emailed without
# opening draw.io. Same data, same source file.
# ----------------------------------------------------------------------------
SVG_OUT = os.path.join(HERE, "artefacts", "washmen-order-journey-as-is.svg")


def _wrap(text, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if len(trial) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def write_svg(f, shift, reply, rec_n, rec_lo, rec_hi):
    W, H = 2180, 1180
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
         'viewBox="0 0 %d %d" font-family="Calibri,Segoe UI,sans-serif">' % (W, H, W, H)]
    s.append('<rect width="%d" height="%d" fill="#FFFFFF"/>' % (W, H))
    s.append('<text x="40" y="34" font-size="22" font-weight="bold" fill="#1F3B57">'
             'Washmen &amp; The Finery: as-is customer order journey, with failure '
             'points from public reviews</text>')

    pool_h = LANE_H * len(LANES)
    for i, name in enumerate(LANES):
        y = LANE_Y + i * LANE_H
        s.append('<rect x="%d" y="%d" width="%d" height="%d" fill="%s" stroke="#9AA7B4"/>'
                 % (LANE_X, y, LANE_W, LANE_H, "#F5F7FA" if i % 2 == 0 else "#FFFFFF"))
        s.append('<rect x="%d" y="%d" width="%d" height="%d" fill="#FFFFFF" stroke="#9AA7B4"/>'
                 % (LANE_X, y, HDR, LANE_H))
        s.append('<text x="%d" y="%d" font-size="14" font-weight="bold" fill="#1F3B57" '
                 'text-anchor="middle" transform="rotate(-90 %d %d)">%s</text>'
                 % (LANE_X + 20, y + LANE_H / 2, LANE_X + 20, y + LANE_H / 2, escape(name)))

    centres = {}
    for sid, label, lane, sx, sw in STEPS:
        bx = LANE_X + sx
        by = LANE_Y + lane * LANE_H + 45
        s.append('<rect x="%d" y="%d" width="%d" height="56" rx="7" fill="#FFFFFF" '
                 'stroke="#1F3B57" stroke-width="1.5"/>' % (bx, by, sw))
        for k, ln in enumerate(label.split("\n")):
            s.append('<text x="%d" y="%d" font-size="13" fill="#1F3B57" '
                     'text-anchor="middle">%s</text>'
                     % (bx + sw / 2, by + 24 + k * 16, escape(ln)))
        centres[sid] = (bx + sw / 2, by, by + 56, bx, bx + sw)

    s.append('<defs><marker id="a" markerWidth="9" markerHeight="7" refX="8" refY="3.5" '
             'orient="auto"><polygon points="0 0, 9 3.5, 0 7" fill="#1F3B57"/></marker></defs>')
    for a, b in FLOW:
        ax, _, ab, _, ar = centres[a]
        bx, bt, bb, bl, _ = centres[b]
        y1, y2 = (ab + bt) / 2, (ab + bt) / 2
        s.append('<path d="M %d %d H %d V %d H %d" fill="none" stroke="#1F3B57" '
                 'stroke-width="1.5" marker-end="url(#a)"/>'
                 % (ar, (centres[a][1] + centres[a][2]) / 2, (ar + bl) / 2,
                    (bt + bb) / 2, bl - 2))

    my = LANE_Y + pool_h + 45
    for i, (sid, cat, label) in enumerate(MARKERS):
        sh = shift[cat]
        rising = sh["change_pp"] > 0
        step = next(t for t in STEPS if t[0] == sid)
        mxp = LANE_X + step[3] - 10
        fill, stroke, fg = (("#C0392B", "#8E2B20", "#FFFFFF") if rising
                            else ("#FDEDEC", "#C0392B", "#7B241C"))
        s.append('<rect x="%d" y="%d" width="200" height="62" rx="6" fill="%s" '
                 'stroke="%s" stroke-width="1.5" %s/>'
                 % (mxp, my, fill, stroke, "" if rising else 'stroke-dasharray="4 3"'))
        s.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#C0392B" '
                 'stroke-width="1.2" stroke-dasharray="4 3"/>'
                 % (mxp + 100, my, centres[sid][0], centres[sid][2]))
        yy = my + 16
        for ln in _wrap(label, 26):
            s.append('<text x="%d" y="%d" font-size="11" font-weight="bold" fill="%s">%s</text>'
                     % (mxp + 8, yy, fg, escape(ln)))
            yy += 13
        s.append('<text x="%d" y="%d" font-size="11" fill="%s">%.1f%% of recent neg. '
                 '(%+.1f pp)</text>' % (mxp + 8, yy + 2, fg, sh["recent_pct"], sh["change_pp"]))

    ky = my + 100
    s.append('<rect x="%d" y="%d" width="560" height="80" rx="6" fill="#FEF9E7" '
             'stroke="#B7950B" stroke-width="1.5"/>' % (LANE_X, ky))
    s.append('<text x="%d" y="%d" font-size="13" font-weight="bold" fill="#7D6608">'
             'Support loop is open, not closed</text>' % (LANE_X + 10, ky + 20))
    for k, ln in enumerate(_wrap("%d of %d negative Play reviews got any reply (%.1f%%). The "
                                 "complaint stream is a failure log nobody reads back."
                                 % (reply["replied_neg"], reply["play_neg_n"],
                                    reply["reply_neg_pct"]), 72)):
        s.append('<text x="%d" y="%d" font-size="12" fill="#7D6608">%s</text>'
                 % (LANE_X + 10, ky + 38 + k * 15, escape(ln)))

    s.append('<rect x="%d" y="%d" width="560" height="80" rx="6" fill="#EBF5FB" '
             'stroke="#1F3B57" stroke-width="1.5"/>' % (LANE_X + 620, ky))
    s.append('<text x="%d" y="%d" font-size="13" font-weight="bold" fill="#1F3B57">'
             'Two brands, one listing</text>' % (LANE_X + 630, ky + 20))
    for k, ln in enumerate(_wrap("Washmen and The Finery share one app listing. Only %d of %d "
                                 "pooled reviews name The Finery, so a premium brand inherits "
                                 "a volume brand's written-complaint stream."
                                 % (f["finery"]["n"], f["n"]), 72)):
        s.append('<text x="%d" y="%d" font-size="12" fill="#1F3B57">%s</text>'
                 % (LANE_X + 630, ky + 38 + k * 15, escape(ln)))

    prov = ("Markers show each category's share of the %d negative (1-2 star) reviews in "
            "%s-%s, and the change in percentage points against 2019-2023. SOLID RED = rising, "
            "outlined = falling. Source: %d App Store + Google Play reviews covering %s to %s, "
            "collected by collect_appstore.py and collect_play.py, coded and validated by "
            "analyse.py (the keyword dictionary separates 1-star from 5-star reviews at %.2fx, "
            "PASS). Limits: self-selected reviewers, not customers; no order id, city, facility "
            "or service line exists in any public review, so no marker can be tied to a site or "
            "a route." % (rec_n, rec_lo, rec_hi, f["n"], f["window"][0], f["window"][1],
                          f["validation"]["ratio"]))
    for k, ln in enumerate(_wrap(prov, 150)):
        s.append('<text x="%d" y="%d" font-size="12" fill="#555555">%s</text>'
                 % (LANE_X, ky + 108 + k * 16, escape(ln)))

    s.append('</svg>')
    with open(SVG_OUT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(s))
    print("  wrote %s" % os.path.relpath(SVG_OUT, HERE))


if __name__ == "__main__":
    main()
