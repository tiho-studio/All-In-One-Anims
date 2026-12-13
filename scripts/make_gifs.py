# SPDX-License-Identifier: GPL-3.0-or-later
r"""Assemble the animated pictures of the documentation from rendered frames.

Needs Pillow (pip install pillow). Inputs come from three other scripts:

* scripts/render_takes.py      every take of a merged FBX, rendered in Blender
* scripts/capture_screenshots.py (phase tutorial)   <output>\workflow\*.png
* scripts/max_list_takes.ps1 -Take ... -SequenceEnd ...   max_seq_<take>_*.png

    python scripts/make_gifs.py --renders Q:\renders --workflow Q:\shots\workflow
                                --max Q:\Mixamo\shots_max --max-take "Mma Kick" --out docs\media

Writes all_takes.gif, workflow.gif and 3ds_max_take.gif. Every frame is a real
render or screenshot; this script only scales, arranges and labels them.
"""
import argparse, glob, os
from PIL import Image, ImageDraw, ImageFont

COLORS = 160
FRAME_MS = 66            # every second frame of a 30 FPS take
BACKDROP = (226, 229, 234)
LABEL = (52, 58, 68)
CAPTION_BG = (32, 36, 44)
CAPTION_FG = (240, 242, 245)


def font(size, bold=False):
    names = ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf")
    for name in names:
        for folder in ("C:/Windows/Fonts", "/usr/share/fonts/truetype/dejavu", ""):
            try:
                return ImageFont.truetype(os.path.join(folder, name), size)
            except OSError:
                continue
    return ImageFont.load_default(size)


def save_gif(frames, durations, path, palette_from=None):
    """One palette for every frame, so unchanged pixels stay unchanged and the file stays small."""
    sample = palette_from or frames[:: max(1, len(frames) // 8)]
    width = max(f.width for f in sample)
    mosaic = Image.new("RGB", (width, sum(f.height for f in sample)))
    y = 0
    for f in sample:
        mosaic.paste(f, (0, y))
        y += f.height
    palette = mosaic.quantize(colors=COLORS, method=Image.Quantize.MEDIANCUT)
    images = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    images[0].save(path, save_all=True, append_images=images[1:], duration=durations,
                   loop=0, optimize=True, disposal=1)
    print("GIF", os.path.basename(path), images[0].size, len(images), "frames",
          round(os.path.getsize(path) / 1e6, 2), "MB")


def all_takes(renders, out, columns=5, tile=(200, 266), count=60):
    takes = sorted(d for d in os.listdir(renders) if os.path.isdir(os.path.join(renders, d)))
    sequences = {t: sorted(glob.glob(os.path.join(renders, t, "*.png"))) for t in takes}
    label_h = 30
    rows = (len(takes) + columns - 1) // columns
    size = (columns * tile[0], rows * (tile[1] + label_h))
    title_font = font(15, bold=True)
    cache = {}

    def tile_image(path):
        if path not in cache:
            im = Image.open(path).convert("RGBA").resize(tile, Image.Resampling.LANCZOS)
            base = Image.new("RGBA", tile, BACKDROP + (255,))
            base.alpha_composite(im)
            cache[path] = base.convert("RGB")
        return cache[path]

    frames = []
    for i in range(count):
        canvas = Image.new("RGB", size, BACKDROP)
        draw = ImageDraw.Draw(canvas)
        for n, take in enumerate(takes):
            x = (n % columns) * tile[0]
            y = (n // columns) * (tile[1] + label_h)
            seq = sequences[take]
            canvas.paste(tile_image(seq[i % len(seq)]), (x, y))
            w = draw.textlength(take, font=title_font)
            draw.text((x + (tile[0] - w) / 2, y + tile[1] + 4), take, fill=LABEL, font=title_font)
        frames.append(canvas)
    save_gif(frames, FRAME_MS, os.path.join(out, "all_takes.gif"))


def captioned(image, caption, size, caption_h=46):
    """Scale a screenshot into a fixed canvas and add a caption bar under it."""
    canvas = Image.new("RGB", (size[0], size[1] + caption_h), CAPTION_BG)
    im = image.convert("RGB")
    scale = min(size[0] / im.width, size[1] / im.height)
    im = im.resize((round(im.width * scale), round(im.height * scale)), Image.Resampling.LANCZOS)
    canvas.paste(im, ((size[0] - im.width) // 2, (size[1] - im.height) // 2))
    draw = ImageDraw.Draw(canvas)
    draw.text((18, size[1] + 11), caption, fill=CAPTION_FG, font=font(19, bold=True))
    return canvas


STEPS = (
    ("01_empty.png", "1  Open the All in One FBX Character tab", 1700),
    ("02_browser.png", "2  Click +, select the animation files, Add Animation Files", 2000),
    ("03_ready.png", "3  Choose the T-pose character and the output file", 1800),
    ("04_checked.png", "4  Check Files: ten files ready", 1800),
    ("05_result.png", "5  Merge and Export FBX: ten takes in one file", 1600),
)


def workflow(folder, out, size=(960, 700)):
    frames, durations = [], []
    for name, caption, ms in STEPS:
        frames.append(captioned(Image.open(os.path.join(folder, name)), caption, size))
        durations.append(ms)
    for path in sorted(glob.glob(os.path.join(folder, "play_*.png"))):
        frames.append(captioned(Image.open(path), "6  Play the takes in Blender", size))
        durations.append(FRAME_MS)
    durations[-1] = 1200
    save_gif(frames, durations, os.path.join(out, "workflow.gif"))


def max_take(folder, take, out, width=420, margin=40):
    safe = "".join(c if c.isalnum() or c in "_-" else "_" for c in take)
    paths = sorted(glob.glob(os.path.join(folder, "max_seq_%s_*.png" % safe)))
    images = [Image.open(p).convert("RGB") for p in paths]
    # Crop to the character in every frame: the pixels that differ from the
    # viewport background, leaving out the viewport's labels and gizmos.
    from PIL import ImageChops
    w, h = images[0].size
    background = images[0].getpixel((w // 2, 60))
    box = None
    for im in images:
        diff = ImageChops.difference(im, Image.new("RGB", im.size, background)).convert("L")
        diff = diff.point(lambda v: 255 if v > 24 else 0)
        diff.paste(0, (0, 0, w, 40)); diff.paste(0, (w - 140, 0, w, 140)); diff.paste(0, (0, h - 80, 90, h))
        b = diff.getbbox()
        if b:
            box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    box = (max(0, box[0] - margin), max(0, box[1] - margin), min(w, box[2] + margin), min(h, box[3] + margin))
    frames = []
    for im in images:
        part = im.crop(box)
        frames.append(part.resize((width, round(part.height * width / part.width)), Image.Resampling.LANCZOS))
    save_gif(frames, FRAME_MS, os.path.join(out, "3ds_max_take.gif"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=(__doc__ or '').splitlines()[0])
    parser.add_argument("--renders")
    parser.add_argument("--workflow")
    parser.add_argument("--max")
    parser.add_argument("--max-take", default="Mma Kick")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    if args.renders:
        all_takes(args.renders, args.out)
    if args.workflow:
        workflow(args.workflow, args.out)
    if args.max:
        max_take(args.max, args.max_take, args.out)
