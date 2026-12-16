#!/usr/bin/env python3
"""Export: .goodnotes -> PDF.   python gn_pdf.py IN.goodnotes OUT.pdf

Reads the (reverse-engineered, see docs/FORMAT.md) container and redraws every page on top of its paper PDF:
pen strokes (freehand, shapes, highlighter), arrows, free text boxes, typed page text (RTF), images.
Works reliably for files made by this builder; for arbitrary GoodNotes files unknown record types are skipped
(a warning lists them) and typed page text is positioned by estimation (the real layout engine is not known).
Needs: reportlab, Pillow, pypdf."""
import io, math, os, re, struct, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from build_goodnotes import parse, stream_read, SCALE  # protobuf helpers + units per pt

U = lambda f: 1 / SCALE  # page units -> pt


def f32(b): return struct.unpack("<f", b)[0]
def fields(b, f): return [x for x in parse(b) if x[0] == f]
def first(b, f, default=None):
    r = fields(b, f); return r[0][2] if r else default
def point(b):
    d = {x[0]: f32(x[2]) for x in parse(b) if x[1] == 5}; return d.get(1, 0.0), d.get(2, 0.0)
def rgba(b):
    d = {x[0]: f32(x[2]) for x in parse(b) if x[1] == 5}; return d.get(1, 0.0), d.get(2, 0.0), d.get(3, 0.0), d.get(4, 1.0)


# ---------- Apple bv41 (LZ4 block) ----------
def lz4_block(src, size):
    out = bytearray(); i = 0
    while i < len(src):
        t = src[i]; i += 1; n = t >> 4
        if n == 15:
            while True:
                c = src[i]; i += 1; n += c
                if c != 255: break
        out += src[i:i + n]; i += n
        if i >= len(src): break
        off = src[i] | src[i + 1] << 8; i += 2; m = t & 15
        if m == 15:
            while True:
                c = src[i]; i += 1; m += c
                if c != 255: break
        m += 4
        for _ in range(m): out.append(out[-off])
    return bytes(out)


def bv41(b):
    """container: ('bv41' u32 raw u32 comp data)* 'bv4$'; also accepts uncompressed ('bv4-') blocks"""
    out = b""; i = 0
    while b[i:i + 4] in (b"bv41", b"bv4-"):
        if b[i:i + 4] == b"bv41":
            raw, comp = struct.unpack("<II", b[i + 4:i + 12]); out += lz4_block(b[i + 12:i + 12 + comp], raw); i += 12 + comp
        else:
            raw = struct.unpack("<I", b[i + 4:i + 8])[0]; out += b[i + 8:i + 8 + raw]; i += 8 + raw
    return out


# ---------- strokes ----------
def decode_stroke(blob):
    """typed 'tpl' block -> (width, [subpaths]) ; subpath = [("M",x,y) | ("Q",cx,cy,x,y)]"""
    raw = bv41(blob)
    if raw[:4] != b"tpl\x00": return None
    p = 8 + raw[8:].index(b"\x00") + 1            # after schema string
    p += 2; width = struct.unpack_from("<f", raw, p)[0]; p += 4
    n = struct.unpack_from("<I", raw, p)[0]; p += 4; cmds = struct.unpack_from("<%dH" % n, raw, p); p += 2 * n
    nm = struct.unpack_from("<I", raw, p)[0]; p += 4; moves = [struct.unpack_from("<2f", raw, p + 8 * k) for k in range(nm)]; p += 8 * nm
    nq = struct.unpack_from("<I", raw, p)[0]; p += 4; quads = [struct.unpack_from("<4f", raw, p + 16 * k) for k in range(nq)]
    subs, mi, qi = [], 0, 0
    for c in cmds:
        if c == 0: subs.append([("M",) + moves[mi]]); mi += 1
        elif c == 1 and subs: subs[-1].append(("Q",) + quads[qi]); qi += 1
    return width, subs


# ---------- RTF (the subset the builder writes: colours, bold, size, bullets) ----------
def rtf_runs(rtf):
    """-> list of paragraphs: dict(bullet, runs=[(text, bold, size_pt, (r,g,b))])"""
    s = rtf if isinstance(rtf, str) else rtf.decode("latin-1")
    colors = [(0, 0, 0)]
    m = re.search(r"\{\\colortbl;(.*?)\}", s, re.S)
    if m: colors = [(0, 0, 0)] + [tuple(int(v) / 255 for v in re.findall(r"\\(?:red|green|blue)(\d+)", c)) for c in m.group(1).split(";") if c.strip()]
    for tag in (r"\{\\fonttbl.*?\}\n", r"\{\\colortbl.*?\}\n", r"\{\\\*\\expandedcolortbl.*?\}\n", r"\{\\\*\\listtable.*?\}\}\n", r"\{\\\*\\listoverridetable.*?\}\}\n", r"\{\\listtext.*?\}"):
        s = re.sub(tag, "", s, flags=re.S)
    paras, cur, bullet = [], [], False; bold, size, col = False, 18.0, (0, 0, 0)
    buf = ""
    def flush():
        nonlocal buf
        if buf: cur.append((buf, bold, size, col)); buf = ""
    for t in re.finditer(r"\\'([0-9a-f]{2})|\\u(-?\d+)\??|\\([a-z]+)(-?\d*) ?|\\([\\{}\n])|([^\\{}]+)|[{}]", s):
        hx, uni, word, num, esc, text = t.groups()
        if hx:
            ch = bytes([int(hx, 16)]).decode("cp1252", "replace")
            if not (ch == "•" and not buf and not cur): buf += ch   # the bullet glyph is drawn separately
        elif uni: buf += chr(int(uni) % 65536)
        elif esc == "\n": flush(); paras.append(dict(bullet=bullet, runs=cur[:])); cur.clear(); pass
        elif esc: buf += esc
        elif word:
            if word == "par": flush(); paras.append(dict(bullet=bullet, runs=cur[:])); cur.clear()
            elif word == "b": flush(); bold = num != "0"
            elif word == "fs": flush(); size = int(num) / 2
            elif word == "cf": flush(); col = colors[int(num)] if int(num) < len(colors) else (0, 0, 0)
            elif word == "ls": bullet = True
            elif word == "tab": buf += " "
            elif word == "pard": bullet = False
        elif text: buf += text.replace("\n", "").replace("\t", " ")
    flush()
    if cur: paras.append(dict(bullet=bullet, runs=cur))
    return [p for p in paras if p["runs"] or True]


# ---------- container ----------
def load(path):
    z = zipfile.ZipFile(path); names = set(z.namelist()); rd = lambda n: z.read(n) if n in names else b""
    notes = {}  # note uuid -> list of data records (dict type, bytes)
    order = [first(r, 1).decode() for r in stream_read(rd("index.notes.pb"))]
    for u in order:
        recs = stream_read(rd("notes/" + u)); items = []; hdr = b""
        for r in recs:
            f = parse(r)
            if any(x[0] == 16 for x in f): hdr = r; continue  # header record (format version)
            items.append((hdr, r))
        notes[u] = items
    papers, pages = {}, []  # paper uuid -> dict(att, w, h) ; pages: (sort key, note uuid, paper uuid)
    for r in stream_read(rd("index.events.pb")):
        f = parse(r)
        for x in f:
            if x[0] == 2 and x[1] == 2:
                b = x[2]; att, size, pu = first(b, 4), first(b, 8), first(b, 2)
                if att and size and pu:
                    w, h = (f32(first(size, 1)), f32(first(size, 2))); papers[pu.decode()] = dict(att=att.decode(), w=w / SCALE, h=h / SCALE)
            if x[0] == 54 and x[1] == 2:
                b = x[2]; page = first(b, 2).decode(); pap = first(first(b, 3), 1).decode(); key = first(first(b, 4), 1).decode()
                note = page[:-1] + "%X" % ((int(page[-1], 16) + 1) % 16) if len(page) else page
                pages.append((key, note, pap))
    pages.sort(key=lambda p: p[0])
    if not pages or any(p[1] not in notes for p in pages):  # unknown mapping: fall back to file order
        default = next(iter(papers), None); pages = [("%03d" % i, u, default) for i, u in enumerate(order)]
    return z, names, notes, papers, pages


# ---------- drawing ----------
def draw_page(c, W, H, items, z, names, warn):
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.lib.utils import ImageReader
    k = 1 / SCALE; Y = lambda y: H - y * k
    para_y = 58.667 * k + 10; paras = []
    def font(b): return "Helvetica-Bold" if b else "Helvetica"
    for hdr, rec in items:
        t = parse(rec)[0]; typ, b = t[0], t[2]
        if typ == 7:                                           # pen stroke / marker / shape
            if first(b, 14) == 1: continue                      # deleted
            col = rgba(first(b, 4, b"")); hl = first(b, 5) == 1; shape = first(b, 9, b"")
            dec = decode_stroke(first(b, 2, b"")); width = (dec[0] if dec else 2.0) * k
            c.saveState(); c.setStrokeColorRGB(*col[:3]); c.setStrokeAlpha(col[3]); c.setLineWidth(max(width, 0.3))
            c.setLineCap(0 if hl else 1); c.setLineJoin(1)
            geom = {x[0]: x[2] for x in parse(shape)} if shape else {}
            p = c.beginPath()
            if 1 in geom:
                pts = [point(x[2]) for x in parse(geom[1]) if x[0] == 1]
                if len(pts) == 2: p.moveTo(pts[0][0] * k, Y(pts[0][1])); p.lineTo(pts[1][0] * k, Y(pts[1][1]))
            elif 3 in geom:
                cx, cy = point(first(geom[3], 1)); w, h = point(first(geom[3], 2)); p.rect((cx - w / 2) * k, Y(cy + h / 2), w * k, h * k)
            elif 4 in geom:
                cx, cy = point(first(geom[4], 1)); rx, ry = point(first(geom[4], 2)); p.ellipse((cx - rx) * k, Y(cy + ry), 2 * rx * k, 2 * ry * k)
            elif dec:
                for sub in dec[1]:
                    px, py = sub[0][1], sub[0][2]; p.moveTo(px * k, Y(py))
                    for q in sub[1:]:  # quad -> cubic
                        _, cx, cy, x, y = q
                        p.curveTo((px + 2 / 3 * (cx - px)) * k, Y(py + 2 / 3 * (cy - py)), (x + 2 / 3 * (cx - x)) * k, Y(y + 2 / 3 * (cy - y)), x * k, Y(y)); px, py = x, y
            c.drawPath(p, stroke=1, fill=0); c.restoreState()
        elif typ == 22:                                        # arrow
            g = first(b, 21); st = first(b, 32, b"")
            if g:
                s = point(first(first(g, 1), 1)); e = point(first(first(g, 3), 1)); w = f32(first(st, 1, struct.pack("<f", 3.0)))
                cb = first(first(st, 3, b""), 1, b""); col = rgba(cb) if cb else (0.12, 0.1, 0.1, 1)
                c.saveState(); c.setStrokeColorRGB(*col[:3]); c.setLineWidth(max(w * k, 0.5)); c.setLineCap(1)
                x0, y0, x1, y1 = s[0] * k, Y(s[1]), e[0] * k, Y(e[1]); c.line(x0, y0, x1, y1)
                a = math.atan2(y1 - y0, x1 - x0); hd = max(w * k * 3, 8)
                for da in (0.5, -0.5): c.line(x1, y1, x1 - hd * math.cos(a + da), y1 - hd * math.sin(a + da))
                c.restoreState()
        elif typ == 21:                                        # free text box
            pos = point(first(first(b, 20), 1)); sz = first(b, 21); wh = first(sz, 2) if sz else None; box_w = f32(first(wh, 1)) if wh else 400
            blob = first(first(first(b, 32), 1), 2) if first(b, 32) else None
            if not blob: warn.add("Textfeld ohne Inhalt"); continue
            body = bv41(blob); x = pos[0] * k; y = pos[1]; lines = [[]]
            for run in fields(body, 1):
                txt = first(run[2], 1, b"").decode("utf-8", "replace"); st = first(run[2], 2, b"")
                sd = {q[0]: q[2] for q in parse(st)}; size_u = f32(sd[40]) if 40 in sd and isinstance(sd[40], bytes) else 21.0
                col = rgba(sd[3]) if 3 in sd else (0, 0, 0, 1); bold = sd.get(60) == 2 ** 64 - 30
                for n, part in enumerate(txt.split("\n")):
                    if n: lines.append([])
                    if part: lines[-1].append((part, bold, size_u * k, col[:3], sd.get(2) == 1, sd.get(1) == 1))
            for ln in lines:                                    # one text line, wrapped by words
                cx = x; sz = max([r[2] for r in ln] or [21 * k])
                yy = H - (y * k) - sz
                for part, bold, s_, col, ul, stk in ln:
                    for wd in re.findall(r"\s*\S+\s*|\s+", part):
                        w = stringWidth(wd, font(bold), s_)
                        if cx + w > x + box_w * k + 1 and cx > x: cx = x; yy -= s_ * 1.25; y += s_ * 1.25 / k
                        c.setFillColorRGB(*col); c.setFont(font(bold), s_); c.drawString(cx, yy, wd)
                        if ul: c.setStrokeColorRGB(*col); c.setLineWidth(0.6); c.line(cx, yy - 1.5, cx + w, yy - 1.5)
                        if stk: c.setStrokeColorRGB(*col); c.setLineWidth(0.6); c.line(cx, yy + s_ * 0.3, cx + w, yy + s_ * 0.3)
                        cx += w
                y += sz * 1.25 / k
        elif typ == 12:                                        # typed page text paragraph
            rtf = first(b, 3, b""); pos = first(first(b, 13, b""), 1, b"") if first(b, 13) else b""
            key = (first(pos, 1, 0) if pos and isinstance(first(pos, 1, 0), int) else 0, first(pos, 2, 0) if pos else 0)
            paras.append((key, rtf))
        elif typ == 1:                                         # image
            att = first(hdr, 4)
            if not att or "attachments/" + att.decode() not in names: continue
            r = first(b, 2) or first(b, 3)
            if not r: continue
            o = point(first(r, 1)); s = point(first(r, 2))
            try: c.drawImage(ImageReader(io.BytesIO(z.read("attachments/" + att.decode()))), o[0] * k, Y(o[1] + s[1]), s[0] * k, s[1] * k, mask="auto")
            except Exception as e: warn.add("Bild: %s" % e)
        else:
            warn.add("unbekannter Record-Typ %s (übersprungen)" % typ)
    paras.sort(key=lambda p: p[0]); y = H - 58.667 * k - 6
    for _, rtf in paras:                                        # estimated flow: 28.4 u line height, text starts at the writing-area top
        for pr in rtf_runs(rtf):
            x = 44 * k + (14 if pr["bullet"] else 0); sz = max([r[2] for r in pr["runs"]] or [18])
            lh = sz * 1.3
            cx = x
            if pr["bullet"]: c.setFillColorRGB(0, 0, 0); c.setFont("Helvetica", sz); c.drawString(44 * k, y - sz, "•")
            for text, bold, s_, col, in pr["runs"]:
                for wd in re.findall(r"\s*\S+\s*|\s+", text):
                    w = stringWidth(wd, font(bold), s_)
                    if cx + w > W - 44 * k and cx > x: cx = x; y -= lh
                    c.setFillColorRGB(*col); c.setFont(font(bold), s_); c.drawString(cx, y - s_, wd); cx += w
            y -= lh


def export(src, dst):
    from reportlab.pdfgen import canvas
    from pypdf import PdfReader, PdfWriter
    z, names, notes, papers, pages = load(src); out = PdfWriter(); warn = set()
    for key, note, pap in pages:
        info = papers.get(pap); W, H = (info["w"], info["h"]) if info else (595.28, 841.89)
        buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=(W, H)); draw_page(c, W, H, notes.get(note, []), z, names, warn); c.save()
        ov = PdfReader(io.BytesIO(buf.getvalue())).pages[0]
        if info and "attachments/" + info["att"] in names:
            bg = PdfReader(io.BytesIO(z.read("attachments/" + info["att"]))).pages[0]; bg.merge_page(ov); out.add_page(bg)
        else: out.add_page(ov)
    with open(dst, "wb") as f: out.write(f)
    for w in sorted(warn): print("WARNUNG:", w)
    print("geschrieben", dst, "(%d Seite%s)" % (len(pages), "n" if len(pages) != 1 else ""))


if __name__ == "__main__":
    if len(sys.argv) != 3: sys.exit(__doc__)
    export(sys.argv[1], sys.argv[2])
