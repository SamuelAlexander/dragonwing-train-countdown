#!/bin/bash
# The last test's one run, on the board, by results/r3/marks.md. Reads "clip end_s" lines from results/r3/clips.last.txt (end: 1 s after the arrival).
# run_last.sh results/empty does the same for the track with no arriving train (results/empty/marks.md).
# int8 on the NPU, the version frozen for round 2. Stops before any detection if a clip, its config or its place in the list is missing.
cd "$(dirname "$0")/.." || exit 1
export TRAIN_CLIPS=${TRAIN_CLIPS:-$PWD/clips} OPENBLAS_NUM_THREADS=1
R=${1:-results/r3}; L=$R/clips.last.txt; mkdir -p logs results/detect $R/eta
while read -r n e; do
  f=$(.venv/bin/python -c 'import json,sys; print(json.load(open(f"configs/{sys.argv[1]}.json"))["file"])' "$n") && [ -s "$TRAIN_CLIPS/$f" ] && [ -n "$e" ] || { echo "NOT READY: $n"; exit 1; }
done < "$L"
.venv/bin/python tests/test_sim_config.py || exit 1
det() { # part clip end
  f=results/detect/$2.w8a8$1.csv
  [ -s "$f" ] || .venv/bin/python scripts/detect.py "$2" --fps 3 --end "$3" --model w8a8 --models models ${1:+--part $1 --crops 320} --npu > "logs/last_$2$1.log" 2>&1 || { echo "FAILED $2 $1"; rm -f "$f"; }
}
export -f det
xargs -P 3 -L 1 bash -c 'det "" $0 $1; det .c320 $0 $1' < "$L"
cut -d' ' -f1 "$L" | sed "s#\$# --model w8a8 --out $R/eta -q#" | OMP_NUM_THREADS=1 xargs -P 8 -L 1 .venv/bin/python scripts/replay.py
date > logs/last.done
