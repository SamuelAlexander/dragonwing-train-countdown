#!/bin/bash
# images/how-it-works.png from images/src/how-it-works.html. Needs Sam's brand tools; the PNG is in the repository, so a reader never has to run this.
set -eu
cd "$(dirname "$0")/.."; B=~/Projects/studio/brand/tools; T=$(mktemp -d)
echo "[{\"url\": \"file://$PWD/images/src/how-it-works.html\", \"out\": \"$T/raw.png\", \"w\": 1600, \"h\": 1200}]" > "$T/s.json"; node $B/shoot.mjs "$T/s.json"
echo "{\"assets\": [{\"kind\": \"mark\", \"src\": \"$T/raw.png\", \"out\": \"images/how-it-works.png\"}]}" > "$T/m.json"; $B/render.py "$T/m.json"
rm -r "$T"
