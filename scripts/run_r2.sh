#!/bin/bash
# The whole round 2 run, on the board: run_r2.sh seen|new. Reads "clip end_s" lines from results/r2/clips.NAME.txt (end: 1 s after the arrival).
# int8 on the NPU is the version that is scored; float on the CPU is reported beside it. Detection is skipped for a clip that already has both files.
cd "$(dirname "$0")/.." || exit 1
export TRAIN_CLIPS=${TRAIN_CLIPS:-$PWD/clips} OPENBLAS_NUM_THREADS=1
mkdir -p logs results/r2
det() { # model part extra clip end
  f=results/detect/$4.$1$2.csv
  [ -s "$f" ] || .venv/bin/python scripts/detect.py "$4" --fps 3 --end "$5" --model "$1" --models models ${2:+--part $2 --crops 320} $3 > "logs/r2_$4.$1$2.log" 2>&1 || { echo "FAILED $4 $1$2"; rm -f "$f"; }
}
export -f det
L=results/r2/clips.$1.txt
xargs -P 3 -L 1 bash -c 'det w8a8 "" --npu $0 $1; det w8a8 .c320 --npu $0 $1' < "$L"
xargs -P 3 -L 1 bash -c 'det float "" "" $0 $1; det float .c320 "" $0 $1' < "$L"
for m in w8a8 float; do cut -d' ' -f1 "$L" | sed "s/\$/ --model $m -q/"; done | OMP_NUM_THREADS=1 xargs -P 8 -L 1 .venv/bin/python scripts/replay.py
date > "logs/r2_$1.done"
