#!/bin/bash
# The app on the IQ-9075, on the README's clip: does it give the forecast it gave before? Run from the computer; needs the ssh alias iq9075 and Sam's `board` lock.
set -eu
cd "$(dirname "$0")/.."; D=projects/dragonwing-train-countdown; board lock iq9075 "train countdown: verify, about a minute" || exit 1
trap 'ssh iq9075 "docker stop qimsdk-train >/dev/null 2>&1 || true"; board unlock iq9075' EXIT
rsync -a --exclude __pycache__ --exclude /app/clips app scripts configs iq9075:$D/
ssh iq9075 "cd $D && app/start_container.sh && docker exec qimsdk-train python3 app/server.py --source clips/pixabay-218495.mp4 --config uk218495 --steady --fps 3 --no-page --log '' --record /tmp/v 2>&1 | grep -E 'RUN|317 out of' && docker exec qimsdk-train cat /tmp/v/eta.csv" | tee /dev/stderr | sed -n '/^t,/,$p' > /tmp/train-verify-eta.csv
.venv/bin/python - <<'P'
import csv
q = lambda p: {r["t"]: float(r["likely"]) for r in csv.DictReader(open(p)) if r["shown"] == "1"}
a, b = q("/tmp/train-verify-eta.csv"), q("results/app/runs/uk218495/eta.csv"); d = max(abs(a[k] - b[k]) for k in b if k in a)
print(f"{len(a)} numbers, {len(b)} before, largest difference {d:.3f} s"); raise SystemExit(set(a) != set(b) or d > .05)
P
