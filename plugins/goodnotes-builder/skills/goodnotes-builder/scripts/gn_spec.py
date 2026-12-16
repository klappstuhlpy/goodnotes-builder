#!/usr/bin/env python3
"""Spec -> .goodnotes.  python3 gn_spec.py spec.json OUT.goodnotes [--preview preview.png]

Spec (JSON):
{ "title": "...", "palette": "ocean", "paper": {"pattern":"squares","theme":"white"} | {"pdf":"x.pdf"} | null,
  "margin": 60, "gap": 24,
  "elements": [ {"type": "...", ...}, ... ] }
Element types: title, heading, text, callout, table, image, spacer, row   (see SKILL.md)
Elements flow top->bottom (cursor); give x/y/w to pin one. Page = 1091.3 x 1543.5 units.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, zipfile
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
PW, PH = 1091.3, 1543.5
S = 2.5  # raster pixels per page unit for generated images
UNIT = 11 / 6  # page units per pt
SIZES = {"a3": (841.89, 1190.55), "a4": (595.28, 841.89), "a5": (419.53, 595.28), "letter": (612.0, 792.0)}


def page_dims(paper, prev=None):
    """paper spec (+ previous dims) -> dict(w, h in pt; tag like 'a5_1' / 'a4_2'; units). size/orientation not given -> inherited"""
    paper = paper or {}; prev = prev or dict(name="a4", landscape=False, dims=SIZES["a4"])
    name, land, dims = prev["name"], prev["landscape"], prev["dims"]
    if "size" in paper:
        sz = paper["size"]
        if isinstance(sz, str): name = sz.lower(); dims = SIZES[name]
        else: name = "custom"; dims = (float(sz[0]), float(sz[1]))
    if "orientation" in paper: land = str(paper["orientation"]).lower().startswith("l")
    w, h = (dims[1], dims[0]) if land else dims
    return dict(name=name, landscape=land, dims=dims, w=w, h=h, tag="%s_%d" % (name, 2 if land else 1), uw=w * UNIT, uh=h * UNIT)


PALETTES = {
    "ocean":    dict(primary="#1f4e8c", green="#2e7d32", red="#b71c1c", orange="#e65100", purple="#6a1b9a", teal="#00796b", text="#263238", muted="#607d8b"),
    "forest":   dict(primary="#2e6b3a", green="#558b2f", red="#a33a2a", orange="#c77700", purple="#6d4c7d", teal="#00695c", text="#25302a", muted="#6b7d70"),
    "sunset":   dict(primary="#b23a48", green="#3f7d58", red="#8e2430", orange="#e07a1f", purple="#6a4c93", teal="#2a7f8f", text="#2d2230", muted="#7d6b78"),
    "graphite": dict(primary="#37474f", green="#2e7d32", red="#c62828", orange="#ef6c00", purple="#5e35b1", teal="#00838f", text="#212121", muted="#757575"),
}
FONT_DIRS = ["/usr/share/fonts/opentype/inter", "/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/truetype/liberation", "/usr/share/fonts/truetype/noto", "/Library/Fonts", "C:/Windows/Fonts"]
FONT_FILES = {False: ["Inter-Regular.otf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf", "NotoSans-Regular.ttf", "Arial.ttf", "arial.ttf"],
              True: ["Inter-Bold.otf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "NotoSans-Bold.ttf", "Arial Bold.ttf", "arialbd.ttf"]}
_fc = {}


def font(px, bold=False):
    k = (round(px), bold)
    if k not in _fc:
        f = None
        for d in FONT_DIRS:
            for n in FONT_FILES[bold]:
                p = os.path.join(d, n)
                if os.path.exists(p): f = ImageFont.truetype(p, k[0]); break
            if f: break
        _fc[k] = f or ImageFont.load_default()
    return _fc[k]


def tint(hexc, a=0.88):
    h = hexc.lstrip("#"); r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02x%02x%02x" % tuple(int(c + (255 - c) * a) for c in (r, g, b))


class Ctx:
    def __init__(self, spec):
        self.pal = PALETTES.get(spec.get("palette", "ocean"), PALETTES["ocean"])
        self.tmp = tempfile.mkdtemp(); self.n = 0
        self.images, self.boxes, self.rects, self.strokes = [], [], [], []
        self.pg = 0
        self.sizes = []
        self.handwritten = bool(spec.get("handwritten"))
        HAND.update(font=spec.get("hand_font"), natural=float(spec.get("hand_natural", 0)), slant=float(spec.get("hand_slant", 0)))
        self.flow = spec.get("text_layout", "flow") == "flow" and not self.handwritten  # flow = body text as typed page text (default); boxes = one movable text box per element
        self.paras = {}; self.flow_closed = set()
        self.text_up = float(spec.get("text_up", 0))  # lift typed text by this many page units (baseline vs. paper ruling); a pagebreak may set its own
        self.pen_decor = spec.get("decor", "pen") == "pen"
        self.base = ""
        self.mode = spec.get("mode", "card" if spec.get("editable") else "editable")  # editable | card | baked

    def col(self, c, default="text"):
        c = c or default
        return self.pal.get(c, c)

    def asset(self, im):
        self.n += 1; p = os.path.join(self.tmp, "a%02d.png" % self.n); im.save(p); return p


def wrap(text, f, maxw):
    out = []
    for para in text.split("\n"):
        words = para.split(" "); line = ""
        if not para: out.append(""); continue
        for w in words:
            t = (line + " " + w).strip()
            if f.getlength(t) <= maxw or not line: line = t
            else: out.append(line); line = w
        out.append(line)
    return out


def markup(text, color=None, bold=False, pal=None):
    """mini markup -> runs. **bold**  *italic*  __underline__  ~~strike~~  {red|coloured text}  (colour = palette name or #rrggbb; \\ escapes)"""
    pal = pal or {}
    runs = []; st = dict(bold=bold, italic=False, underline=False, strike=False); cols = [color]; buf = ""; i = 0

    def flush():
        nonlocal buf
        if buf:
            r = dict(t=buf)
            if cols[-1]: r["color"] = cols[-1]
            for k, v in st.items():
                if v: r[k] = True
            runs.append(r); buf = ""
    while i < len(text):
        c = text[i]
        if c == "\\" and i + 1 < len(text): buf += text[i + 1]; i += 2; continue
        if text.startswith("**", i): flush(); st["bold"] = not st["bold"] if not bold else st["bold"]; i += 2; continue
        if text.startswith("__", i): flush(); st["underline"] = not st["underline"]; i += 2; continue
        if text.startswith("~~", i): flush(); st["strike"] = not st["strike"]; i += 2; continue
        if c == "*": flush(); st["italic"] = not st["italic"]; i += 1; continue
        m = re.match(r"\{([#\w]+)\|", text[i:])
        if m: flush(); cols.append(pal.get(m.group(1), m.group(1))); i += m.end(); continue
        if c == "}" and len(cols) > 1: flush(); cols.pop(); i += 1; continue
        buf += c; i += 1
    flush()
    return runs or [dict(t="")]


def strip_markup(text): return "".join(r["t"] for r in markup(text))


def box_height(text, size, w, bold=False):
    n = len(wrap(strip_markup(text), font(size, bold), (w - 20) * 0.86))
    return n * size * 1.22 + 12


def rrect_img(w, h, fill, radius=14, accent=None, accent_w=10):
    im = Image.new("RGBA", (int(w * S), int(h * S)), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=int(radius * S), fill=fill)
    if accent: d.rounded_rectangle([0, 0, int(accent_w * S), im.height - 1], radius=int(radius * S / 2), fill=accent)
    return im


def flat(im, bg="#ffffff"):  # builder stores JPEG -> flatten transparency on white
    b = Image.new("RGB", im.size, bg); b.paste(im, mask=im.split()[3] if im.mode == "RGBA" else None); return b


# ---------- element renderers: return height; append primitives to ctx ----------
def place_image(ctx, path, x, y, w, kind="image"):
    im = Image.open(path); h = w * im.height / im.width
    ctx.images.append(dict(path=path, x=x, y=y, w=w, h=h, page=ctx.pg)); ctx.rects.append((x, y, w, h, kind, ctx.pg)); return h


def place_box(ctx, text, x, y, w, size, color, h=None, kind="text", bold=False):
    h = h or box_height(text, size, w, bold)
    runs = markup(text, color, bold, ctx.pal)
    for r in runs: r["color"] = ctx.col(r.get("color"), "text")
    ctx.boxes.append(dict(runs=runs, text="".join(r["t"] for r in runs), x=x, y=y, w=w, h=h, size=size, color=color, page=ctx.pg))
    ctx.rects.append((x, y, w, h, kind, ctx.pg)); return h



# ---------- pen strokes (handwriting objects): line / pen / dot / rect / ellipse / arrow / underline ----------
import math, random as _random
WIDTHS = {"thin": 2.0787, "medium": 5.2, "thick": 10.394, "small": 12.0, "large": 36.0}  # thin/thick = the two pen sizes measured in the sample files


def add_stroke(ctx, pts, color, width, line=False, hl=False, extra=None):
    # Standard: Striche als Pfad. line=True / extra["shape"]: native GoodNotes-Formstriche (Option "native": true)
    if not line and not extra and len(pts) >= 2: pts = densify(pts, 14.0)
    ctx.strokes.append(dict(points=[[round(float(px), 2), round(float(py), 2)] for px, py in pts], color=ctx.col(color, "text"),
                            width=WIDTHS.get(width, width) if isinstance(width, str) else float(width), line=line, page=ctx.pg, **({"highlighter": True} if hl else {}), **(extra or {})))


def densify(pts, step=14.0):
    out = [tuple(pts[0])]
    for a, b in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) // step))
        for i in range(1, n + 1): out.append((a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n))
    return out


def wobble(pts, amp, seed):
    if not amp: return pts
    r = _random.Random(seed); pts = densify(pts); drift = [0.0, 0.0]; out = []
    for i, (px, py) in enumerate(pts):
        drift = [drift[0] * 0.8 + r.uniform(-amp, amp) * 0.5, drift[1] * 0.8 + r.uniform(-amp, amp) * 0.5]
        out.append((px + drift[0], py + drift[1]))
    return out


def render_pen(ctx, el, x, y, w):
    t = el["type"]; color = el.get("color", "text"); width = el.get("width", "thin"); amp = el.get("wobble", 0); seed = len(ctx.strokes) + 7
    if t == "line":
        a = (el["x1"], el["y1"]) if "x1" in el else (x, y + 5); b = (el["x2"], el["y2"]) if "x2" in el else (x + w, y + 5)
        if amp: add_stroke(ctx, wobble([a, b], amp, seed), color, width)
        else: add_stroke(ctx, [a, b], color, width, line=bool(el.get("native")))
        return 0 if "x1" in el else 12
    if t == "underline":
        x1 = el.get("x1", x); x2 = el.get("x2", x1 + el.get("w", w)); yy = el.get("y1", y)
        add_stroke(ctx, wobble([(x1, yy), (x2, yy)], amp or 1.2, seed), color, width); return 0
    if t == "pen":
        pts = [tuple(p) for p in el["points"]]
        if el.get("closed"): pts.append(pts[0])
        add_stroke(ctx, wobble(pts, amp, seed) if amp else pts, color, width); return 0
    if t == "marker":  # Textmarker: halbtransparenter Strich (Größen small=12, medium=24, large=36)
        sz = {"small": 12.0, "medium": 24.0, "large": 36.0}.get(el.get("size", "medium"), el.get("size", 24.0)); col = el.get("color", "#ffff36")
        if "points" in el: pts = [tuple(p) for p in el["points"]]
        elif "x1" in el: pts = [(el["x1"], el["y1"]), (el["x2"], el["y2"])]
        else: pts = [(x, y + sz / 2), (x + el.get("w", w), y + sz / 2)]
        add_stroke(ctx, wobble(pts, amp, seed) if amp else pts, col, sz, hl=True); return 0 if ("x1" in el or "points" in el) else sz + 6
    if t == "dot":
        add_stroke(ctx, [(el["x"], el["y"])], color, el.get("width", "thick")); return 0
    if t == "rect":
        rw, rh = el.get("w", w), el.get("h", 100); pts = [(x, y), (x + rw, y), (x + rw, y + rh), (x, y + rh), (x, y)]
        if el.get("native"): add_stroke(ctx, [(x, y)], color, width, extra={"shape": {"rect": [x + rw / 2, y + rh / 2, rw, rh]}})
        else: add_stroke(ctx, wobble(pts, amp, seed) if amp else densify(pts, 60), color, width)
        return rh if "y" not in el else 0
    if t == "ellipse":
        rw, rh = el.get("w", w), el.get("h", 100); n = 48
        pts = [(x + rw / 2 + rw / 2 * math.cos(2 * math.pi * i / n - math.pi / 2), y + rh / 2 + rh / 2 * math.sin(2 * math.pi * i / n - math.pi / 2)) for i in range(n + 3)]
        if el.get("native"): add_stroke(ctx, [(x, y)], color, width, extra={"shape": {"ellipse": [x + rw / 2, y + rh / 2, rw / 2, rh / 2, 0.0]}})
        else: add_stroke(ctx, wobble(pts, amp, seed) if amp else pts, color, width)
        return rh if "y" not in el else 0
    if t == "arrow":
        x1, y1, x2, y2 = el["x1"], el["y1"], el["x2"], el["y2"]; ang = math.atan2(y2 - y1, x2 - x1); L = el.get("head", 28)
        if el.get("native"):  # native GoodNotes-Pfeil (Objekt mit Pfeilspitze)
            add_stroke(ctx, [(x1, y1), (x2, y2)], color, width if not isinstance(width, str) else 3.0, extra={"kind": "arrow"}); return 0
        add_stroke(ctx, wobble([(x1, y1), (x2, y2)], amp, seed) if amp else [(x1, y1), (x2, y2)], color, width, line=not amp)
        add_stroke(ctx, [(x2 - L * math.cos(ang - 0.45), y2 - L * math.sin(ang - 0.45)), (x2, y2), (x2 - L * math.cos(ang + 0.45), y2 - L * math.sin(ang + 0.45))], color, width); return 0
    raise ValueError(t)



# ---------- Handschrift aus Text (Hershey-Strichschrift, pip install Hershey-Fonts) ----------
UML = {"ä": "a", "ö": "o", "ü": "u", "Ä": "A", "Ö": "O", "Ü": "U"}


def chaikin(pts, n=2):
    """Ecken abrunden (Chaikin); Anfangs- und Endpunkt bleiben stehen"""
    for _ in range(n):
        if len(pts) < 3: return pts
        out = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            out += [(a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25), (a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75)]
        out.append(pts[-1]); pts = out
    return pts


HAND = {"font": None, "natural": 0.0, "slant": 0.0}   # defaults from the spec root (hand_font / hand_natural / hand_slant)


def _connect(segs):
    lines, cur = [], []
    for a, b in segs:
        if cur and abs(cur[-1][0] - a[0]) < 1e-6 and abs(cur[-1][1] - a[1]) < 1e-6: cur.append(b)
        else:
            if cur: lines.append(cur)
            cur = [a, b]
    if cur: lines.append(cur)
    return lines


def hand_polylines(text, size, font=None, natural=None, slant=None):
    """-> (polylines in px, y up from the baseline, width, height); umlauts = base letter + two dots; ss for the sharp s.
    font: Hershey name (rowmans, futural, scripts, cursive ...) or path to a .ttf/.otf (centre-line extraction, see handfont.py).
    natural 0..1: per-letter variation (size, baseline, rotation, spacing); slant: extra italic shear (0.2 = ~11 degrees)."""
    import zlib, handfont
    font = font or HAND["font"] or "rowmans"; natural = HAND["natural"] if natural is None else natural; slant = HAND["slant"] if slant is None else slant
    ttf = font.lower().endswith((".ttf", ".otf"))
    if not ttf:
        from HersheyFonts import HersheyFonts
        f = HersheyFonts(); f.load_default_font(font); f.normalize_rendering(size)
    text = text.replace("ß", "ss"); lines = []; cx = 0.0; rnd = _random.Random(zlib.crc32(text.encode())); cache = {}
    for ch in text:
        base = UML.get(ch, ch)
        if base not in cache:
            if ttf: ls, adv = handfont.ttf_glyph(font, base, size); cache[base] = (ls, adv + size * 0.04)
            else:
                segs = list(f.lines_for_text(base)); cache[base] = (_connect(segs), max([max(a[0], b[0]) for a, b in segs], default=size * 0.35) + size * 0.08)
        ls, w = cache[base]; ls = [list(l) for l in ls]
        if ch in UML: ls += [[(w * dx, size * 0.94), (w * dx + 0.4, size * 0.94 + 0.4)] for dx in (0.28, 0.58)]
        ls, k = handfont.naturalize(ls, w, size, rnd, natural, slant)
        for l in ls: lines.append([(cx + x, y) for x, y in l])
        cx += w * k
    return lines, cx, size


def render_hand(ctx, el, x, y, w):
    size = el.get("size", 40); font = el.get("font"); smooth = el.get("smooth", 1); color = el.get("color", "text"); width = el.get("width", "medium")
    lines, tw, th = hand_polylines(el["text"], size, font, el.get("natural"), el.get("slant"))
    x0 = el.get("x", x); y0 = el.get("y", y)
    for n, l in enumerate(lines):
        pts = [(x0 + px, y0 + size - py) for px, py in (chaikin(l, smooth) if smooth else l)]
        if len(pts) == 2 and abs(pts[0][0] - pts[1][0]) < 1 and abs(pts[0][1] - pts[1][1]) < 1: pts = pts[:1]
        if el.get("wobble") and len(pts) > 1: pts = wobble(pts, el["wobble"], n + 11)
        add_stroke(ctx, pts, color, width, line=False)
    return th * 1.5 if "y" not in el else 0



def pen_bar(ctx, x1, y1, x2, y2, color, width="thick"):
    """gezeichneter Balken/Strich (Handschriftobjekt) statt Bild"""
    add_stroke(ctx, wobble([(x1, y1), (x2, y2)], 0.8, len(ctx.strokes) + 3), color, width)


def hand_wrapped(ctx, text, x, y, w, size, color, font=None, width="thin", wobble_amp=0.4, bullet_indent=0):
    """Text als Handschrift mit Zeilenumbruch; Rückgabe: Höhe"""
    plain = strip_markup(text).replace("→", "->").replace("–", "-").replace("•", "-"); yy = y
    longest = max([hand_polylines(wd, size, font)[1] for wd in plain.split() if wd] or [0])
    if longest > w - 10: size = max(size * (w - 10) / longest, size * 0.55)  # lange Wörter: Schrift verkleinern
    for para in plain.split("\n"):
        words = para.split(" "); cur = ""
        lines = []
        for wd in words:
            test = (cur + " " + wd).strip()
            if cur and hand_polylines(test, size, font)[1] > w - 10: lines.append(cur); cur = wd
            else: cur = test
        lines.append(cur)
        for ln in lines:
            render_hand(ctx, {"text": ln, "size": size, "font": font, "color": color, "width": width, "wobble": wobble_amp, "x": x, "y": yy}, x, yy, w); yy += size * 1.45
    return yy - y


FLOW_TYPES = ("title", "heading", "text", "callout")


def flow_ok(ctx, el):
    """typed page text is used for plain text elements that are not pinned (x/y/w), not in a row, and only until the first non-text element of the page"""
    return (ctx.flow and el["type"] in FLOW_TYPES and ctx.pg not in ctx.flow_closed and el.get("mode") != "box" and not el.get("handwritten")
            and not ({"x", "y", "w"} & set(el)))


def flow_runs(ctx, text, color=None, bold=False):
    """mini markup -> runs of the typed text layer (bold + colour only; italic/underline/strike are not supported there)"""
    out = []
    for r in markup(text, None, bold, ctx.pal):
        d = dict(t=r["t"])
        if r.get("bold"): d["b"] = True
        c = r.get("color") or color
        if c: d["color"] = ctx.col(c)
        out.append(d)
    return out


def add_flow(ctx, el):
    """append the element as paragraphs (style h/s/p/b) of the page's typed text layer"""
    ps = ctx.paras.setdefault(ctx.pg, []); t = el["type"]; col = el.get("color"); n0 = len(ps)
    blank = lambda: ps.append(dict(runs=[dict(t="")], style="p"))
    if t == "title":
        ps.append(dict(runs=flow_runs(ctx, el["text"], col), style="h"))
        if el.get("sub"): ps.append(dict(runs=flow_runs(ctx, el["sub"]), style="p"))
        blank()
    elif t == "heading":
        if ps and "".join(r["t"] for r in ps[-1]["runs"]): blank()
        ps.append(dict(runs=flow_runs(ctx, el["text"], col), style="s"))
    elif t == "callout":
        if ps and "".join(r["t"] for r in ps[-1]["runs"]): blank()
        if el.get("title"): ps.append(dict(runs=flow_runs(ctx, el["title"], col, True), style="s"))
        for ln in el["text"].split("\n"): ps.append(dict(runs=flow_runs(ctx, ln), style="p"))
        blank()
    else:
        if "items" in el:
            for it in el["items"]: ps.append(dict(runs=flow_runs(ctx, it, col), style="b"))
        else:
            for ln in el.get("text", "").split("\n"): ps.append(dict(runs=flow_runs(ctx, ln, col), style="p")) if ln else blank()
        blank()


def flow_up(ctx, n0):
    for p_ in ctx.paras[ctx.pg][n0:]:
        if ctx.text_up: p_["up"] = ctx.text_up


def flow_close(ctx, top_gap):
    """first non-text element on a page: continue below the typed text (estimated height) and keep later text elements as boxes"""
    ps = ctx.paras.get(ctx.pg)
    if ps and ctx.pg not in ctx.flow_closed:
        sys.path.insert(0, HERE); from build_goodnotes import text_height
        ctx.flow_closed.add(ctx.pg)
        flat_ps = [dict(t="".join(r["t"] for r in p["runs"]), style=p["style"]) for p in ps]
        return text_height(flat_ps) + top_gap
    return None


def render(ctx, el, x, y, w):
    t = el["type"]; x = el.get("x", x); y = el.get("y", y); w = el.get("w", w)
    if t == "spacer": return el.get("h", 30)
    if t == "hand": return render_hand(ctx, el, x, y, w)
    if t in ("line", "underline", "pen", "dot", "rect", "ellipse", "arrow", "marker"): return render_pen(ctx, el, x, y, w)
    if el.get("handwritten", ctx.handwritten) and t in ("title", "heading", "text", "callout"):
        c = ctx.col(el.get("color"), "primary" if t != "text" else "text")
        if t == "title":
            h = hand_wrapped(ctx, el["text"], x, y, w, el.get("size", 48) * 1.0, c, width="medium"); pen_bar(ctx, x + 6, y + h, x + 6 + el.get("bar", 260), y + h, c); h += 14
            if el.get("sub"): h += hand_wrapped(ctx, el["sub"], x, y + h, w, el.get("sub_size", 22) * 1.3, ctx.col("muted"))
            return h
        if t == "heading":
            h = hand_wrapped(ctx, el["text"], x, y, w, el.get("size", 30) * 1.15, c, width="medium"); pen_bar(ctx, x + 6, y + h - 4, x + 6 + min(w, 220), y + h - 4, c, "medium"); return h + 8
        if t == "text":
            txt = el.get("text", "")
            if "items" in el: txt = "\n".join("- " + i for i in el["items"])
            return hand_wrapped(ctx, txt, x, y, w, el.get("size", 22) * 1.35, c)
        ttl = el.get("title"); h = 0; col = ctx.col(el.get("color"), "primary")
        if ttl: h += hand_wrapped(ctx, ttl, x + 22, y, w - 30, el.get("size", 21) * 1.45, col, width="medium")
        h += hand_wrapped(ctx, el["text"], x + 22, y + h, w - 30, el.get("size", 21) * 1.35, ctx.col("text"))
        pen_bar(ctx, x + 4, y, x + 4, y + h, col, "medium"); return h
    if t == "title":
        c = ctx.col(el.get("color"), "primary"); size = el.get("size", 48)
        h = place_box(ctx, el["text"], x, y, w, size, c, bold=True)
        bar = flat(rrect_img(el.get("bar", 260), 10, c, 5)); h += 4
        if ctx.pen_decor: pen_bar(ctx, x + 10, y + h + 5, x + 10 + el.get("bar", 260), y + h + 5, c)
        else: place_image(ctx, ctx.asset(bar), x + 10, y + h, el.get("bar", 260), "bar")
        h += 14
        if el.get("sub"): h += place_box(ctx, el["sub"], x, y + h, w, el.get("sub_size", 22), ctx.col("muted")) + 2
        return h
    if t == "heading":
        c = ctx.col(el.get("color"), "primary"); size = el.get("size", 30); mode = el.get("mode", "pill" if ctx.mode == "baked" else "text")
        if mode == "pill":  # picture pill, not editable
            f = font(size * S * 0.87, True); tw = f.getlength(el["text"]) / S; pw = min(w, el.get("w", tw + size * 1.4)); ph = size * 1.6
            im = rrect_img(pw, ph, c, ph / 2); d = ImageDraw.Draw(im)
            d.text((size * 0.7 * S, im.height / 2), el["text"], font=f, fill="#ffffff", anchor="lm")
            place_image(ctx, ctx.asset(flat(im)), x, y, pw, "heading"); return ph
        h = place_box(ctx, el["text"], x, y, w, size, c, bold=True)
        tw = min(w, font(size, True).getlength(strip_markup(el["text"])) + 30)
        if ctx.pen_decor: pen_bar(ctx, x + 10, y + h + 3, x + 10 + tw, y + h + 3, c, "medium")
        else: place_image(ctx, ctx.asset(flat(rrect_img(tw, 6, c, 3))), x + 10, y + h, tw, "bar")
        return h + 10
    if t == "text":
        size = el.get("size", 22); txt = el["text"] if "text" in el else ""
        if "items" in el: txt = "\n".join("• " + i for i in el["items"])
        return place_box(ctx, txt, x, y, w, size, ctx.col(el.get("color")), el.get("h"))
    if t == "callout":
        c = ctx.col(el.get("color"), "primary"); size = el.get("size", 21)
        title = strip_markup(el["title"]) if el.get("title") else None; body_m = el["text"]; body = strip_markup(body_m); pad = 22
        fb = font(size * S * 1.05, True); fr = font(size * S); lines = wrap(body, fr, (w - 2 * pad - 14) * S)
        th = (size * 1.4 + 10 if title else 0); h = pad * 2 + th + len(lines) * size * 1.3
        im = rrect_img(w, h, tint(c, 0.9), 14, c, 10); d = ImageDraw.Draw(im); ty = pad * S
        mode = el.get("mode", "bar" if ctx.mode == "editable" else ("card" if ctx.mode == "card" else "baked"))
        if mode == "bar":  # accent bar beside two movable text boxes: nothing overlaps
            bw = w - 30; hb = box_height(body, size, bw); ht = (size * 1.4 + 12) if title else 0
            if ctx.pen_decor: pen_bar(ctx, x + 4, y + 2, x + 4, y + ht + hb - 2, c, "medium")
            else: place_image(ctx, ctx.asset(flat(rrect_img(8, ht + hb, c, 4))), x, y, 8, "bar")
            by = y
            if title: place_box(ctx, title, x + 22, by, bw, size + 3, c, ht, bold=True); by += ht
            place_box(ctx, body_m, x + 22, by, bw, size, ctx.col("text"), hb); return ht + hb
        if mode == "card":  # card only; text goes into movable boxes laid on top (written after the images)
            place_image(ctx, ctx.asset(flat(im)), x, y, w, "card")
            bx, bw, by = x + 22, w - 30, y + pad - 8
            if title: place_box(ctx, title, bx, by, bw, size + 2, c, th, "card-text", bold=True); by += th
            place_box(ctx, body_m, bx, by, bw, size, ctx.col("text"), len(lines) * size * 1.25 + 14, "card-text")
            return h
        if title: d.text(((pad + 14) * S, ty), title, font=fb, fill=c); ty += th * S
        for ln in lines: d.text(((pad + 14) * S, ty), ln, font=fr, fill=ctx.col("text")); ty += size * 1.3 * S
        place_image(ctx, ctx.asset(flat(im)), x, y, w, "callout"); return h
    if t == "table":
        return render_table(ctx, el, x, y, w) if el.get("mode", "boxes" if ctx.mode != "baked" else "image") == "image" else render_table_boxes(ctx, el, x, y, w)
    if t == "image":
        return place_image(ctx, os.path.join(ctx.base, el["path"]), x, y, w)
    if t == "row":
        items = el["items"]; gap = el.get("gap", 30); spans = [i.get("span", 1) for i in items]
        unit = (w - gap * (len(items) - 1)) / sum(spans); cx = x; hs = []
        for it, sp in zip(items, spans):
            iw = unit * sp; hs.append(render(ctx, it, cx, y, iw)); cx += iw + gap
        return max(hs)
    raise ValueError("unknown element type " + t)


def render_table_boxes(ctx, el, x, y, w):
    """editable table: cells are movable text boxes (or handwriting); grid is drawn with pen strokes"""
    rows = el["rows"]; c = ctx.col(el.get("color"), "primary"); size = el.get("size", 21); ncol = len(rows[0])
    f = font(size); head = el.get("header", True); pen = ctx.pen_decor and el.get("lines", "pen") == "pen"
    weights = el.get("col_widths") or [max(max((f.getlength(l) for l in r[i].split("\n")), default=1) for r in rows) + 24 for i in range(ncol)]
    tot = sum(weights); cw = [w * v / tot for v in weights]; yy = y; ys = [y]
    for ri, r in enumerate(rows):
        hd = ri == 0 and head
        if el.get("handwritten", ctx.handwritten):
            if ri == 0:  # einheitliche Schriftgröße für die ganze Tabelle: so klein, dass das längste Wort jeder Spalte passt
                fit = 1.0
                for i in range(ncol):
                    for rr in rows:
                        for wd in strip_markup(str(rr[i])).split():
                            lw = hand_polylines(wd, size * 1.3)[1]
                            if lw > cw[i] - 22: fit = min(fit, (cw[i] - 22) / lw)
                fit = max(fit, 0.55)
            hs = []; xx = x
            for i in range(ncol):
                col = c if hd or i == 0 else ctx.col(el.get("cell_colors", {}).get(str(i), "text"))
                hs.append(hand_wrapped(ctx, str(r[i]), xx + 8, yy + 4, cw[i] - 12, size * 1.3 * fit, col, width="medium" if hd else "thin") + 8); xx += cw[i]
            rh = max(hs)
        else:
            hs = [box_height(str(r[i]), size, cw[i], hd or i == 0) for i in range(ncol)]; rh = max(hs); xx = x
            for i in range(ncol):
                col = c if hd or i == 0 else ctx.col(el.get("cell_colors", {}).get(str(i), "text"))
                place_box(ctx, str(r[i]), xx, yy, cw[i], size + (2 if hd else 0), col, rh, bold=hd or i == 0); xx += cw[i]
        yy += rh
        if pen:
            pen_bar(ctx, x, yy + 3, x + w, yy + 3, c if hd else tint(c, 0.3), "medium" if hd else "thin")
        else:
            place_image(ctx, ctx.asset(flat(rrect_img(w, 4 if hd else 2, c if hd else tint(c, 0.6), 1))), x, yy + 1, w, "line")
        yy += 6; ys.append(yy)
    if pen:  # Rahmen + Spaltenlinien von Hand
        pen_bar(ctx, x, y - 2, x + w, y - 2, c, "medium"); pen_bar(ctx, x, y - 2, x, yy - 3, c, "thin"); pen_bar(ctx, x + w, y - 2, x + w, yy - 3, c, "thin")
        xx = x
        for i in range(ncol - 1):
            xx += cw[i]; pen_bar(ctx, xx, y - 2, xx, yy - 3, tint(c, 0.3), "thin")
    return yy - y


def render_table(ctx, el, x, y, w):
    rows = el["rows"]; c = ctx.col(el.get("color"), "primary"); size = el.get("size", 21)
    f, fb = font(size * S), font(size * S, True); ncol = len(rows[0]); pad = 14 * S
    first_bold = el.get("first_col_bold", True); head = el.get("header", True)
    weights = el.get("col_widths") or [max(max((f.getlength(l) for l in r[i].split("\n")), default=1) for r in rows) + 2 * pad for i in range(ncol)]
    tot = sum(weights); pxw = w * S; cw = [pxw * v / tot for v in weights]
    cells = [[wrap(strip_markup(str(r[i])), fb if (head and ri == 0) or (first_bold and i == 0) else f, cw[i] - 2 * pad) for i in range(ncol)] for ri, r in enumerate(rows)]
    lh = size * 1.3 * S; rh = [max(len(cl) for cl in r) * lh + 2 * pad * 0.75 for r in cells]
    H = int(sum(rh)); im = Image.new("RGB", (int(pxw), H), "#ffffff"); d = ImageDraw.Draw(im); yy = 0
    for ri, r in enumerate(cells):
        hd = head and ri == 0
        d.rectangle([0, yy, pxw, yy + rh[ri]], fill=c if hd else (tint(c, 0.93) if ri % 2 == 0 else "#ffffff")); xx = 0
        for ci, cl in enumerate(r):
            ty = yy + pad * 0.75
            for ln in cl:
                d.text((xx + pad, ty), ln, font=fb if (hd or (first_bold and ci == 0)) else f, fill="#ffffff" if hd else (c if ci == 0 and first_bold else ctx.col("text"))); ty += lh
            xx += cw[ci]
        yy += rh[ri]
    d.rectangle([0, 0, pxw - 1, H - 1], outline=tint(c, 0.55), width=3)
    place_image(ctx, ctx.asset(im), x, y, w, "table"); return H / S


# ---------- preview + checks ----------
def draw_runs(d, k, b, ctx):
    """approximate rendering of a text box with its styled runs"""
    chars = []
    for r in b["runs"]: chars += [r] * len(r["t"])
    plain = "".join(r["t"] for r in b["runs"]); fnt = lambda r: font(b["size"] * k, bool(r.get("bold")))
    y = b["y"] * k + 6 * k; pos = 0
    for ln in wrap(plain, font(b["size"]), (b["w"] - 20) * 0.86):
        while pos < len(plain) and plain[pos] == "\n": pos += 1
        x = (b["x"] + 10) * k; i = 0
        while i < len(ln):
            r = chars[pos + i] if pos + i < len(chars) else b["runs"][-1]; j = i
            while j < len(ln) and (chars[pos + j] if pos + j < len(chars) else r) is r: j += 1
            seg = ln[i:j]; f = fnt(r); col = ctx.col(r.get("color"), "text")
            d.text((x, y), seg, font=f, fill=col); w = f.getlength(seg)
            if r.get("underline"): d.line([x, y + b["size"] * k * 1.05, x + w, y + b["size"] * k * 1.05], fill=col, width=1)
            if r.get("strike"): d.line([x, y + b["size"] * k * 0.55, x + w, y + b["size"] * k * 0.55], fill=col, width=1)
            x += w; i = j
        pos += len(ln) + (1 if pos + len(ln) < len(plain) and plain[pos + len(ln)] in " \n" else 0); y += b["size"] * 1.22 * k


def preview(ctx, pdf, out):
    k = 0.7; npg = ctx.pg + 1; outs = []
    for pg in range(npg):
        canvas = Image.new("RGB", (int(ctx.sizes[pg]["uw"] * k), int(ctx.sizes[pg]["uh"] * k)), "#ffffff")
        pp = (getattr(ctx, "page_papers", None) or [None] * npg)[pg]; pdf_pg = pp["pdf"] if pp else pdf
        if pdf_pg and os.path.exists(pdf_pg):
            tmp = os.path.join(ctx.tmp, "bg"); shutil.which("pdftoppm") and subprocess.run(["pdftoppm", "-r", "60", "-png", "-singlefile", pdf_pg, tmp], check=False)
            if os.path.exists(tmp + ".png"): canvas = Image.open(tmp + ".png").convert("RGB").resize(canvas.size)
        for im in [i for i in ctx.images if i["page"] == pg]:
            pic = Image.open(im["path"]).convert("RGB"); w = im["w"] * k; pic = pic.resize((int(w), int(w * pic.height / pic.width)))
            canvas.paste(pic, (int(im["x"] * k), int(im["y"] * k)))
        d = ImageDraw.Draw(canvas)
        ty = 100.0; kk = 1091.3 / 595.28  # typed page text (approximation of the app layout)
        for p_ in ctx.paras.get(pg, []):
            pt = 34 if p_["style"] == "h" else 18; f = font(pt * kk * k, p_["style"] in ("h", "s")); txt = ("• " if p_["style"] == "b" else "") + "".join(r["t"] for r in p_["runs"])
            lines = wrap(txt, f, (ctx.sizes[pg]["uw"] - 140) * k) if txt else [""]
            for ln in lines: d.text((70 * k, ty * k), ln, font=f, fill=(p_["runs"][0].get("color") or "#000000") if p_["runs"] else "#000000"); ty += pt * kk * 1.2
        for b in [i for i in ctx.boxes if i["page"] == pg]: draw_runs(d, k, b, ctx)
        for st in [i for i in ctx.strokes if i["page"] == pg]:
            pts = [(px * k, py * k) for px, py in st["points"]]; wd = max(1, int(st["width"] * k))
            sh = st.get("shape")
            if sh and "rect" in sh:
                cx, cy, rw, rh = sh["rect"]; d.rectangle([(cx - rw / 2) * k, (cy - rh / 2) * k, (cx + rw / 2) * k, (cy + rh / 2) * k], outline=st["color"], width=wd); continue
            if sh and "ellipse" in sh:
                cx, cy, rx, ry = sh["ellipse"][:4]; d.ellipse([(cx - rx) * k, (cy - ry) * k, (cx + rx) * k, (cy + ry) * k], outline=st["color"], width=wd); continue
            if st.get("kind") == "arrow" and len(pts) >= 2:
                (ax, ay), (bx, by) = pts[:2]; d.line([ax, ay, bx, by], fill=st["color"], width=wd); ang = math.atan2(by - ay, bx - ax)
                for sgn in (-1, 1): d.line([bx, by, bx - 28 * k * math.cos(ang + sgn * 0.45), by - 28 * k * math.sin(ang + sgn * 0.45)], fill=st["color"], width=wd)
                continue
            if len(pts) == 1: pts = [pts[0], (pts[0][0] + 0.3, pts[0][1])]
            if st.get("highlighter"):
                ov = Image.new("RGBA", canvas.size, (0, 0, 0, 0)); od = ImageDraw.Draw(ov); rgb = tuple(int(st["color"].lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
                od.line(pts, fill=rgb + (128,), width=wd, joint="curve"); canvas = Image.alpha_composite(canvas.convert("RGBA"), ov).convert("RGB"); d = ImageDraw.Draw(canvas); continue
            d.line(pts, fill=st["color"], width=wd, joint="curve")
            for (px, py) in (pts[0], pts[-1]): d.ellipse([px - wd / 2, py - wd / 2, px + wd / 2, py + wd / 2], fill=st["color"])
        o = out if npg == 1 else out.replace(".png", "_%d.png" % (pg + 1)); canvas.save(o); outs.append(o)
    return outs


def check(ctx):
    warn = []
    for i, (x, y, w, h, kind, pg) in enumerate(ctx.rects):
        if x < 0 or y < 0 or x + w > ctx.sizes[pg]["uw"] + 0.5 or y + h > ctx.sizes[pg]["uh"] + 0.5: warn.append("Seite %d: außerhalb der Seite: %s bei (%.0f,%.0f) %.0fx%.0f" % (pg + 1, kind, x, y, w, h))
        for (x2, y2, w2, h2, k2, pg2) in ctx.rects[i + 1:]:
            if pg2 != pg: continue
            if "card" in (kind, k2) and (kind == "card-text" or k2 == "card-text"): continue
            if min(x + w, x2 + w2) - max(x, x2) > 2 and min(y + h, y2 + h2) - max(y, y2) > 2:
                warn.append("Seite %d: Überlappung: %s (%.0f,%.0f) mit %s (%.0f,%.0f)" % (pg + 1, kind, x, y, k2, x2, y2))
    return warn


def verify(path):
    """structural self-test of a produced .goodnotes"""
    sys.path.insert(0, HERE); import build_goodnotes as b
    z = zipfile.ZipFile(path); names = set(z.namelist()); errs = []
    for need in ["schema.pb", "document.info.pb", "index.notes.pb", "index.attachments.pb", "index.search.pb", "index.events.pb", "thumbnail.jpg"]:
        if need not in names: errs.append("fehlt: " + need)
    for idx in ["index.notes.pb", "index.attachments.pb", "index.search.pb"]:
        for r in b.stream_read(z.read(idx)):
            f = {x[0]: x[2] for x in b.parse(r)}
            if f[2].decode() not in names: errs.append("%s verweist auf fehlende Datei %s" % (idx, f[2].decode()))
    for n in names:
        if n.startswith("notes/") and z.read(n):
            for r in b.stream_read(z.read(n)): b.parse(r)
    b.stream_read(z.read("index.events.pb"))
    return errs


def main():
    if "--version" in sys.argv:
        vp = os.path.join(HERE, "..", "VERSION"); print(open(vp).read().strip() if os.path.exists(vp) else "unbekannt"); return
    ap = argparse.ArgumentParser(); ap.add_argument("spec"); ap.add_argument("out"); ap.add_argument("--preview"); ap.add_argument("--export-pdf", metavar="OUT.pdf", help="additionally export the finished file as PDF (gn_pdf.py)"); ap.add_argument("--mode", choices=["editable", "card", "baked"], help="editable (default): all text in movable boxes; card: tinted cards behind boxes; baked: text inside pictures")
    a = ap.parse_args(); spec = json.load(open(a.spec, encoding="utf-8")); spec["mode"] = a.mode or spec.get("mode", "editable"); ctx = Ctx(spec); ctx.base = os.path.dirname(os.path.abspath(a.spec))
    global PW, PH
    m = spec.get("margin", 60); gap = spec.get("gap", 24); top = spec.get("top", m); y = top; ends = []; page_paper_spec = {}
    cur_dims = page_dims(spec.get("paper")); ctx.sizes.append(cur_dims); PW, PH = cur_dims["uw"], cur_dims["uh"]
    for el in spec["elements"]:
        if el["type"] == "pagebreak":
            ends.append(y); ctx.pg += 1; y = top
            if "text_up" in el: ctx.text_up = float(el["text_up"])
            if el.get("paper"): page_paper_spec[ctx.pg] = el["paper"]; cur_dims = page_dims(el["paper"], cur_dims)
            ctx.sizes.append(cur_dims); PW, PH = cur_dims["uw"], cur_dims["uh"]
            continue
        if flow_ok(ctx, el):
            n0 = len(ctx.paras.get(ctx.pg, [])); add_flow(ctx, el); flow_up(ctx, n0); continue
        if ctx.flow and el["type"] not in ("spacer",) and "y" not in el:
            ny = flow_close(ctx, gap)
            if ny is not None: y = max(y, ny)
        elif ctx.flow and el["type"] not in ("spacer",): flow_close(ctx, gap)
        h = render(ctx, el, m, y, PW - 2 * m)
        if "y" not in el and not (el["type"] in ("line", "arrow", "dot", "pen", "underline", "marker") and ({"x1", "x", "points"} & set(el))): y += h + el.get("gap", gap)
    ends.append(y)
    sys.path.insert(0, HERE); from paper import make_paper, geometry
    cache = {}
    def resolve(paper, dims):
        """paper spec -> dict(pdf, spacing, first, pattern, size, tag) (same spec + size -> same pdf path, so it is registered once)"""
        if not paper: return None
        key = json.dumps(paper, sort_keys=True) + dims["tag"]
        if key not in cache:
            if "pdf" in paper: cache[key] = dict(pdf=os.path.join(ctx.base, paper["pdf"]))
            else:
                pat, sp, fi = geometry(paper.get("pattern", "squares"), paper.get("spacing"), paper.get("first"))
                out = os.path.join(ctx.tmp, "paper%d.pdf" % len(cache))
                make_paper(out, pat, paper.get("theme", "white"), sp, fi, size=(dims["w"], dims["h"]))
                cache[key] = dict(pdf=out, spacing=sp, first=fi, pattern=pat, size=[dims["w"], dims["h"]], tag=dims["tag"])
        return cache[key]
    page_papers = []; cur = resolve(spec.get("paper"), ctx.sizes[0])
    for pg_i in range(ctx.pg + 1):
        if pg_i in page_paper_spec: cur = resolve(page_paper_spec[pg_i], ctx.sizes[pg_i])
        elif cur and ctx.sizes[pg_i]["tag"] != ctx.sizes[max(pg_i - 1, 0)]["tag"]: cur = resolve(spec.get("paper"), ctx.sizes[pg_i])
        page_papers.append(cur)
    pdf = page_papers[0]["pdf"] if page_papers[0] else None; ctx.page_papers = page_papers
    pages = [dict(boxes=[{k: v for k, v in b.items() if k != "page"} for b in ctx.boxes if b["page"] == i],
                  images=[{k: v for k, v in im.items() if k != "page"} for im in ctx.images if im["page"] == i],
                  strokes=[{k: v for k, v in st.items() if k != "page"} for st in ctx.strokes if st["page"] == i],
                  text=ctx.paras.get(i, []),
                  **({"paper": page_papers[i]} if page_papers[i] else {})) for i in range(ctx.pg + 1)]
    jp = os.path.join(ctx.tmp, "pages.json"); json.dump(pages, open(jp, "w", encoding="utf-8"), ensure_ascii=False)
    cmd = [sys.executable, os.path.join(HERE, "build_goodnotes.py"), a.out, "--title", spec.get("title", "Notizen"), "--pages", jp]
    if pdf: cmd += ["--pdf", pdf]
    subprocess.run(cmd, check=True)
    for w in check(ctx): print("WARNUNG:", w)
    for i, e in enumerate(ends):
        if e > ctx.sizes[i]["uh"]: print("WARNUNG: Seite %d: Inhalt (%.0f) länger als die Seite (%.0f) - 'pagebreak' einfügen" % (i + 1, e, ctx.sizes[i]["uh"]))
    errs = verify(a.out); print("Selbsttest:", "OK" if not errs else errs)
    if a.export_pdf: sys.path.insert(0, HERE); import gn_pdf; gn_pdf.export(a.out, a.export_pdf)
    if a.preview: print("Vorschau:", ", ".join(preview(ctx, pdf, a.preview)))


if __name__ == "__main__":
    main()
