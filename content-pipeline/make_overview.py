#!/usr/bin/env python3
"""Make overview.jpg: all outputs for the products side by side."""
import os, subprocess
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")
CREAM=(251,248,243); INK=(44,33,26); BROWN=(122,78,50); MUTED=(109,93,78)
serif = lambda s: ImageFont.truetype(os.path.join(HERE,"fonts","Fraunces.ttf"), s)
sans = lambda s: ImageFont.truetype(os.path.join(HERE,"fonts","Karla.ttf"), s)
products = [("fruit-organiser", "2-Tier Round Steel Fruit Organiser (draft)")]
items = [("print-a5-preview.jpg", "Print A5 PDF"), ("pinterest-1000x1500.jpg", "Pinterest pin"),
         ("instagram-1080x1350.jpg", "Instagram post"), ("story-1080x1920.jpg", "Story"),
         ("video", "Video 10 s (frames)")]
TH = 520
GAP = 30
LABEL = 44
def vid_frames(pid):
    fs = []
    for t in (0.5, 5, 9.5):
        f = f"/tmp/ov-{pid}-{t}.jpg"
        subprocess.run(["ffmpeg","-v","error","-y","-ss",str(t),"-i",os.path.join(OUT,pid,"video-1080x1920.mp4"),"-frames:v","1",f],check=True)
        fs.append(Image.open(f).convert("RGB"))
    return fs
cols = []
for pid, title in products:
    row = []
    for fn, lab in items:
        ims = vid_frames(pid) if fn == "video" else [Image.open(os.path.join(OUT,pid,fn)).convert("RGB")]
        ims = [im.resize((int(im.width*TH/im.height), TH), Image.LANCZOS) for im in ims]
        row.append((lab, ims))
    cols.append((title, row))
colw = [sum(sum(im.width for im in ims) + 8*(len(ims)-1) for _, ims in row) + GAP*(len(row)-1) for _, row in cols]
W = 60 + sum(colw) + 80 + 60
H = 150 + LABEL + TH + 60
cv = Image.new("RGB", (W, H), CREAM); d = ImageDraw.Draw(cv)
d.text((60, 40), "Haiders hub content pipeline: all outputs", font=serif(54), fill=INK)
d.text((60, 108), "Draft files only. Nothing has been posted.", font=sans(28), fill=MUTED)
x = 60
for ci, (title, row) in enumerate(cols):
    d.text((x, 150), title, font=sans(32), fill=BROWN)
    xx = x
    for lab, ims in row:
        d.text((xx, 150 + 46), lab, font=sans(24), fill=MUTED)
        for im in ims:
            cv.paste(im, (xx, 150 + LABEL + 46)); d.rectangle((xx, 150+LABEL+46, xx+im.width-1, 150+LABEL+46+TH-1), outline=(222,207,186), width=2)
            xx += im.width + 8
        xx += GAP - 8
    x += colw[ci] + 80
cv.save(os.path.join(HERE, "overview.jpg"), quality=88)
print(cv.size)
