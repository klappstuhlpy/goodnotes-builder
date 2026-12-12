#!/usr/bin/env python3
"""Paper generator (A4 PDF): squares / lines / dots / blank + colour themes.
Own implementation; the theme colours and A4 size are taken from the MIT-licensed
rekkep/goodnotes_template_generator (themes.json / paper_sizes.json) as inspiration."""
import argparse
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor

A4 = (595.28, 841.89)
THEMES = {  # background, line colour
    "white": ("#ffffff", "#d1d3d4"), "yellow": ("#f8f7ea", "#d1d3d4"), "dark": ("#2f2f2f", "#57585b"),
    "midnight": ("#041521", "#222a35"), "onenote": ("#ffffff", "#caebfd"), "notability": ("#ffffff", "#a3b7d3"),
    "mint": ("#f3faf6", "#cfe5d8"), "paper": ("#fbf8f1", "#e3dccb"),
}


def make_paper(out, pattern="squares", theme="white", spacing=14.17, margin=0, thickness=0.5, size=A4, bg=None, line=None):
    b, l = THEMES.get(theme, THEMES["white"])
    b, l = bg or b, line or l
    c = canvas.Canvas(out, pagesize=size); w, h = size
    c.setFillColor(HexColor(b)); c.rect(0, 0, w, h, stroke=0, fill=1)
    c.setStrokeColor(HexColor(l)); c.setFillColor(HexColor(l)); c.setLineWidth(thickness)
    xs = [margin + i * spacing for i in range(int((w - 2 * margin) // spacing) + 1)]
    ys = [margin + i * spacing for i in range(int((h - 2 * margin) // spacing) + 1)]
    if pattern == "squares":
        for x in xs: c.line(x, margin, x, h - margin)
        for y in ys: c.line(margin, y, w - margin, y)
    elif pattern == "lines":
        for y in ys: c.line(margin, y, w - margin, y)
    elif pattern == "dots":
        for x in xs:
            for y in ys: c.circle(x, y, thickness * 1.2, stroke=0, fill=1)
    c.showPage(); c.save(); return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out")
    ap.add_argument("--pattern", default="squares"); ap.add_argument("--theme", default="white")
    ap.add_argument("--spacing", type=float, default=14.17)
    a = ap.parse_args(); make_paper(a.out, a.pattern, a.theme, a.spacing); print("written", a.out)
