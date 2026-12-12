#!/usr/bin/env python3
"""Paper generator (A4 PDF): squares / lines / dots / blank + colour themes.
Own implementation; the theme colours and A4 size are taken from the MIT-licensed
rekkep/goodnotes_template_generator (themes.json / paper_sizes.json) as inspiration."""
import argparse
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor

A4 = (595.28, 841.89)
THEMES = {  # background, line colour
    "white": ("#ffffff", "#d0d2d3"), "yellow": ("#f8f7ea", "#d1d3d4"), "dark": ("#2f2f2f", "#57585b"),
    "midnight": ("#041521", "#222a35"), "onenote": ("#ffffff", "#caebfd"), "notability": ("#ffffff", "#a3b7d3"),
    "mint": ("#f3faf6", "#cfe5d8"), "paper": ("#fbf8f1", "#e3dccb"),
}


# Native GoodNotes geometry (measured from GoodNotes' own paper PDFs, A4 in pt):
#   squares ("Karo"):  spacing 16, lines at 15.5 + 16*k from the top/left edge, 0.5 pt thick
#   lined ("liniert schmal"): spacing 17.5, first line at 50.0 from the top, 0.5 pt thick
DEFAULTS = {"squares": (16.0, 15.5), "lines": (17.5, 50.0), "dots": (16.0, 16.0), "blank": (16.0, 15.5)}
ALIASES = {"karo": "squares", "kariert": "squares", "grid": "squares", "lined": "lines", "liniert": "lines",
           "dot": "dots", "punkte": "dots", "leer": "blank", "plain": "blank"}


def geometry(pattern, spacing=None, first=None):
    """(pattern, spacing_pt, first_pt) with native GoodNotes defaults filled in"""
    pattern = ALIASES.get(pattern, pattern)
    sp, fi = DEFAULTS.get(pattern, DEFAULTS["squares"])
    spacing = spacing or sp
    if first is None: first = fi if spacing == sp else (spacing - 0.5 if pattern == "squares" else (fi if pattern == "lines" else spacing))
    return pattern, spacing, first


def make_paper(out, pattern="squares", theme="white", spacing=None, first=None, thickness=0.5, size=A4, bg=None, line=None):
    pattern, spacing, first = geometry(pattern, spacing, first)
    b, l = THEMES.get(theme, THEMES["white"])
    b, l = bg or b, line or l
    c = canvas.Canvas(out, pagesize=size); w, h = size
    c.setFillColor(HexColor(b)); c.rect(0, 0, w, h, stroke=0, fill=1)
    c.setFillColor(HexColor(l))
    n_h = int((h - first) // spacing) + 1; n_v = int((w - first) // spacing) + 1
    if pattern in ("squares", "lines"):
        for k in range(n_h):                      # horizontal rules, measured from the top edge
            yt = first + k * spacing
            if yt + thickness <= h: c.rect(0, h - yt - thickness, w, thickness, stroke=0, fill=1)
    if pattern == "squares":
        for k in range(n_v):
            x = first + k * spacing
            if x + thickness <= w: c.rect(x, 0, thickness, h, stroke=0, fill=1)
    elif pattern == "dots":
        for i in range(n_v):
            for k in range(n_h): c.circle(first + i * spacing, h - (first + k * spacing), thickness * 1.2, stroke=0, fill=1)
    c.showPage(); c.save(); return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out")
    ap.add_argument("--pattern", default="squares"); ap.add_argument("--theme", default="white")
    ap.add_argument("--spacing", type=float, default=None)
    a = ap.parse_args(); make_paper(a.out, a.pattern, a.theme, a.spacing); print("written", a.out)
