"""Asset generators for goodnotes-builder: paper PDFs, card images, table images.
Own implementation (paper idea/themes inspired by MIT repo rekkep/goodnotes_template_generator; no code copied)."""
import os
from PIL import Image, ImageDraw, ImageFont

PAGE_W, PAGE_H = 1091.3, 1543.5           # A4 in GoodNotes page units
THEMES = {  # background, line colour (values from the template generator's themes.json)
    "default_white": ("#ffffff", "#d1d3d4"), "default_yellow": ("#f8f7ea", "#d1d3d4"),
    "default_dark": ("#2f2f2f", "#57585b"), "midnight": ("#041521", "#222a35"),
    "onenote": ("#ffffff", "#caebfd"), "notability": ("#ffffff", "#a3b7d3"),
}
FONTS = {"b": ["/usr/share/fonts/opentype/inter/Inter-Bold.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
         "r": ["/usr/share/fonts/opentype/inter/Inter-Regular.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]}


def font(kind, size):
    for p in FONTS[kind]:
        if os.path.exists(p): return ImageFont.truetype(p, int(size))
    return ImageFont.load_default()


def rgb(h):
    h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def paper_pdf(out, pattern="squares", theme="default_white", spacing_mm=5.0, size=(595.28, 841.89)):
    """A4 paper PDF. pattern: squares | lines | dots | blank."""
    from reportlab.pdfgen import canvas
    from reportlab.lib.colors import HexColor
    bg, line = THEMES.get(theme, THEMES["default_white"]); W, H = size; s = spacing_mm * 72 / 25.4
    c = canvas.Canvas(out, pagesize=size); c.setFillColor(HexColor(bg)); c.rect(0, 0, W, H, stroke=0, fill=1)
    c.setStrokeColor(HexColor(line)); c.setFillColor(HexColor(line)); c.setLineWidth(0.5)
    if pattern == "squares":
        x = s
        while x < W: c.line(x, 0, x, H); x += s
        y = s
        while y < H: c.line(0, y, W, y); y += s
    elif pattern == "lines":
        y = 2 * s
        while y < H: c.line(0, y, W, y); y += s * 1.4
    elif pattern == "dots":
        x = s
        while x < W:
            y = s
            while y < H: c.circle(x, y, 0.7, stroke=0, fill=1); y += s
            x += s
    c.showPage(); c.save(); return out


def wrap(draw, text, fnt, max_w):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split(" "):
            t = (cur + " " + word).strip()
            if draw.textlength(t, font=fnt) <= max_w or not cur: cur = t
            else: lines.append(cur); cur = word
        lines.append(cur)
    return lines


def card_png(out, w, h, title, color, bg="#ffffff", fill="#ffffff", head=64, scale=2):
    """rounded card with coloured header band + bold title; body stays empty for a text box on top."""
    W, H = int(w * scale), int(h * scale); im = Image.new("RGB", (W, H), rgb(bg)); d = ImageDraw.Draw(im)
    r = 22 * scale; hb = head * scale
    d.rounded_rectangle([0, 0, W - 1, H - 1], r, fill=rgb(fill), outline=rgb(color), width=3 * scale)
    mask = Image.new("L", (W, H), 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, H - 1], r, fill=255)
    band = Image.new("RGB", (W, hb), rgb(color)); im.paste(band, (0, 0), mask.crop((0, 0, W, hb)))
    f = font("b", 30 * scale); d.text((22 * scale, hb / 2), title, font=f, fill=(255, 255, 255), anchor="lm")
    im.save(out, "JPEG", quality=93); return out


def table_png(out, header, rows, colors, width=1900, bg="#ffffff"):
    """table as image (GoodNotes has no tables). colors: one hex per column (header fill / tinted body)."""
    n = len(header); pad = 22; fs = 34; fh, fb = font("b", fs), font("r", fs - 4)
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    first = int(width * 0.16); cw = [first] + [(width - first) // (n - 1)] * (n - 1)
    cells = [[wrap(tmp, str(c), fh if ri < 0 else fb, cw[i] - 2 * pad) for i, c in enumerate(row)] for ri, row in enumerate(rows)]
    hl = [wrap(tmp, h, fh, cw[i] - 2 * pad) for i, h in enumerate(header)]
    lh = fs + 10; hh = max(len(x) for x in hl) * lh + 2 * pad
    rh = [max(len(c) for c in r) * lh + 2 * pad for r in cells]; H = hh + sum(rh)
    im = Image.new("RGB", (width, H), rgb(bg)); d = ImageDraw.Draw(im); x = 0
    for i in range(n):
        d.rectangle([x, 0, x + cw[i], hh], fill=rgb(colors[i]))
        for k, l in enumerate(hl[i]): d.text((x + pad, pad + k * lh), l, font=fh, fill=(255, 255, 255))
        x += cw[i]
    y = hh
    for ri, r in enumerate(cells):
        x = 0
        for i in range(n):
            tint = tuple(int(255 - (255 - c) * 0.12) for c in rgb(colors[i]))
            d.rectangle([x, y, x + cw[i], y + rh[ri]], fill=tint, outline=(200, 200, 200))
            for k, l in enumerate(r[i]): d.text((x + pad, y + pad + k * lh), l, font=fh if i == 0 else fb, fill=(30, 30, 30))
            x += cw[i]
        y += rh[ri]
    im.save(out, "JPEG", quality=93); return out
