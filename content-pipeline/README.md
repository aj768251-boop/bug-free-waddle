# Haiders hub content pipeline

One product picture plus a few lines of text goes in. For each product the script makes:

| File | Size | Use |
|---|---|---|
| `print-a5.pdf` | A5 + 3 mm bleed, 300 dpi | Print flyer |
| `print-a5-preview.jpg` | same as the PDF | Quick look at the print file |
| `pinterest-1000x1500.jpg` | 1000 x 1500 | Pinterest pin |
| `instagram-1080x1350.jpg` | 1080 x 1350 | Instagram post |
| `story-1080x1920.jpg` | 1080 x 1920 | Instagram / WhatsApp story |
| `video-1080x1920.mp4` | 1080 x 1920, 10 s | Short video / reel |
| `post-text.txt` | text | Title, description and link |

Nothing here posts, uploads or schedules anything. Every file is a draft for Haider to check.

## Products in this folder

- `fruit-organiser`: 2-Tier Round Steel Fruit Organiser, Rs 3,199, store photo. Status **draft**.

A product can also use status **hold**: not on sale, so no price is shown. Hold pictures say "AI concept picture", and food pictures also say "Serving suggestion". The script stops with an error if a hold product has a price.

## Run it

You need Python 3 with Pillow, and ffmpeg.

```
pip install pillow
cd content-pipeline
python3 make_content.py            # all products
python3 make_content.py --only fruit-organiser
```

Results go to `output/<product>/`. `output/checks.txt` lists any text that went outside its safe area or overlapped. The script ends with an error if it finds one.

To add a product: put its picture in `images/` and copy one entry in `products.json`. Keep a product that is not on sale as `"status": "hold"`.

## Print file notes

- Page size is 154 x 216 mm: A5 (148 x 210 mm) plus 3 mm bleed on every side. Crop marks in the bleed show the trim line.
- The PDF is **RGB**, not CMYK. Home and online printers accept RGB. If a print shop asks for CMYK, ask them to convert it, and check the colours on a proof first.
- The source photo is under 1024 px wide, so on A5 the photo is below 300 dpi (about 150 to 220 dpi). It looks fine for flyers, but it is not true 300 dpi photo detail. Use bigger photos if you need sharper print.

## Story safe areas

On stories, text stays below the top 250 px and above the bottom 340 px, and at least 70 px from the sides, so the app's buttons do not cover it.

## Video

The video is the story design with a slow zoom in, 10 seconds, 30 fps, H.264. It has a silent audio track so apps accept it. Add music in CapCut if you want sound.

## GitHub Actions

`.github/workflows/content-pipeline.yml` runs the script:

- when someone starts it by hand (Actions tab, "Content pipeline", "Run workflow"), or
- when `products.json`, the pictures, the script or the fonts change.

It saves the results as a downloadable artifact named `haiders-hub-content`, kept for 3 days. It uses the standard free runner, can only read the repo, and never posts anywhere.

## Canva

`canva/make_canva_layers.py` makes a copy of each design with the photo but no text, plus the text positions (`canva/layers.json`). That is how the text can be added in Canva as separate text boxes.

```
python3 canva/make_canva_layers.py
```

To bring a file into Canva Free by hand:
1. Open Canva and click **Upload**, then choose the JPG (for example `instagram-1080x1350.jpg`).
2. Create a design of the same size (Instagram post 1080 x 1350, story 1080 x 1920) and drag the upload onto it.
3. The uploaded picture is flat, so its text is part of the image. To change words, cover them with a shape and add a new text box.

The print design in Canva has no crop marks; use the pipeline PDF for printing.

## CapCut (free)

1. Start a new project and import `video-1080x1920.mp4`, or the story JPG for a slideshow.
2. Set the ratio to 9:16.
3. Add free music or text if you want, then export. Check that any music or effect you pick is marked free.

## Pinterest

1. Click **Create**, then **Pin**.
2. Upload `pinterest-1000x1500.jpg`.
3. Copy the title, description and link from `post-text.txt`.
4. Publish only after Haider approves. Do not pin hold products.

## Which steps are manual

- Checking and approving every draft: Haider.
- Uploading to Canva, CapCut and Pinterest, and posting anywhere: by hand, after approval.
- Adding music to videos.
- Print shop colour conversion, if they need CMYK.

## Fonts

Fraunces and Karla, both under the SIL Open Font License 1.1 (see `fonts/`).
