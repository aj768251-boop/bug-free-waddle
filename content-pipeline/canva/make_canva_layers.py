#!/usr/bin/env python3
"""Make Canva-ready layers: the design background with the photo but no text,
plus the text positions, so the text can be added in Canva as editable text.
Uses the same layout code as make_content.py."""
import json, os, sys
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import make_content as mc

SIZES = {"instagram": (1080, 1350, "post"), "pinterest": (1000, 1500, "pin"), "story": (1080, 1920, "story")}

def layers(pid):
    data = json.load(open(os.path.join(HERE, "products.json")))
    brand = data["brand"]
    p = [x for x in data["products"] if x["id"] == pid][0]
    src = Image.open(os.path.join(HERE, p["image"]))
    out = {}
    for key, (W, H, kind) in SIZES.items():
        texts = []
        orig_center, orig_spaced = mc.Canvas.center, mc.Canvas.spaced
        def center(self, cx, y, text, font, fill, _o=orig_center):
            b = self.d.textbbox((0, 0), text, font=font)
            texts.append({"text": text, "top": y, "size": font.size, "fill": fill, "font": "serif" if font.path == mc.SERIF else "sans"})
            # advance layout exactly as usual, but draw nothing
            box_bottom = self.d.textbbox((cx - (b[2]-b[0])/2 - b[0], y - b[1]), text, font=font)[3]
            return box_bottom
        def spaced(self, cx, y, text, font, fill, sp, _o=orig_spaced):
            texts.append({"text": text, "top": y, "size": font.size, "fill": fill, "font": "sans", "spaced": True})
            return y + font.size
        mc.Canvas.center, mc.Canvas.spaced = center, spaced
        # rounded pill is drawn directly; record it
        pills = []
        orig_rr = ImageDraw.ImageDraw.rounded_rectangle
        def rr(self, xy, r, *a, **k):
            pills.append([round(v) for v in xy] + [round(r)])
            return orig_rr(self, xy, r, *a, **k)
        ImageDraw.ImageDraw.rounded_rectangle = rr
        try:
            img = mc.draw_layout(p, brand, src, W, H, kind, f"{pid}/{key}-bg")
        finally:
            mc.Canvas.center, mc.Canvas.spaced = orig_center, orig_spaced
            ImageDraw.ImageDraw.rounded_rectangle = orig_rr
        path = os.path.join(HERE, "canva", f"{pid}-{key}-background.jpg")
        img.save(path, quality=92)
        rel = os.path.relpath(path, HERE)
        out[key] = {"background": rel, "size": [W, H], "texts": texts, "pills": pills}
    return out

if __name__ == "__main__":
    ids = sys.argv[1:]
    if not ids:
        ids = [p["id"] for p in json.load(open(os.path.join(HERE, "products.json")))["products"]]
    res = {pid: layers(pid) for pid in ids}
    json.dump(res, open(os.path.join(HERE, "canva", "layers.json"), "w"), indent=1, default=str)
    for pid, v in res.items():
        for k, d in v.items():
            print(pid, k, d["size"], "pills", d["pills"])
            for t in d["texts"]:
                print("   ", round(t["top"]), t["size"], t["font"], t["fill"], repr(t["text"]))
