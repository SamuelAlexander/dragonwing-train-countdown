"""The filmed pages as README pictures, with the corner mark: film_gif.py DIR OUT.gif FPS HEIGHT [WIDTH]   (frames cropped to HEIGHT from the top)"""
import os, subprocess, sys, tempfile
sys.path.insert(0, os.path.expanduser("~/Projects/studio/brand"))
from pathlib import Path
from PIL import Image
import tokens as T
src, out, fps, h = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]); w = int(sys.argv[5]) if len(sys.argv) > 5 else 800
with tempfile.TemporaryDirectory() as d:
    for f in sorted(Path(src).glob("*.png")):
        im = Image.open(f).convert("RGB"); im = im.crop((0, 0, im.width, h)); im = im.resize((w, round(h * w / im.width / 2) * 2), Image.LANCZOS)
        (T.paste_bug(im, frac=T.MARK_SMALL, alpha=.85, colour="white") or im).convert("RGB").save(f"{d}/{f.name}")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-framerate", fps, "-i", f"{d}/%04d.png", "-vf", "split[a][b];[a]palettegen=max_colors=160[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", "-loop", "0", out], check=True)
