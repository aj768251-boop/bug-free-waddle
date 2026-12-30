#!/usr/bin/env python3
"""Haiders hub content pipeline.

Reads products.json and makes, for every product:
  print-a5.pdf          A5 + 3 mm bleed, 300 dpi, RGB
  pinterest-1000x1500.jpg
  instagram-1080x1350.jpg
  story-1080x1920.jpg   (text kept inside story safe areas)
  video-1080x1920.mp4   10 s, silent audio track
  post-text.txt         title, description, link
It never posts or uploads anything anywhere.

Usage: python3 make_content.py [--only ID] [--out DIR] [--no-video]
"""
import argparse, json, os, shutil, subprocess, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
SERIF = os.path.join(HERE, "fonts", "Fraunces.ttf")
SANS = os.path.join(HERE, "fonts", "Karla.ttf")

CREAM = (251, 248, 243); CREAM2 = (241, 230, 210); INK = (44, 33, 26)
BROWN = (122, 78, 50); MUTED = (109, 93, 78); LINE = (222, 207, 186); WHITE = (255, 255, 255)

WARNINGS = []


def serif(size, w=600):
    f = ImageFont.truetype(SERIF, int(size))
    try:
        f.set_variation_by_axes([0, 0, min(144, max(9, size)), w])
    except Exception:
        pass
    return f


def sans(size, w=500):
    f = ImageFont.truetype(SANS, int(size))
    try:
        f.set_variation_by_axes([w])
    except Exception:
        pass
    return f


class Canvas:
    """Draws and records every text box so overflow can be checked."""

    def __init__(self, w, h, safe, name):
        self.img = Image.new("RGB", (w, h), CREAM)
        self.d = ImageDraw.Draw(self.img)
        self.w, self.h = w, h
        self.safe = safe  # (left, top, right, bottom) allowed area for text
        self.name = name
        self.boxes = []

    def _record(self, box, text):
        self.boxes.append((box, text))
        l, t, r, b = self.safe
        if box[0] < l - 1 or box[1] < t - 1 or box[2] > r + 1 or box[3] > b + 1:
            WARNINGS.append(f"{self.name}: text outside safe area: {text!r} {tuple(round(v) for v in box)}")

    def width(self, text, font):
        b = self.d.textbbox((0, 0), text, font=font)
        return b[2] - b[0]

    def center(self, cx, y, text, font, fill):
        """Draw text centred at cx, top of glyphs at y. Returns bottom."""
        b = self.d.textbbox((0, 0), text, font=font)
        x = cx - (b[2] - b[0]) / 2 - b[0]
        self.d.text((x, y - b[1]), text, font=font, fill=fill)
        box = self.d.textbbox((x, y - b[1]), text, font=font)
        self._record(box, text)
        return box[3]

    def spaced(self, cx, y, text, font, fill, sp):
        widths = [self.width(c, font) for c in text]
        total = sum(widths) + sp * (len(text) - 1)
        x = cx - total / 2
        top = self.d.textbbox((0, 0), text, font=font)[1]
        for c, w in zip(text, widths):
            self.d.text((x, y - top), c, font=font, fill=fill)
            x += w + sp
        box = (cx - total / 2, y, cx + total / 2, y + font.size)
        self._record(box, text)
        return box[3]

    def check_overlaps(self):
        bs = self.boxes
        for i in range(len(bs)):
            for j in range(i + 1, len(bs)):
                a, b = bs[i][0], bs[j][0]
                if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                    WARNINGS.append(f"{self.name}: texts overlap: {bs[i][1]!r} / {bs[j][1]!r}")


def fit_font(c, text, maker, size, max_w, min_size):
    while size > min_size and c.width(text, maker(size)) > max_w:
        size -= 1
    if c.width(text, maker(size)) > max_w:
        WARNINGS.append(f"{c.name}: text too wide even at smallest size: {text!r}")
    return maker(size)


def wrap(c, text, font, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if c.width(t, font) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def rounded_mask(w, h, r):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), r, fill=255)
    return m


def photo_card(src, bw, bh, radius, fit, focus=(0.5, 0.5), pad=0):
    im = src.convert("RGB")
    iw, ih = im.size
    if fit == "cover":
        s = max(bw / iw, bh / ih)
        im = im.resize((int(iw * s) + 1, int(ih * s) + 1), Image.LANCZOS)
        nw, nh = im.size
        l = int((nw - bw) * focus[0]); t = int((nh - bh) * focus[1])
        card = im.crop((l, t, l + bw, t + bh))
    else:
        # pad with the photo's own corner colour so there is no white frame
        corners = [im.getpixel(q) for q in ((2, 2), (iw - 3, 2), (2, ih - 3), (iw - 3, ih - 3))]
        bg = tuple(sorted(c[k] for c in corners)[1] for k in range(3))
        card = Image.new("RGB", (bw, bh), bg)
        s = min((bw - 2 * pad) / iw, (bh - 2 * pad) / ih)
        im = im.resize((max(1, int(iw * s)), max(1, int(ih * s))), Image.LANCZOS)
        card.paste(im, ((bw - im.size[0]) // 2, (bh - im.size[1]) // 2))
    return card, rounded_mask(bw, bh, radius)


def paste_card(c, card, mask, bx, by, radius, shadow=True):
    bw, bh = card.size
    if shadow:
        sh = Image.new("RGBA", (c.w, c.h), (0, 0, 0, 0))
        off = max(4, int(c.w * 0.009))
        ImageDraw.Draw(sh).rounded_rectangle((bx, by + off, bx + bw, by + bh + off), radius, fill=(90, 60, 30, 40))
        sh = sh.filter(ImageFilter.GaussianBlur(max(6, c.w * 0.013)))
        c.img.paste(sh, (0, 0), sh)
    c.img.paste(card, (int(bx), int(by)), mask)
    c.d.rounded_rectangle((bx, by, bx + bw - 1, by + bh - 1), radius, outline=LINE, width=max(2, int(c.w * 0.0028)))


def labels_for(p):
    out = []
    if p["status"] == "hold":
        out.append("AI concept picture")
        if p["category"] == "food":
            out.append("Serving suggestion")
    return out


def display_name(p):
    return p.get("display_name") or p["name"]


def category_line(p, brand):
    if p["category"] == "home":
        return brand["tagline"]
    if p["category"] == "food":
        return "Food ideas"
    return "Perfume idea"


def draw_layout(p, brand, src, W, H, kind, name):
    """kind: print | pin | post | story. Sizes scale from a 1080-wide design."""
    s = W / 1080.0
    if kind == "story":
        safe = (70 * s, 250 * s, W - 70 * s, H - 340 * s)   # story UI: top 250, bottom 340
        top_start = 270 * s
    elif kind == "print":
        bleed = 3 / 25.4 * 300  # px
        m = bleed + 6 / 25.4 * 300  # keep text 6 mm inside the trim line
        safe = (m, m, W - m, H - m)
        top_start = m + 10 * s
    else:
        safe = (40 * s, 30 * s, W - 40 * s, H - 30 * s)
        top_start = 56 * s
    c = Canvas(W, H, safe, name)
    cx = W / 2
    maxw = safe[2] - safe[0]

    y = top_start
    y = c.spaced(cx, y, "HAIDERS HUB", sans(34 * s, 700), BROWN, 8 * s) + 16 * s
    if kind == "story" and p.get("headline") and p["status"] != "hold":
        f = fit_font(c, p["headline"], serif, 64 * s, maxw, 36 * s)
        y = c.center(cx, y, p["headline"], f, INK) + 30 * s
    elif kind == "story":
        y += 20 * s
    else:
        y = c.center(cx, y, category_line(p, brand), sans(30 * s, 500), MUTED) + 30 * s

    # bottom block heights (reserved)
    labels = labels_for(p)
    name_lines_est = 2
    bottom_h = (name_lines_est * 82 + 40) * s
    if p["status"] != "hold":
        bottom_h += 150 * s
    if labels:
        bottom_h += 44 * s * len(labels)
    bottom_h += 60 * s  # footer
    photo_top = y
    photo_bottom = safe[3] - bottom_h
    bh = int(photo_bottom - photo_top)
    fit = p.get("photo_fit", "contain")
    if fit == "contain":
        iw, ih = src.size
        bw = int(bh * iw / ih) + int(60 * s)
        bw = max(bw, int(560 * s)); bw = min(bw, int(maxw))
        pad = int(30 * s)
    else:
        bw = int(min(maxw, 960 * s)); pad = 0
    radius = int(40 * s)
    card, mask = photo_card(src, bw, bh, radius, fit, tuple(p.get("focus", (0.5, 0.5))), pad)
    paste_card(c, card, mask, (W - bw) / 2, photo_top, radius)

    y = photo_top + bh + 26 * s
    nf = serif(66 * s, 600)
    lines = wrap(c, display_name(p), nf, maxw)
    if len(lines) > 2:
        nf = serif(54 * s, 600)
        lines = wrap(c, display_name(p), nf, maxw)
    for ln in lines:
        f = fit_font(c, ln, lambda z: serif(z, 600), nf.size, maxw, 30 * s)
        y = c.center(cx, y, ln, f, INK) + 18 * s
    y += 14 * s

    if p["status"] != "hold" and p.get("price"):
        pf = sans(72 * s, 700)
        pw = c.width(p["price"], pf)
        pill_w, pill_h = pw + 110 * s, 112 * s
        c.d.rounded_rectangle((cx - pill_w / 2, y, cx + pill_w / 2, y + pill_h), pill_h / 2, fill=BROWN)
        b = c.d.textbbox((0, 0), p["price"], font=pf)
        c.center(cx, y + (pill_h - (b[3] - b[1])) / 2, p["price"], pf, WHITE)
        y += pill_h + 26 * s

    for lb in labels:
        y = c.center(cx, y, lb, sans(26 * s, 500), MUTED) + 10 * s
    if labels:
        y += 8 * s

    if p["status"] == "hold":
        footer = "Haiders hub   |   haidershub.myshopify.com"
    else:
        footer = f"{brand['delivery']}   |   Order on WhatsApp"
    ff = fit_font(c, footer, lambda z: sans(z, 500), 32 * s, maxw, 20 * s)
    # pin footer to the bottom of the safe area for a steady look
    fy = y + 10 * s
    c.center(cx, fy, footer, ff, MUTED)

    if kind == "print":
        draw_crop_marks(c, s)
    c.check_overlaps()
    return c.img


def draw_crop_marks(c, s):
    """Crop marks in the bleed area, showing the A5 trim line (3 mm in from each edge)."""
    b = 3 / 25.4 * 300
    L, T, R, B = b, b, c.w - b, c.h - b
    col = (120, 110, 100)
    w = 2
    gap = 6
    for x in (L, R):
        c.d.line((x, 0, x, b - gap), fill=col, width=w)
        c.d.line((x, c.h - b + gap, x, c.h), fill=col, width=w)
    for yy in (T, B):
        c.d.line((0, yy, b - gap, yy), fill=col, width=w)
        c.d.line((c.w - b + gap, yy, c.w, yy), fill=col, width=w)


def make_video(story_img, photo_box_frames_src, out, seconds=10, fps=30):
    """Slow zoom on the story design, text stays readable. Silent AAC track."""
    W, H = 1080, 1920
    n = seconds * fps
    # upscale once for smooth zoom
    big = story_img.resize((W * 2, H * 2), Image.LANCZOS)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-framerate", str(fps), "-i", "-",
           "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "96k", "-shortest", "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n):
        t = i / (n - 1)
        z = 1.0 + 0.05 * t
        cw, ch = int(W * 2 / z), int(H * 2 / z)
        l = (W * 2 - cw) // 2; tp = (H * 2 - ch) // 2
        fr = big.crop((l, tp, l + cw, tp + ch)).resize((W, H), Image.LANCZOS)
        proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed for " + out)


def text_file(p, brand):
    name = display_name(p)
    lines = []
    if p["status"] == "hold":
        lines.append("STATUS: HOLD. Not on sale. Do not post or print for customers until Haider approves.")
    else:
        lines.append("STATUS: DRAFT. Needs Haider's approval before posting.")
    lines.append("")
    lines.append("TITLE")
    if p["status"] == "hold":
        lines.append(f"{name} | Haiders hub (concept)")
    else:
        lines.append(f"{name} | {p['price']} | Haiders hub")
    lines.append("")
    lines.append("DESCRIPTION")
    if p["status"] == "hold":
        lines.append(f"{name}. " + " ".join(p.get("lines", [])))
        lines.append("AI concept picture." + (" Serving suggestion." if p["category"] == "food" else ""))
    else:
        lines.append(" ".join(p.get("lines", [])))
        lines.append(f"Price: {p['price']}")
        lines.append(brand["delivery"])
        lines.append(f"Order karne ke liye WhatsApp karein: {brand['whatsapp']}")
    lines.append("")
    lines.append(" ".join(p.get("hashtags", [])))
    lines.append("")
    lines.append("LINK")
    lines.append(p["link"])
    if p["status"] != "hold":
        lines.append(f"WhatsApp: https://{brand['whatsapp']}")
    return "\n".join(lines) + "\n"


def validate(p):
    errs = []
    if p["status"] not in ("hold", "draft", "approved"):
        errs.append(f"{p['id']}: unknown status {p['status']}")
    if p["status"] == "hold" and p.get("price"):
        errs.append(f"{p['id']}: hold products must not have a price")
    if not os.path.exists(os.path.join(HERE, p["image"])):
        errs.append(f"{p['id']}: image not found: {p['image']}")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--products", default=os.path.join(HERE, "products.json"))
    ap.add_argument("--out", default=os.path.join(HERE, "output"))
    ap.add_argument("--only")
    ap.add_argument("--no-video", action="store_true")
    a = ap.parse_args()
    data = json.load(open(a.products, encoding="utf-8"))
    brand = data["brand"]
    errs = [e for p in data["products"] for e in validate(p)]
    if errs:
        print("\n".join(errs)); sys.exit(1)
    os.makedirs(a.out, exist_ok=True)
    made = []
    for p in data["products"]:
        if a.only and p["id"] != a.only:
            continue
        src = Image.open(os.path.join(HERE, p["image"]))
        d = os.path.join(a.out, p["id"])
        os.makedirs(d, exist_ok=True)
        # A5 = 148 x 210 mm, plus 3 mm bleed each side = 154 x 216 mm, at 300 dpi
        PW, PH = round(154 / 25.4 * 300), round(216 / 25.4 * 300)
        pr = draw_layout(p, brand, src, PW, PH, "print", f"{p['id']}/print")
        pr.save(os.path.join(d, "print-a5.pdf"), "PDF", resolution=300.0, title=f"{display_name(p)} - A5 print (RGB)")
        pr.save(os.path.join(d, "print-a5-preview.jpg"), quality=85)
        draw_layout(p, brand, src, 1000, 1500, "pin", f"{p['id']}/pin").save(os.path.join(d, "pinterest-1000x1500.jpg"), quality=92)
        draw_layout(p, brand, src, 1080, 1350, "post", f"{p['id']}/instagram").save(os.path.join(d, "instagram-1080x1350.jpg"), quality=92)
        story = draw_layout(p, brand, src, 1080, 1920, "story", f"{p['id']}/story")
        story.save(os.path.join(d, "story-1080x1920.jpg"), quality=92)
        if not a.no_video:
            make_video(story, src, os.path.join(d, "video-1080x1920.mp4"))
        open(os.path.join(d, "post-text.txt"), "w", encoding="utf-8").write(text_file(p, brand))
        made.append(p["id"])
        print("made", p["id"])
    with open(os.path.join(a.out, "checks.txt"), "w") as f:
        f.write("Layout warnings (text overflow / overlap):\n" + ("\n".join(WARNINGS) if WARNINGS else "none") + "\n")
    print("products:", ", ".join(made))
    if WARNINGS:
        print("WARNINGS:\n" + "\n".join(WARNINGS))
        sys.exit(2)
    print("layout checks: no overflow")


if __name__ == "__main__":
    main()
