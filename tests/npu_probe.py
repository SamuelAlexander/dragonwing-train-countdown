"""Which NPU settings give the CPU's answer? One setting per process, one picture of the tuning clip. npu_probe.py MODEL.tflite KEY=VALUE... (on the board)"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from common import *
from ai_edge_litert.interpreter import Interpreter, load_delegate

opts = dict(a.split("=") for a in sys.argv[2:]); cpu = opts.pop("cpu", None); c = load_config("cn")
im = setup_frame(dict(path=c["path"], setup_t=32))[0:640, 620:1260]
n = Yolox.__new__(Yolox)
n.i = Interpreter(sys.argv[1], num_threads=2, experimental_delegates=[] if cpu else [load_delegate("libQnnTFLiteDelegate.so", options={"backend_type": "htp", **opts})])
n.i.allocate_tensors(); n.inp = n.i.get_input_details()[0]; n.out = {o["name"]: o for o in n.i.get_output_details()}; n.quant = n.inp["dtype"] == np.uint8
r = [n(im, 0.3) for _ in range(3)]; s, k = n._get("scores"), n._get("class_idx")
print("RESULT", Path(sys.argv[1]).parent.name, sys.argv[2:], "boxes", r[-1].round(2).tolist()[:2], "scores over 0.3:", int((s > .3).sum()), "classes", np.unique(k[s > .3])[:8].tolist(),
      "nan", int(np.isnan(s).sum()))
