"""Handwriting glyph sources for gn_spec.py.

* ttf_glyph(path, ch)  - centre-line strokes of any TTF/OTF glyph (raster -> Zhang-Suen thinning -> traced polylines).
  Works best with thin / single-line handwriting fonts; thick fonts give a skeleton of the letter shape.
* naturalize(...)      - per-letter variation (slant, size, baseline, spacing) so text does not look typeset.
Coordinates everywhere: y up, baseline = 0, caps height about `size`."""
import math, os, random

_CACHE = {}
PX = 120  # raster size of the glyph em


def _thin(img, w, h):
    """Zhang-Suen thinning on a list-of-lists 0/1 image (in place)."""
    def nb(x, y): return (img[y - 1][x], img[y - 1][x + 1], img[y][x + 1], img[y + 1][x + 1], img[y + 1][x], img[y + 1][x - 1], img[y][x - 1], img[y - 1][x - 1])
    changed = True
    while changed:
        changed = False
        for step in (0, 1):
            kill = []
            for y in range(1, h - 1):
                row = img[y]
                for x in range(1, w - 1):
                    if not row[x]: continue
                    p = nb(x, y); n = sum(p)
                    if n < 2 or n > 6: continue
                    if sum(1 for i in range(8) if p[i] == 0 and p[(i + 1) % 8] == 1) != 1: continue
                    if step == 0 and (p[0] * p[2] * p[4] or p[2] * p[4] * p[6]): continue
                    if step == 1 and (p[0] * p[2] * p[6] or p[0] * p[4] * p[6]): continue
                    kill.append((x, y))
            for x, y in kill: img[y][x] = 0
            changed = changed or bool(kill)


def _trace(img, w, h):
    """skeleton pixels -> polylines (graph walk from endpoints / junctions)"""
    pix = {(x, y) for y in range(h) for x in range(w) if img[y][x]}
    def nbrs(p): return [(p[0] + dx, p[1] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (dx or dy) and (p[0] + dx, p[1] + dy) in pix]
    deg = {p: len(nbrs(p)) for p in pix}; used = set(); lines = []
    def walk(start, nxt):
        path = [start, nxt]; used.add(frozenset((start, nxt))); prev, cur = start, nxt
        while deg[cur] == 2:
            cand = [q for q in nbrs(cur) if q != prev and frozenset((cur, q)) not in used]
            if not cand: break
            q = cand[0]; used.add(frozenset((cur, q))); path.append(q); prev, cur = cur, q
        return path
    for p in sorted(pix, key=lambda p: (deg[p] == 2, p)):      # endpoints and junctions first
        if deg[p] == 2: continue
        for q in nbrs(p):
            if frozenset((p, q)) not in used: lines.append(walk(p, q))
    for p in sorted(pix):                                        # closed loops without nodes (o, 0)
        for q in nbrs(p):
            if frozenset((p, q)) not in used: l = walk(p, q); l.append(l[0]) if len(l) > 2 else None; lines.append(l)
    return lines


def _rdp(pts, eps):
    if len(pts) < 3: return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]; dx, dy = x2 - x1, y2 - y1; norm = math.hypot(dx, dy) or 1e-9
    dmax, idx = 0, 0
    for i in range(1, len(pts) - 1):
        d = abs(dy * pts[i][0] - dx * pts[i][1] + x2 * y1 - y2 * x1) / norm
        if d > dmax: dmax, idx = d, i
    if dmax <= eps: return [pts[0], pts[-1]]
    return _rdp(pts[:idx + 1], eps)[:-1] + _rdp(pts[idx:], eps)


def ttf_glyph(path, ch, size=1.0):
    """-> (polylines [[(x, y), ..]] in em fractions (y up, baseline 0), advance in em).  `size` scales the result."""
    key = (path, ch)
    if key not in _CACHE:
        from PIL import Image, ImageDraw, ImageFont
        f = ImageFont.truetype(path, PX); adv = f.getlength(ch) / PX
        if ch.strip() == "": _CACHE[key] = ([], max(adv, 0.3))
        else:
            pad = 12; W = int(adv * PX) + 2 * pad + 8; H = int(PX * 1.9); base = int(PX * 1.3)
            im = Image.new("L", (W, H), 0); ImageDraw.Draw(im).text((pad, base), ch, font=f, fill=255, anchor="ls")
            px = im.load(); img = [[1 if px[x, y] > 127 else 0 for x in range(W)] for y in range(H)]
            _thin(img, W, H); raw = _trace(img, W, H); out = []
            for l in raw:
                l = _rdp(l, 1.4)
                if len(l) >= 2 and (len(l) > 2 or math.hypot(l[0][0] - l[1][0], l[0][1] - l[1][1]) > 5): out.append([((x - pad) / PX, (base - y) / PX) for x, y in l])
                elif len(l) == 2 or len(l) == 1: out.append([((l[0][0] - pad) / PX, (base - l[0][1]) / PX)])  # dot
            _CACHE[key] = (out, adv)
    lines, adv = _CACHE[key]
    return [[(x * size, y * size) for x, y in l] for l in lines], adv * size


def naturalize(lines, advance, size, rnd, amount, slant=0.0):
    """one letter: random size (+-5 %), baseline shift (+-3 %), small rotation, extra slant; returns (lines, spacing factor)"""
    if not amount and not slant: return lines, 1.0
    s = 1 + rnd.uniform(-0.05, 0.05) * amount; dy = rnd.uniform(-0.03, 0.03) * size * amount
    rot = rnd.uniform(-0.05, 0.05) * amount; sh = slant + rnd.uniform(-0.04, 0.04) * amount
    c, sn = math.cos(rot), math.sin(rot); out = []
    for l in lines:
        pts = []
        for x, y in l:
            x, y = x * s, y * s; x, y = x * c - y * sn, x * sn + y * c; pts.append((x + sh * y, y + dy))
        out.append(pts)
    return out, 1 + rnd.uniform(-0.06, 0.06) * amount
