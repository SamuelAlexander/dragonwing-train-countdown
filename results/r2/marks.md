# Round 2: rules and pass marks, written and committed before any new clip was looked for or opened (24 Dec 2026)

Everything up to this commit was tuned on the ten seen clips. Their scores (`score.seen.*.txt`) show the tuning worked; they prove nothing about new clips.

## What is scored
The version the board runs: int8 YOLOX on the IQ-9075's NPU, three views a frame (full, 640 crop, 320 crop), 3 frames a second, score 0.4, and the defaults in
`scripts/eta.py` and `scripts/replay.py` at this commit. One command does it all: `scripts/run_r2.sh new`; it stops if a view is missing. The float model is
reported beside it and does not count. `scripts/score.py` gives the result, after the arriving train's trails were confirmed by eye (`scripts/trail_sheet.py`).

## Which new clips count
1. A train or approach not in round 1. At most two clips from one camera position.
2. Fixed camera or removable drift, no zoom or cut, played at real speed, from first visible to arrival; 15 s or more from first visible to the line; terms that
   allow showing it. Same checks as gate 1 (`scripts/drift.py`). Trains that brake or speed up are kept.
3. **Daylight.** New and narrower than round 1. In the two dusk clips the detector did not give a usable box of the arriving train until the last 2 s (2es5: 1.8 s of
   lead; basni: none that held); headlight glare is the suspected cause. The two stay on record as misses, and the README says "daylight only". A clip is daylight
   when the train's front can be made out by eye 10 s before arrival.
4. Search order: Wikimedia Commons, then Pexels, then Pixabay. Candidates are listed and judged in the order found, with the reason for each refusal. Stop at ten
   that count, or when the three sources are searched.
5. Rails, line and arrival are set by eye and committed before any detection or forecast runs on the clip. The setup frame is at or before the first moment the train is
   visible. The rails are marked as far as both can be seen. The line goes at the nearest row where both rails are in the picture and the arrival can be read to 0.1 s.
   No clip is dropped after its forecast has been seen.

## Marks, one run. Shares are of all clips that count and round up (9 in 10 of eight clips is eight)
| | Mark |
|---|---|
| A. Arrival time | median absolute error 2.0 s or less at 10 s before arrival; a clip with no number then is a miss (infinite) |
| B. Earliest time | at 10 s before arrival there is a number and its earliest time is at or before the real arrival, on 9 in 10 |
| C. No false numbers | no number that belongs to anything but the arriving train, up to its arrival, on any clip; the minutes without a train on the marked track are stated |
| D. Seen early | the arriving train is detected 15 s or more before arrival and holds, on 8 in 10 |

At least six new clips, else there are too few to say anything: stop and tell HQ. With six to nine the result is "met on n clips", not "passed".
Reported whatever they are: errors at 15 and 5 s, how often the earliest time came too late in any frame, every failure, and trains that brake or speed up.
Any mark missed: stop, no second run on the same clips.

## Known before the run
- The forecast assumes steady speed. In simulation (`sim.txt`) a train braking at 0.5 m/s2 reads about 2 s early at 10 s out; one speeding up at 0.3 m/s2 reads 3 to 4 s late.
- The likely range (lo to hi) only decides when a number is shown. On the seen clips it held the real time less often than 90%, so it is not quoted as a confidence.
- Close to the line the "earliest" time came too late on some frames of the seen clips.
