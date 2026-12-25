"""frames() must hand over the picture that was on screen at the time it reports, at any rate. A made clip shows its own frame number."""
import subprocess, sys, tempfile
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from common import frames, setup_frame

with tempfile.TemporaryDirectory() as d:
    f = f"{d}/t.mkv"; w = subprocess.Popen(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "64x64", "-r", "30", "-i", "-", "-c:v", "ffv1", f], stdin=subprocess.PIPE)
    for i in range(120): w.stdin.write(np.full((64, 64, 3), 2 * i, np.uint8).tobytes())
    w.stdin.close(); w.wait(); bad = 0
    for fps in (1, 2, 3, 10):
        for start in (0, 1):
            for t, im in frames(f, fps, start):
                late = im.mean() / 2 / 30 - t
                if t < 3.9 and not -1 / 30 - .01 <= late <= .005: bad += 1; print(f"fps {fps} start {start} t {t:.2f}: picture is {late:+.2f} s off")
    s = setup_frame(dict(path=f, setup_t=1.0)).mean() / 60; bad += abs(s - 1) > .04
    print("setup frame at 1.0 s shows", round(s, 2)); print("FAIL" if bad else "ok"); sys.exit(bool(bad))
