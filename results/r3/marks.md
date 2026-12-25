# The last test: a camera above the track, looking down it (24 Dec 2026)

Written and committed before any clip for this test was looked at, and before any detection. One run. A miss is reported as it is: no third round.

## Why, and what is only a guess
Round 2 missed three of its four marks on ten new trains filmed from mixed angles. Afterwards the two clips filmed from high above the track (cn, the tuning clip, and
cn3957) turned out to be the good ones. **The rule below was made from those two clips after seeing their results, so it is a guess until this test.** They can't count here.
There is a reason to expect it: a row of pixels covers less track when the camera is higher. With a 60 degree lens (1920 px wide, about 1,660 px focal length), a train 250 m away
stands about 33 px below the horizon from 5 m up and 13 px from 2 m up, so one pixel of error is about 3% of the distance, or about 7%.

## The camera rule
1. The camera is **5 m or more above the rails**.
2. It is **no farther to the side of the track's centre than it is high**.
3. It looks along the track at the train coming towards it. Daylight, as in round 2.

Both numbers come from the two marked rails (`scripts/camera.py`), with the straight stretch nearest to the camera and the known gauge of that railway:
- width between the rails at row y = a * (y - y0); height = gauge / a
- sideways slope of the track's centre line, px per row = s; distance to the side = |s| * height, so point 2 is simply |s| <= 1
Assumptions: level picture, flat straight track near the camera. A tilt adds directly to s, so the tilt is read from something upright in the picture and taken out when it is
more than 2 degrees. The two estimates are rough (10 to 20%). A clip between 4 and 5 m, or with |s| from 1 to 1.2, is listed as "near miss" and does not count.

## What is scored
The version frozen for round 2 (339ab50), unchanged: int8 YOLOX on the IQ-9075's NPU, three views a frame, 3 frames a second, the defaults in `scripts/eta.py` and
`scripts/replay.py`. Nothing is tuned for this test. `scripts/score.py` scores it after the arriving train's trails are confirmed by eye.

## Which clips count
Real clips, by round 2's rules 1 to 3 and 5 (`results/r2/marks.md`) plus the camera rule: a new train, fixed camera, no zoom or cut, real speed, 15 s or more from first visible to
the line, terms that allow showing it, rails, line and arrival set by eye and committed before any detection. None of the twenty clips already seen. Search: the rest of the Commons
queue in its order, then Pexels, then Pixabay; stop at ten that count or when the three are searched. Every clip refused after its rails were marked is listed with the reason.

Simulated clips (rendered by us, exact arrival known), scored apart and always called simulated:
- **Counting set, eight:** inside the camera rule, steady speed, and the train's front 30 px or higher at 10 s before arrival. That last point is a condition real clips don't get:
  we already know from three stills that the detector does not find a train 13 to 18 px high.
- **Limits set, six:** where we expect it to break: lower cameras, too far to the side, a fast train with a wide lens, a braking and a speeding-up train. Reported one by one, no marks.

## Marks, for the real clips and for the simulated counting set, each on its own. Shares round up
| | Mark |
|---|---|
| A. Arrival time | median absolute error 2.0 s or less at 10 s before arrival; no number then is a miss (infinite) |
| B. Earliest time | at 10 s before arrival there is a number and its earliest time is at or before the real arrival, on 9 in 10 |
| C. No false numbers | no number that belongs to anything but the arriving train, up to its arrival; the time without a train is stated |
| D. Seen early | the arriving train is detected 15 s or more before arrival and holds, on 8 in 10 |

The result is worded "on n real clips" and "on n simulated clips". With fewer than six real clips it says "n real clips, too few to say how often it holds".
Reported whatever they are: errors at 15 and 5 s, the train's height in pixels at 10 s, trains that brake or speed up, every failure.

## Added 24 Dec 2026, 18:10, still before any detection on any of these clips
The marks above are unchanged. The search showed that clips filmed from bridges mostly show the train for only 8 to 13 s, so they can't be judged 10 s before arrival. Two more groups, each on its own:
- **Real, short approach:** inside the camera rule and every other rule above, but with 7 s up to 15 s from first visible to the line. Judged 5 s before arrival:
  A5, median absolute error 2.0 s or less, no number then is a miss; B5, there is a number and its earliest time is at or before the real arrival, on 9 in 10; C as above. D does not apply.
  A pass here says "5 s ahead" and nothing about 10 or 15 s.
- **Real, outside the camera rule:** a clip that meets everything except the camera rule. Reported one by one, no marks. First one: Pixabay 341394 (about 7 m up, 9 m to the side, slope 1.24), refused by the rule after its rails were marked.

## Added 24 Dec 2026, evening, before any simulated clip was rendered: details of the simulated clips
- "30 px or higher at 10 s" means the **whole visible train box** (`train_box` in the truth file). The wording above said "front", which was wrong: the sizes we know (found at 34 px, not at 13 to 18 px) were
  whole boxes. By geometry C1 to C8 are 37 to 61 px at 10 s, so all eight count. The front face alone would be 23 to 41 px, and only C1 and C2 would reach 30.
- At 15 s the box is 43, 35, 33, 30, 26, 25, 28 and 27 px for C1 to C8. We don't know whether the detector finds a train between 18 and 34 px, so mark D may be missed from size alone. **The lenses stay as they are**,
  and the box height at 15 s is printed beside each result.
- Three versions of one train body: they are not three independent trains, and the result says so.
- L1 stands 2.5 m to the side (at 0 m the camera would be hit by the train). C8 is tilted 7 degrees, the others 4. L6 starts 282 m out at 40 km/h and reaches the line at 62 km/h. L5 arrives at 23.69 s.
- Arrival in the simulated clips comes from the truth file, not from the eye.
- Correction, 24 Dec 2026, before any frame was rendered: the three train versions differ in height (3.70, 3.95 and 4.15 m), so the calculated box heights for C1 to C8 are 58, 51, 52, 42, 40, 40, 39 and 44 px at 10 s
  and 41, 35, 35, 28, 26, 26, 26 and 29 px at 15 s. All eight still count. The final sizes come from the truth files.
- The train's real width (`train_width_m`) is taken out of the simulated configs before the run, so the forecast uses its default, as with the real clips.
