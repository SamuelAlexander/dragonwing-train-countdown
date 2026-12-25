"""Do the NPU and the CPU give the same train boxes? Eight pictures from the tuning clip only. npu_vs_cpu.py MODELDIR (on the board)"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from common import *
m = f"{sys.argv[1]}/yolox_float/yolox.tflite"; c = load_config("cn"); cpu, npu = Yolox(m, 4), Yolox(m, npu=True); worst = ds = 0; n = 0
for t in (8, 16, 24, 32):
    im = setup_frame(dict(path=c["path"], setup_t=t))
    for v in (im, im[0:640, 620:1260]):
        a, b = cpu(v, 0.3), npu(v, 0.3); assert len(a) == len(b), (t, a, b)
        for p in a:
            q = b[np.abs(b[:, :4] - p[:4]).sum(1).argmin()]; worst = max(worst, np.abs(p[:4] - q[:4]).max()); ds = max(ds, abs(p[4] - q[4])); n += 1
print(f"{n} boxes compared, largest edge difference {worst:.2f} px, largest score difference {ds:.4f}"); assert n and worst < 1 and ds < 0.02
