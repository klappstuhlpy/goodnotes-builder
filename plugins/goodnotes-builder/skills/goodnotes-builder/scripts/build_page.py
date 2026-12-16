#!/usr/bin/env python3
"""High-level page builder: one JSON spec -> .goodnotes.   python3 build_page.py spec.json OUT.goodnotes
Spec:
{"title":"..","paper":{"pattern":"squares","theme":"default_white"} | {"pdf":"x.pdf"} | null,
 "elements":[
  {"type":"title","text":"..","color":"#1f4e8c","x":60,"y":60,"w":970,"size":46},
  {"type":"text","text":"..","x":..,"y":..,"w":..,"size":22,"color":".."},           # movable text box
  {"type":"card","title":"Kernaussage","color":"#2e7d32","x":60,"y":200,"w":470,"h":null,"text":"• a\\n• b","size":22},
  {"type":"table","header":[..],"rows":[[..]],"colors":["#..",..],"x":60,"y":900,"w":970},
  {"type":"image","path":"x.png","x":..,"y":..,"w":..}                                  # y/x optional -> auto stack
 ]}
Paper background colour is used behind card corners. All coordinates: page units (1091.3 x 1543.5)."""
import json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import assets


def est_height(text, w, size):
    lines = sum(max(1, -(-len(l) // max(5, int((w - 20) / (size * 0.52))))) for l in text.split("\n"))
    return lines * size * 1.25 + 8


def main():
    spec = json.load(open(sys.argv[1], encoding="utf-8")); out = sys.argv[2]
    tmp = tempfile.mkdtemp(); boxes, images, cmd_pdf = [], [], None
    paper = spec.get("paper")
    bg = "#ffffff"
    if paper:
        if "pdf" in paper: cmd_pdf = paper["pdf"]
        else:
            cmd_pdf = assets.paper_pdf(os.path.join(tmp, "paper.pdf"), paper.get("pattern", "squares"), paper.get("theme", "default_white"), paper.get("spacing_mm", 5.0))
            bg = assets.THEMES.get(paper.get("theme", "default_white"), assets.THEMES["default_white"])[0]
    for i, e in enumerate(spec["elements"]):
        t = e["type"]
        if t == "title":
            boxes.append({"text": e["text"], "x": e.get("x", 60), "y": e.get("y", 60), "w": e.get("w", 970), "size": e.get("size", 46), "color": e.get("color", "#1f4e8c")})
        elif t == "text":
            boxes.append({k: e[k] for k in ("text", "x", "y") if k in e} | {"w": e.get("w", 400), "size": e.get("size", 22), "color": e.get("color", "#222222")})
        elif t == "card":
            w = e.get("w", 470); size = e.get("size", 22); head = 64
            h = e.get("h") or head + 20 + est_height(e["text"], w - 40, size) + 20
            p = assets.card_png(os.path.join(tmp, f"card{i}.jpg"), w, h, e["title"], e["color"], bg=bg, fill=e.get("fill", "#ffffff" if bg == "#ffffff" else bg), head=head)
            images.append({"path": p, "x": e["x"], "y": e["y"], "w": w})
            boxes.append({"text": e["text"], "x": e["x"] + 20, "y": e["y"] + head + 14, "w": w - 40, "size": size, "color": e.get("text_color", "#222222")})
        elif t == "table":
            p = assets.table_png(os.path.join(tmp, f"table{i}.jpg"), e["header"], e["rows"], e["colors"], bg="#ffffff")
            images.append({"path": p, "x": e["x"], "y": e["y"], "w": e.get("w", 970)})
        elif t == "image":
            d = {"path": e["path"], "w": e.get("w", 600)}
            if "x" in e and "y" in e: d.update(x=e["x"], y=e["y"])
            images.append(d)
    cmd = [sys.executable, os.path.join(HERE, "build_goodnotes.py"), out, "--title", spec.get("title", "Notizen")]
    if cmd_pdf: cmd += ["--pdf", cmd_pdf]
    if boxes: bp = os.path.join(tmp, "boxes.json"); json.dump(boxes, open(bp, "w", encoding="utf-8")); cmd += ["--boxes", bp]
    if images: ip = os.path.join(tmp, "images.json"); json.dump(images, open(ip, "w", encoding="utf-8")); cmd += ["--images", ip]
    if spec.get("paragraphs"): pp = os.path.join(tmp, "paras.json"); json.dump(spec["paragraphs"], open(pp, "w", encoding="utf-8")); cmd += ["--text", pp]
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
