# Track with no arriving train: rules, written before any clip for this test was opened, set up or run (25 Dec 2026)

The three rounds tested arriving trains. Almost all of those clips start with the train in view, so they say nearly nothing about numbers that come up when no train is coming.

## What counts as a false number
The number on the screen is a promise: "a train on this track reaches the line in N seconds". So **every number shown (`shown` = 1 in the forecast) while no train is coming towards the camera on the marked track is a false number**, whatever caused it. That includes a train on another track, a parked train, a train that is driving away on the marked track, a person, a sign, a shadow.
One frame is enough. Frames with a number less than 2 s apart are one false alarm.
A detection without a number is not a false number; it is counted and reported apart.

## Which stretches count
1. From clips on which this project's detector has never run (none of the clips in results/footage.csv, results/r2/footage_new.csv, results/r3/footage_real.csv or footage_sim.csv).
2. A stretch is 8 s or longer, without a cut, fixed camera or drift that registration removes, daylight, real speed, both rails of the marked track visible.
3. It ends at the last moment before a train coming towards the camera on the marked track can be seen by eye at full size, and at least 1 s before that. A stretch is run on its own, from its first frame, as if the camera had just been switched on.
4. Three kinds, reported apart: **empty** (no train to be seen anywhere), **elsewhere** (a train moves or stands on another track), **leaving** (a train drives away on the marked track).
5. At most two stretches from one camera position. Rails and line are set by eye and committed before the run. Any camera height; the ones inside the camera rule of results/r3/marks.md are also counted on their own.
6. A stretch refused after its rails were marked is listed with the reason. None is dropped after the run.

## What runs
The version frozen for round 2 and used in the last test, unchanged: int8 YOLOX on the IQ-9075's NPU, three views a frame, 3 frames a second. One run.

## Mark
No false number in any stretch. With less than 5 minutes in all, or fewer than 8 camera positions, the result is "too little to say" even at zero.
With zero in T minutes the README also gives what that can't rule out: up to 3 / T false alarms a minute (95 %, rule of three).
Any false number is shown with its picture. No second run and no change to the settings after it.
