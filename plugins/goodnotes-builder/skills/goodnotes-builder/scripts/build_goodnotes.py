#!/usr/bin/env python3
"""Build a .goodnotes file (experimental, reverse-engineered, UNTESTED in the real app).

Usage:
  build_goodnotes.py OUT.goodnotes --title "Titel" [--pdf paper_or_content.pdf] [--text content.json]

--pdf   one-page PDF used as the page background (replaces the grid paper).
        Page content (tables, drawings) can be baked into this PDF.
--text  JSON list of paragraphs -> editable typed text on the page, e.g.
        [{"t":"Titel","style":"h"}, {"t":"Normaler Text"}, {"t":"Punkt","style":"b"}, {"t":""}]
        styles: h = bold 34pt heading, p = normal 18pt (default), b = bullet, "" empty line
Both can be combined.
"""
import argparse, json, os, random, re, shutil, struct, subprocess, sys, tempfile, uuid, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TPL = os.path.join(HERE, "..", "template")
PAGE = "EEA1CE00-61BA-4081-AFFA-4458D05D4A50"
ATT = "A7F39DDD-6372-4423-B908-ACDFEBEAFBE7"
DOC = "89E371DF-B6CB-4696-BAD7-9C5F0B4CF538"
AUTHOR = 627257797277877708


# ---------- minimal protobuf codec ----------
def rv(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1
        r |= (c & 0x7F) << s; s += 7
        if not c & 0x80:
            return r, i


def wv(n):
    out = bytearray()
    while True:
        c = n & 0x7F; n >>= 7
        out.append(c | (0x80 if n else 0))
        if not n:
            return bytes(out)


def parse(b):
    i = 0; out = []
    while i < len(b):
        k, i = rv(b, i); f, w = k >> 3, k & 7
        if w == 0: v, i = rv(b, i)
        elif w == 1: v = b[i:i + 8]; i += 8
        elif w == 5: v = b[i:i + 4]; i += 4
        elif w == 2:
            l, i = rv(b, i); v = b[i:i + l]; i += l
        else: raise ValueError("wire type")
        out.append([f, w, v])
    return out


def enc(fields):
    out = bytearray()
    for f, w, v in fields:
        out += wv(f << 3 | w)
        if w == 0: out += wv(v)
        elif w == 2: out += wv(len(v)) + v
        else: out += v
    return bytes(out)


def stream_read(b):
    i = 0; out = []
    while i < len(b):
        l, i = rv(b, i); out.append(b[i:i + l]); i += l
    return out


def stream_write(recs):
    return b"".join(wv(len(r)) + r for r in recs)


def get(fields, f):
    return next(x for x in fields if x[0] == f)


# ---------- RTF for one paragraph ----------
def rtf_escape(t):
    o = []
    for ch in t:
        c = ord(ch)
        if ch in "\\{}": o.append("\\" + ch)
        elif c < 128: o.append(ch)
        else:
            try: o.append("\\'%02x" % ch.encode("cp1252")[0])
            except Exception: o.append("\\uc0\\u%d " % c)
    return "".join(o)


TABS = "".join("\\tx%d" % (560 * k) for k in range(1, 13))
LIST = ("{\\*\\listtable{\\list\\listtemplateid1\\listhybrid{\\listlevel\\levelnfc23\\levelnfcn23\\leveljc0\\leveljcn0"
        "\\levelfollow0\\levelstartat1\\levelspace360\\levelindent0{\\*\\levelmarker \\{disc\\}}{\\leveltext"
        "\\leveltemplateid1\\'01\\uc0\\u8226 ;}{\\levelnumbers;}\\fi-360\\li720\\lin720 }{\\listname ;}\\listid1}}\n"
        "{\\*\\listoverridetable{\\listoverride\\listid1\\listoverridecount0\\ls1}}\n\\deftab720\n")


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def make_rtf(p, last):
    """p: {"t":..,"style":"h|s|p|b"} or {"runs":[{"t":..,"color":"#rrggbb","b":true}], "style":..}"""
    style = p.get("style", "p")
    runs = p.get("runs") or [{"t": p.get("t", ""), "color": p.get("color"), "b": p.get("b")}]
    colors = []
    for r in runs:
        c = r.get("color")
        if c and c.lower() not in colors: colors.append(c.lower())
    cidx = {c: 3 + i for i, c in enumerate(colors)}
    ctbl = "{\\colortbl;\\red255\\green255\\blue255;\\red0\\green0\\blue0;" + "".join(
        "\\red%d\\green%d\\blue%d;" % hex2rgb(c) for c in colors) + "}\n"
    ectbl = "{\\*\\expandedcolortbl;;\\cssrgb\\c0\\c0\\c0;" + "".join(
        ("\\cssrgb\\c%d\\c%d\\c%d;" % tuple(round(v / 255 * 100000) for v in hex2rgb(c))) for c in colors) + "}\n"
    hdr = ("{\\rtf1\\ansi\\ansicpg1252\\cocoartf2908\n\\cocoatextscaling1\\cocoaplatform1"
           "{\\fonttbl\\f0\\fswiss\\fcharset0 Helvetica-Bold;\\f1\\fswiss\\fcharset0 Helvetica;}\n" + ctbl + ectbl)
    size = "\\fs68" if style == "h" else "\\fs36"
    bold_all = style in ("h", "s")
    body = ""
    up = "\\up%d " % round(2 * float(p["up"])) if p.get("up") else ""  # baseline shift in half-points (2 per page unit)
    for r in runs:
        col = "\\cf%d " % cidx[r["color"].lower()] if r.get("color") else "\\cf2 "
        if bold_all or r.get("b"): body += "\\f0\\b" + size + " " + col + up
        else: body += "\\f1\\b0\\fs36 " + col + up
        body += rtf_escape(r.get("t", ""))
    body += "\\f1\\b0\\fs36 \\cf2 \\up8 "
    end = "" if last else "\\\n"
    text_any = any(r.get("t") for r in runs)
    if style == "b":
        return (hdr + LIST + "\\pard\\tx620\\tx620\\tx620\\tx620\\tx620\\tx620\\tx620\\tx620\\pardeftab720\\li620\\fi-620"
                "\\sl-568\\slleading18\\pardirnatural\\partightenfactor0\n\\ls1\\ilvl0\n"
                "{\\listtext\t\\'95\t}\\'95\t" + body + end + "}")
    nat = "\\pardirnatural" if text_any else ""
    return (hdr + "\\pard" + TABS + "\\sl-568\\slleading18" + nat + "\\partightenfactor0\n\n" + body + end + "}")


def r32(): return random.getrandbits(32)
def uid(): return str(uuid.uuid4()).upper()


def build_notes(paras, base_counter):
    recs = []
    sites = []
    for i, p in enumerate(paras):
        u = uid(); rid = r32(); site = r32()
        last = i == len(paras) - 1
        rtf = make_rtf(p, last)
        pos = ([[1, 0, i]] if i else []) + [[2, 0, site]]
        ident = [[1, 0, 1], [2, 0, rid]]
        hdr = [[1, 2, u.encode()], [2, 2, enc(ident)], [8, 0, AUTHOR], [9, 0, base_counter + i],
               [10, 0, 1], [14, 0, 5381], [16, 0, 24]]
        reg = lambda: enc([[2, 2, enc([[2, 0, r32()]])]])
        body = [[1, 2, u.encode()], [2, 2, b""], [3, 2, rtf.encode("ascii")],
                [13, 2, enc([[1, 2, enc(pos)]])], [15, 2, enc(ident)], [25, 0, 1],
                [26, 2, reg()], [27, 2, reg()], [28, 0, 24]]
        recs += [enc(hdr), enc([[12, 2, enc(body)]])]
    return stream_write(recs)


def patch_events(path_in, title, att_size, with_text):
    recs = stream_read(open(path_in, "rb").read())
    # rec 0: document title
    r0 = parse(recs[0]); d = parse(get(r0, 30)[2]); t = parse(get(d, 2)[2])
    get(t, 1)[2] = title.encode(); get(d, 2)[2] = enc(t); get(r0, 30)[2] = enc(d); recs[0] = enc(r0)
    # rec 1: attachment size
    r1 = parse(recs[1]); a = parse(get(r1, 6)[2]); get(a, 5)[2] = att_size
    get(r1, 6)[2] = enc(a); recs[1] = enc(r1)
    if with_text:  # randomise ids of the page-content events (last 3 records)
        rid = random.getrandbits(64)
        for k in (-3, -2, -1):
            r = parse(recs[k])
            for fld in r:
                if fld[1] == 2 and fld[0] in (102, 104, 105):
                    s = parse(fld[2])
                    for x in s:
                        if x[1] == 2 and x[0] == 11: x[2] = uid().encode()
                        if fld[0] == 104 and x[0] == 15: x[2] = uid().encode()
                        if fld[0] == 105 and x[0] == 5: x[2] = rid
                        if fld[0] == 104 and x[0] == 12: x[2] = rid
                    fld[2] = enc(s)
            recs[k] = enc(r)
    return stream_write(recs)



BILD_PAGE = "32574A44-50BC-5864-ABB4-225B1F7BC7AB"
BILD_DOC = "FE14EF99-7F97-532C-BFC1-2B3FABDAF77B"
BILD_ATT = "23806F55-4AEF-4F89-9A2F-3CDA0E56E3C1"


def f32(*v): return b"".join(struct.pack("<f", x) for x in v)


def image_element(att, x, y, w, h, counter):
    """notes records (header + element) for one placed picture; units = page units (page is 1091.3 x 1543.5)."""
    u = uid(); ident = enc([[1, 0, 6], [2, 0, r32()]])
    hdr = enc([[1, 2, u.encode()], [2, 2, ident], [4, 2, att.encode()], [8, 0, AUTHOR], [9, 0, counter],
               [14, 0, 5381], [16, 0, 24]])
    pt = lambda a, b: enc([[1, 5, f32(a)], [2, 5, f32(b)]])
    rect = lambda a, b, c, d: enc([[1, 2, pt(a, b)], [2, 2, pt(c, d)]])
    inner = [[1, 2, u.encode()], [2, 2, rect(x, y, w, h)], [3, 2, rect(x + w / 2, y + h / 2, w, h)],
             [4, 2, att.encode()], [5, 2, enc([[1, 2, enc([[2, 0, r32()]])]])], [6, 0, 1], [15, 2, ident], [18, 0, 24]]
    return enc([[1, 2, enc(inner)]]), hdr


def image_events(att, size, page=None):
    """events records for one picture, cloned from the reference file and retargeted."""
    ref = stream_read(open(os.path.join(TPL, "bild_events.pb"), "rb").read())
    rid = random.getrandbits(64)
    out = []
    for k in (14, 16, 17):
        b = ref[k].replace(BILD_PAGE.encode(), (page or PAGE).encode()).replace(BILD_DOC.encode(), DOC.encode())
        b = b.replace(BILD_ATT.encode(), att.encode())
        r = parse(b)
        for fld in r:
            if fld[1] != 2 or fld[0] not in (6, 104, 105): continue
            sub = parse(fld[2])
            for x in sub:
                if x[0] == 11 and x[1] == 2: x[2] = uid().encode()
                if fld[0] == 104 and x[0] == 15: x[2] = uid().encode()
                if fld[0] == 105 and x[0] == 5: x[2] = rid
                if fld[0] == 104 and x[0] == 12: x[2] = rid
                if fld[0] == 6 and x[0] == 5: x[2] = size
            fld[2] = enc(sub)
        out.append(enc(r))
    return out


PAGE_W, PAGE_H, MARGIN, GAP = 1091.3, 1543.5, 70.0, 40.0


def text_height(paras):
    """rough height (page units) of the typed text: 1 pt = 1.833 units, ~0.5 em per char, 1.25 line spacing."""
    k = PAGE_W / 595.28; total = 100.0  # top margin
    for p in paras:
        txt = p.get("t", "") if "runs" not in p else "".join(r["t"] for r in p["runs"])
        pt = 34 if p.get("style") == "h" else 18
        per_line = max(10, int((PAGE_W - 2 * MARGIN - (40 if p.get("style") == "b" else 0)) / (pt * k * 0.52)))
        lines = max(1, -(-len(txt) // per_line))
        total += lines * pt * k * 1.2
    return total


def layout_images(imgs, paras):
    """images without x/y are stacked under the text, centred, scaled down to fit the page (never overlapping)."""
    from PIL import Image
    out = []; auto = []
    for im in imgs:
        pic = Image.open(im["path"]); ar = pic.height / pic.width
        d = dict(im); d["ar"] = ar
        (out if "y" in im and "x" in im else auto).append(d)
    for d in out:
        d["w"] = float(d.get("w", PAGE_W - 2 * MARGIN)); d["h"] = d["w"] * d["ar"]
    if auto:
        top = text_height(paras) + GAP
        avail = PAGE_H - MARGIN - top
        ws = [min(float(d.get("w", PAGE_W - 2 * MARGIN)), PAGE_W - 2 * MARGIN) for d in auto]
        need = sum(w * d["ar"] for w, d in zip(ws, auto)) + GAP * (len(auto) - 1)
        f = min(1.0, avail / need) if need > 0 else 1.0
        y = top
        for d, w in zip(auto, ws):
            w *= f; d["w"] = w; d["h"] = w * d["ar"]; d["x"] = (PAGE_W - w) / 2; d["y"] = y; y += d["h"] + GAP
        if f < 0.6: print("WARN: Text zu lang, Bilder stark verkleinert (%.0f%%)" % (f * 100))
    return out + auto


def lz4_literal(raw):
    """valid Apple 'bv41' stream using one literal-only LZ4 block (no compression needed)."""
    n = len(raw); tok = bytearray()
    if n < 15: tok.append(n << 4)
    else:
        tok.append(15 << 4); r = n - 15
        while r >= 255: tok.append(255); r -= 255
        tok.append(r)
    blk = bytes(tok) + raw
    return b"bv41" + struct.pack("<II", n, len(blk)) + blk + b"bv4$"


M1 = b"\xff" * 9 + b"\x01"
RUN_TAIL = b"\x1a)\n\x02\n\x00\x12\x0b\x08" + M1 + b"\x1a\x16\x08" + M1 + b"\x10" + M1   # constant tail of every run (decoded from samples)


def neg(n): return n & 0xFFFFFFFFFFFFFFFF


def make_blob(runs, size=21, color=None):
    """text box content = sequence of runs {1:text, 2:style, 3:const}.
    run: {"t":..,"color":"#rrggbb","bold":bool,"italic":bool,"underline":bool,"strike":bool,"size":pt}.
    style fields (decoded from samples): 1 strike, 2 underline, 3 colour{r,g,b,a f32}, 40 size f32, 50 italic, 60 bold(-30)/normal(-404), 70 f32 -404."""
    out = b""
    for r in runs:
        st = []
        if r.get("strike"): st.append([1, 0, 1])
        if r.get("underline"): st.append([2, 0, 1])
        c = r.get("color") or color
        if c:
            rr, gg, bb = hex2rgb(c)
            st.append([3, 2, enc([[1, 5, f32(rr / 255)], [2, 5, f32(gg / 255)], [3, 5, f32(bb / 255)], [4, 5, f32(1)]])])
        st.append([40, 5, f32(float(r.get("size", size)))])
        if r.get("italic"): st.append([50, 0, 1])
        st.append([60, 0, neg(-30 if r.get("bold") else -404)])
        st.append([70, 5, f32(-404.0)])
        out += enc([[1, 2, enc([[1, 2, r["t"].encode("utf-8")], [2, 2, enc(st)]]) + RUN_TAIL]])
    return out


def textbox_records(runs, x, y, w, size, color, counter, h=None):
    """free, movable text box (record type 21): 21.3 = {min w, max (wrap) w, min h, max h}; height grows with the text."""
    if isinstance(runs, str): runs = [{"t": runs}]
    ref = stream_read(open(os.path.join(TPL, "textbox_notes.pb"), "rb").read())
    hdr = parse(ref[0]); rec = parse(ref[1]); u = uid(); ident = [[1, 0, 1], [2, 0, r32()]]
    for f in hdr:
        if f[0] == 1: f[2] = u.encode()
        if f[0] == 2: f[2] = enc(ident)
        if f[0] == 9: f[2] = counter
    inner = parse(rec[0][2])
    text = "".join(r["t"] for r in runs); mx = max([float(r.get("size", size)) for r in runs] + [size])
    cpl = max(5, int((w - 20) / (mx * 0.52)))
    lines = sum(max(1, -(-len(l) // cpl)) for l in text.split("\n"))
    th = float(h) if h else lines * mx * 1.25 + 4
    tw = min(w - 20, max(len(l) for l in text.split("\n")) * mx * 0.52 + 6)
    for f in inner:
        if f[0] == 1: f[2] = u.encode()
        elif f[0] == 3: f[2] = enc(ident)
        elif f[0] == 7: f[2] = enc([[1, 2, enc([[1, 0, 1], [2, 0, r32()]])]])
        elif f[0] == 20:
            f[2] = enc([[1, 2, enc([[1, 5, f32(x)], [2, 5, f32(y)]])], [3, 5, f32(1)]])
        elif f[0] == 21:
            f[2] = enc([[3, 2, enc([[1, 5, f32(32)], [2, 5, f32(w)], [3, 5, f32(32)], [4, 5, struct.pack("<f", float("inf"))]])]])
        elif f[0] == 32:
            c = parse(f[2])
            for g in c:
                if g[0] == 2: g[2] = enc([[1, 5, f32(tw)], [2, 5, f32(th)]])
                if g[0] == 1:
                    one = parse(g[2])
                    for o in one:
                        if o[0] == 2: o[2] = lz4_literal(make_blob(runs, size, color))
                        if o[0] == 3: o[2] = struct.pack("<Q", random.getrandbits(64))
                    g[2] = enc(one)
            f[2] = enc(c)
    return enc(hdr), enc([[21, 2, enc(inner)]])


def textbox_events(page=None):
    ref = stream_read(open(os.path.join(TPL, "textbox_events.pb"), "rb").read()); rid = random.getrandbits(64); out = []
    for r in ref:
        r = r.replace(PAGE.encode(), (page or PAGE).encode())
        rr = parse(r)
        for fld in rr:
            if fld[1] != 2 or fld[0] not in (104, 105): continue
            sub = parse(fld[2])
            for x in sub:
                if x[0] == 11 and x[1] == 2: x[2] = uid().encode()
                if fld[0] == 104 and x[0] == 15: x[2] = uid().encode()
                if fld[0] == 105 and x[0] == 5: x[2] = rid
                if fld[0] == 104 and x[0] == 12: x[2] = rid
            fld[2] = enc(sub)
        out.append(enc(rr))
    return out


def make_thumbnail(pdf, out):
    if not shutil.which("pdftoppm"):  # poppler missing (typical on Windows): keep the template thumbnail
        print("Hinweis: pdftoppm (poppler) nicht gefunden - Vorschaubild der Vorlage bleibt erhalten", file=sys.stderr); return
    tmp = tempfile.mkdtemp()
    subprocess.run(["pdftoppm", "-r", "60", "-jpeg", "-singlefile", pdf, os.path.join(tmp, "t")], check=True)
    from PIL import Image
    Image.open(os.path.join(tmp, "t.jpg")).convert("RGB").resize((353, 499)).save(out, quality=85)


PAGE_EVENTS = None


def page_event_block(note_uuid, order_key, doc_uuid, paper_uuid):
    """events that create an additional page (decoded from a 2-page sample): page object + paging + note saved."""
    ref = stream_read(open(os.path.join(TPL, "page2_events.pb"), "rb").read())
    page_uuid = note_uuid[:-1] + chr(ord(note_uuid[-1]) - 1) if note_uuid[-1] in "BCDEF123456789" else note_uuid
    out = []
    for r in ref:
        r = (r.replace(b"4C950179-770A-4266-9E42-0AF2251F587A", page_uuid.encode())
              .replace(b"4C950179-770A-4266-9E42-0AF2251F587B", note_uuid.encode())
              .replace(b"25080CCB-D638-4EA9-8F37-6F3E5E7A7B6E", doc_uuid.encode())
              .replace(b"F9E53CF3-D317-41A5-8726-88EE90C48111", paper_uuid.encode())
              .replace(b"AM~SA", order_key.encode()))
        rr = parse(r)
        for fld in rr:
            if fld[1] == 2 and fld[0] in (10, 54, 102, 104, 105):
                sub = parse(fld[2])
                for x in sub:
                    if x[0] == 11 and x[1] == 2: x[2] = uid().encode()
                fld[2] = enc(sub)
        out.append(enc(rr))
    return out, page_uuid


# ---------- handwriting strokes (decoded from samples: dots and lines in black/blue, small/large) ----------
# Stroke blob = Apple bv41 container around a typed binary "tpl" block:
#   "tpl\0" u32 total_len, schema "vuA(v)A(S(uu))A(S(uuuu))vA(f)\0", then (little endian)
#   v=u16 (2) | u=f32 pen width | A(v)=u32 n + n*u16 commands (0=move, 1=quad) | A(S(uu))=u32 n + n*(f32 x,y) move points
#   | A(S(uuuu))=u32 n + n*(f32 cx,cy,x,y) quad segments | v=u16 (1) | A(f)=u32 n + n*f32 (unused, 0)
# Straight lines are stored as a "shape" (field 9: two end points) with an empty path, freehand strokes as the path.
TPL_SCHEMA = b"vuA(v)A(S(uu))A(S(uuuu))vA(f)\x00"


def hexcolor(c):
    c = c.lstrip("#"); return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))


def stroke_typed(path, width):
    """path = None (shape stroke, empty path) or list of (x, y) points (>=1) -> typed block bytes"""
    cmds, moves, quads = [], [], []
    if path:
        pts = list(path)
        if len(pts) == 1: pts = [pts[0], (pts[0][0] + 0.3, pts[0][1] + 0.1)]
        cmds = [0] + [1] * (len(pts) - 1); moves = [pts[0]]
        for i in range(1, len(pts)):
            p, q = pts[i - 1], pts[i]
            quads.append((p[0] + (q[0] - p[0]) * 0.5, p[1] + (q[1] - p[1]) * 0.5, q[0], q[1]))
    body = struct.pack("<H", 2) + struct.pack("<f", width) + struct.pack("<I", len(cmds)) + b"".join(struct.pack("<H", c) for c in cmds)
    body += struct.pack("<I", len(moves)) + b"".join(f32(*m) for m in moves)
    body += struct.pack("<I", len(quads)) + b"".join(f32(*q) for q in quads)
    body += struct.pack("<H", 1) + struct.pack("<I", 0)
    raw = b"tpl\x00" + struct.pack("<I", 8 + len(TPL_SCHEMA) + len(body)) + TPL_SCHEMA + body
    return raw


def shape_geom(g, pt=None):
    """geometry message of a native shape: line = two points inside one message; rect = (center, size); ellipse = (center, radii, rotation)"""
    pt = pt or (lambda p: enc([[1, 5, f32(p[0])], [2, 5, f32(p[1])]]))
    if "line" in g: return enc([[1, 2, pt(g["line"][0])], [1, 2, pt(g["line"][1])]])
    if "rect" in g: c = g["rect"]; return enc([[1, 2, pt(c[0:2])], [2, 2, pt(c[2:4])]])
    c = g["ellipse"]; return enc([[1, 2, pt(c[0:2])], [2, 2, pt(c[2:4])], [3, 5, f32(c[4] if len(c) > 4 else 0.0)]])


def stroke_records(st, counter, order):
    """notes records (header + stroke) for one pen stroke.
    st: {"points": [[x,y],..] , "color": "#rrggbb", "width": 2.0787, "line": true (2 points -> straight-line shape)}"""
    u = uid(); ident = enc([[1, 0, 2], [2, 0, r32()]]); pts = [tuple(map(float, p)) for p in st["points"]]
    width = float(st.get("width", 2.0787)); col = hexcolor(st.get("color", "#1e1b1b"))
    hdr = enc([[1, 2, u.encode()], [2, 2, ident], [8, 0, AUTHOR], [9, 0, counter], [14, 0, 5381], [16, 0, 24]])
    hl = bool(st.get("highlighter")); alpha = float(st.get("alpha", 0.5 if hl else 1.0))
    line = st.get("line", False) and len(pts) == 2
    pt = lambda p: enc([[1, 5, f32(p[0])], [2, 5, f32(p[1])]])
    geom = st.get("shape")  # native outline shapes: {"rect": [cx, cy, w, h]} | {"ellipse": [cx, cy, rx, ry, rot]}
    if line: geom = {"line": [pts[0], pts[1]]}
    typed = stroke_typed(None if geom else pts, width)
    shape = b""
    if geom: shape = enc([[1 if "line" in geom else 3 if "rect" in geom else 4, 2, shape_geom(geom, pt)], [5, 2, enc([[2, 0, 1]])], [15, 5, f32(width)]])
    id7 = enc([[1, 2, enc(([[1, 0, order]] if order else []) + [[2, 0, r32()]])]])
    inner = [[1, 2, u.encode()], [2, 2, lz4_literal(typed)], [4, 2, enc([[1, 5, f32(col[0])], [2, 5, f32(col[1])], [3, 5, f32(col[2])], [4, 5, f32(alpha)]])]] + ([[5, 0, 1]] if hl else []) + [
             [6, 2, b""], [7, 2, id7], [9, 2, shape], [15, 2, ident], [20, 2, b""], [21, 0, 24]]
    return hdr, enc([[7, 2, enc(inner)]])


def arrow_records(st, counter, order):
    """native straight arrow object (record type 22, format version 31): start, end and midpoint + style (width, colour)."""
    u = uid(); ident = enc([[1, 0, 1], [2, 0, r32()]]); p0, p1 = [tuple(map(float, p)) for p in st["points"][:2]]
    hdr = enc([[1, 2, u.encode()], [2, 2, ident], [8, 0, AUTHOR], [9, 0, counter], [14, 0, 5381], [16, 0, 31]])
    pt = lambda p: enc([[1, 5, f32(p[0])], [2, 5, f32(p[1])]])
    mid = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2); col = hexcolor(st.get("color", "#1e1b1b"))
    geo = enc([[1, 2, enc([[1, 2, pt(p0)]])], [3, 2, enc([[1, 2, pt(p1)]])], [5, 2, enc([[2, 2, pt(mid)]])]])
    style = enc([[1, 5, f32(float(st.get("width", 3.0)))], [2, 2, enc([[1, 2, b""]])],
                 [3, 2, enc([[1, 2, enc([[1, 5, f32(col[0])], [2, 5, f32(col[1])], [3, 5, f32(col[2])], [4, 5, f32(1.0)]])]])]])
    id7 = enc([[1, 2, enc(([[1, 0, order]] if order else []) + [[2, 0, r32()]])]])
    return hdr, enc([[22, 2, enc([[1, 2, u.encode()], [2, 0, 31], [3, 2, ident], [7, 2, id7], [21, 2, geo], [31, 0, 1], [32, 2, style]])]])


def parse_stroke_typed(raw):
    """inverse of stroke_typed (used by tests / analysis): -> (width, cmds, moves, quads)"""
    i = 8 + raw[8:].index(b"\x00") + 1
    (ver,) = struct.unpack_from("<H", raw, i); i += 2
    (w,) = struct.unpack_from("<f", raw, i); i += 4
    (n,) = struct.unpack_from("<I", raw, i); i += 4; cmds = list(struct.unpack_from("<%dH" % n, raw, i)); i += 2 * n
    (n,) = struct.unpack_from("<I", raw, i); i += 4; moves = [struct.unpack_from("<ff", raw, i + 8 * k) for k in range(n)]; i += 8 * n
    (n,) = struct.unpack_from("<I", raw, i); i += 4; quads = [struct.unpack_from("<ffff", raw, i + 16 * k) for k in range(n)]; i += 16 * n
    return w, cmds, moves, quads



SCALE = 11 / 6  # page units per PDF point (exact: A4 = 595.28 x 841.89 pt = 1091.347 x 1543.465 units, as in GoodNotes files)


def paper_size(rec, wh, tag):
    """page size of a paper object (event 2): field 8 = (width, height) in page units, 9 = name '<uuid>_<size>_<orient>_2 - White',
    18.1 = writing area (44, 58.667)-(W-88, H-117.29). wh = (w_pt, h_pt)."""
    if not wh: return rec
    W, H = wh[0] * SCALE, wh[1] * SCALE; r = parse(rec); p = parse(get(r, 2)[2])
    for x in p:
        if x[0] == 8: x[2] = enc([[1, 5, f32(W)], [2, 5, f32(H)]])
        elif x[0] == 9 and tag: x[2] = re.sub(r"_[a-z0-9]+_[12]_2 -", "_%s_2 -" % tag, x[2].decode()).encode()
        elif x[0] == 18:
            sub = parse(x[2])
            for y in sub:
                if y[0] == 1:
                    y[2] = enc([[1, 2, enc([[1, 5, f32(44.0)], [2, 5, f32(58.667)]])], [2, 2, enc([[1, 5, f32(W - 88.0)], [2, 5, f32(H - 117.36)]])]])
            x[2] = enc(sub)
    get(r, 2)[2] = enc(p); return enc(r)


def paper_geometry(rec, spacing, first, pattern, height=1543.5):
    """patch ruling metadata of a paper object (event 2): f64 7 and 12.1 = spacing in page units,
    18.2 = spacing - 0.5pt, 18.1.1.y = start of the writing area (lined paper: first line - 1 spacing)."""
    if not spacing: return rec
    u = spacing * SCALE; r = parse(rec); p = parse(get(r, 2)[2])
    for x in p:
        if x[0] == 7: x[2] = struct.pack("<d", u)
        elif x[0] == 12:
            sub = parse(x[2]); sub[0][2] = struct.pack("<d", u); x[2] = enc(sub)
        elif x[0] == 18:
            sub = parse(x[2])
            for y in sub:
                if y[0] == 2: y[2] = f32(u - 0.5 * SCALE)
                if y[0] == 1 and pattern == "lines":
                    rr = parse(y[2]); p1 = parse(rr[0][2]); p1[1][2] = f32((first + 0.5) * SCALE - u); rr[0][2] = enc(p1)
                    p2 = parse(rr[1][2]); p2[1][2] = f32(height - 121.0); rr[1][2] = enc(p2); y[2] = enc(rr)
            x[2] = enc(sub)
    get(r, 2)[2] = enc(p); return enc(r)


def extra_paper_events(att, paper, name_uuid, size, spacing, first, pattern, wh=None, tag=None):
    """events that register an additional paper (attachment + paper object), cloned from a sample"""
    recs = stream_read(open(os.path.join(TPL, "paper_events.pb"), "rb").read()); out = []
    for r in recs:
        r = (r.replace(b"6D97E1D4-64AF-49BC-B6CD-4849DE372740", att.encode())
              .replace(b"7A7CDF23-0561-41AC-90E6-CFA4B597721F", paper.encode())
              .replace(b"9FE8F365-4BEE-5057-8573-1A56C77CAC19", name_uuid.encode())
              .replace(b"25080CCB-D638-4EA9-8F37-6F3E5E7A7B6E", DOC.encode()))
        rr = parse(r)
        for fld in rr:
            if fld[1] == 2 and fld[0] in (2, 6):
                sub = parse(fld[2])
                for x in sub:
                    if x[0] == 11 and x[1] == 2: x[2] = uid().encode()
                    if fld[0] == 6 and x[0] == 5: x[2] = size
                fld[2] = enc(sub)
        if rr[1][0] == 2:
            rec2 = paper_size(enc(rr), wh, tag)
            out.append(paper_geometry(rec2, spacing, first, pattern, wh[1] * SCALE if wh else 1543.5))
        else: out.append(enc(rr))
    return out



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--title", default="Notizen")
    ap.add_argument("--pdf"); ap.add_argument("--text")
    ap.add_argument("--boxes", help='JSON [{"runs":[{"t":..,"bold":true,"color":"#rrggbb"}] | "text":..,"x":..,"y":..,"w":..,"size":21,"color":..}]')
    ap.add_argument("--images", help='JSON [{"path":"x.png","x":100,"y":600,"w":800}]')
    ap.add_argument("--pages", help='JSON [{"boxes":[..],"images":[..],"text":[..]}, ...] one entry per page (overrides --text/--boxes/--images)')
    a = ap.parse_args()
    work = tempfile.mkdtemp(); root = os.path.join(work, "d")
    shutil.copytree(os.path.join(TPL, "blank"), root)
    if a.pages: pages = json.load(open(a.pages, encoding="utf-8"))
    else:
        pages = [dict(text=json.load(open(a.text, encoding="utf-8")) if a.text else [],
                      boxes=json.load(open(a.boxes, encoding="utf-8")) if a.boxes else [],
                      images=json.load(open(a.images, encoding="utf-8")) if a.images else [])]
    p0 = (pages[0].get("paper") or {})
    if p0.get("pdf"): a.pdf = p0["pdf"]
    pdf = a.pdf or os.path.join(root, "attachments", ATT)
    if a.pdf: shutil.copy(a.pdf, os.path.join(root, "attachments", ATT))
    from PIL import Image
    def _nid():
        while True:
            u = uid()
            if u[-1] in "BCDEF23456789": return u
    note_ids = [PAGE] + [_nid() for _ in pages[1:]]
    evs_content, att_index, notes_out = [], [], []
    extra_att = []
    page_blocks = []
    for pi, pg in enumerate(pages):
        npg = note_ids[pi]; paras = pg.get("text", []); boxes = pg.get("boxes", [])
        imgs = layout_images(pg.get("images", []), paras)
        recs, evs = [], []; base = 4244900 + 1000 * pi
        for n, im in enumerate(imgs):
            att = uid(); pic = Image.open(im["path"]).convert("RGB")
            dst = os.path.join(root, "attachments", att); pic.save(dst, "JPEG", quality=92)
            el, hd = image_element(att, float(im["x"]), float(im["y"]), float(im["w"]), float(im["h"]), base + n)
            recs += [hd, el]; evs += image_events(att, os.path.getsize(dst), npg); att_index.append(att)
        for n, bx in enumerate(boxes):
            runs = bx.get("runs") or [{"t": bx["text"]}]
            hd, el = textbox_records(runs, float(bx["x"]), float(bx["y"]), float(bx.get("w", 400)), float(bx.get("size", 21)), bx.get("color"), base + 500 + n, bx.get("h"))
            recs += [hd, el]; evs += textbox_events(npg)
        for n, st in enumerate(pg.get("strokes", [])):
            hd, el = (arrow_records if st.get("kind") == "arrow" else stroke_records)(st, base + 700 + n, n)
            recs += [hd, el]; evs += textbox_events(npg)
        if paras and pi: evs += textbox_events(npg)
        notes = (stream_write(recs) if recs else b"") + (build_notes(paras, base + 800) if paras else b"")
        notes_out.append((npg, notes)); evs_content.append(evs)
    has = any(len(n) for _, n in notes_out)
    src = os.path.join(TPL, "events_with_text.pb" if has else "blank/index.events.pb")
    ev = patch_events(src, a.title, os.path.getsize(os.path.join(root, "attachments", ATT)), has)
    er = stream_read(ev)
    paper_uuid = [x[2] for x in parse(er[2]) if x[0] == 1][0].decode()
    if has: er = er[:-1] + evs_content[0] + er[-1:]
    if len(pages) > 1: er = [r.replace(b"O3oBn", b"4N5R-") for r in er]  # first page must sort before later pages
    er[2] = paper_size(er[2], p0.get("size"), p0.get("tag"))
    er[2] = paper_geometry(er[2], p0.get("spacing"), p0.get("first"), p0.get("pattern"), p0["size"][1] * SCALE if p0.get("size") else 1543.5)
    import hashlib
    keys = ["AM~SA"] + ["%sM~SA" % chr(ord("B") + i) for i in range(len(pages))]
    known = {os.path.abspath(a.pdf) if a.pdf else None: paper_uuid}; extra_att = []
    for pi in range(1, len(pages)):
        pp = pages[pi].get("paper") or {}; src = pp.get("pdf")
        key = os.path.abspath(src) if src else (os.path.abspath(a.pdf) if a.pdf else None)
        if key not in known:  # a different paper than any seen so far: register it
            att = uid(); dst = os.path.join(root, "attachments", att); shutil.copy(src, dst)
            digest = hashlib.sha256(open(dst, "rb").read()).hexdigest()
            pap = str(uuid.uuid5(uuid.NAMESPACE_URL, "paper2" + digest)).upper(); nm = str(uuid.uuid5(uuid.NAMESPACE_URL, digest)).upper()
            shutil.copy(os.path.join(root, "search", ATT), os.path.join(root, "search", att))
            er += extra_paper_events(att, pap, nm, os.path.getsize(dst), pp.get("spacing"), pp.get("first"), pp.get("pattern"), pp.get("size"), pp.get("tag"))
            known[key] = pap; att_index.append(att); extra_att.append(att)
        blk, _ = page_event_block(note_ids[pi], keys[pi - 1] if pi == 1 else keys[pi - 1], DOC, known[key])
        er += blk + evs_content[pi]
    ev = stream_write(er)
    open(os.path.join(root, "index.events.pb"), "wb").write(ev)
    for npg, notes in notes_out: open(os.path.join(root, "notes", npg), "wb").write(notes)
    open(os.path.join(root, "index.notes.pb"), "wb").write(stream_write([enc([[1, 2, n.encode()], [2, 2, ("notes/" + n).encode()]]) for n in note_ids]))
    if extra_att:
        isr = os.path.join(root, "index.search.pb"); cur = open(isr, "rb").read()
        for att in extra_att: cur += stream_write([enc([[1, 2, att.encode()], [2, 2, ("search/" + att).encode()], [3, 0, 1]])])
        open(isr, "wb").write(cur)
    if att_index:
        ia = os.path.join(root, "index.attachments.pb"); cur = open(ia, "rb").read()
        for att in att_index:
            cur += stream_write([enc([[1, 2, att.encode()], [2, 2, ("attachments/" + att).encode()]])])
        open(ia, "wb").write(cur)
    shutil.copy(pdf, os.path.join(work, "t.pdf"))
    make_thumbnail(os.path.join(work, "t.pdf"), os.path.join(root, "thumbnail.jpg"))
    # fresh attachment id + content-derived paper id, so GoodNotes cannot reuse a cached paper
    import hashlib
    new_att = uid()
    new_paper = str(uuid.uuid5(uuid.NAMESPACE_URL, hashlib.sha256(open(os.path.join(root, "attachments", ATT), "rb").read()).hexdigest())).upper()
    for fn in ["index.events.pb", "index.attachments.pb", "index.search.pb"]:
        fp = os.path.join(root, fn); bb = open(fp, "rb").read()
        bb = bb.replace(ATT.encode(), new_att.encode()).replace(b"9FE8F365-4BEE-5057-8573-1A56C77CAC19", new_paper.encode())
        open(fp, "wb").write(bb)
    os.rename(os.path.join(root, "attachments", ATT), os.path.join(root, "attachments", new_att))
    os.rename(os.path.join(root, "search", ATT), os.path.join(root, "search", new_att))
    order = ["document.info.pb", "index.search.pb", "index.notes.pb", "search/" + new_att] + ["notes/" + n for n in note_ids] + ["search/" + x for x in extra_att] + \
            ["index.events.pb", "thumbnail.jpg", "index.attachments.pb", "attachments/" + new_att] + ["attachments/" + x for x in att_index] + ["schema.pb"]
    with zipfile.ZipFile(a.out, "w", zipfile.ZIP_DEFLATED) as z:
        for n in order: z.write(os.path.join(root, n), n)
    print("written", a.out, "(%d Seite%s)" % (len(pages), "n" if len(pages) != 1 else ""))


if __name__ == "__main__":
    main()
