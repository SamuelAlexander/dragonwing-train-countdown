"""images/hero.gif: HERO_NOMARK=1 hero.py video X.mp4, then hero_gif.py X.mp4 images/hero.gif. 480 px wide, 7.5 frames a second.
The corner mark goes on here, at 5 % instead of 3.5 %: at 12 px it got lost on sunlit grass."""
import os, subprocess, sys, tempfile
sys.path.insert(0, os.path.expanduser("~/Projects/studio/brand"))
from pathlib import Path
from PIL import Image
import tokens as T
src, out = sys.argv[1:]
with tempfile.TemporaryDirectory() as d:
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", src, "-vf", "fps=7.5,scale=480:-1:flags=lanczos", f"{d}/%04d.png"], check=True)
    for f in sorted(Path(d).glob("*.png")):
        im = Image.open(f).convert("RGB"); (T.paste_bug(im, frac=T.MARK_SMALL, alpha=.85, colour="white", corner="bl") or im).convert("RGB").save(f)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-framerate", "7.5", "-i", f"{d}/%04d.png", "-vf",
                    "split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle", out], check=True)
