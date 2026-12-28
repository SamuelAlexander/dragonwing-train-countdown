# See a Train Far Away and Count Down to Its Arrival

A camera above the track timed two of four new real trains to within 2 s, 5 s before arrival. The other two had no number yet.

**Author:** Samuel Alexander  
**Target:** Qualcomm Dragonwing IQ-9075 EVK  
**Software:** Qualcomm IMSDK 2.1 in Docker, Python  
**Model:** YOLOX, 8-bit, ready-made from Qualcomm AI Hub (Apache-2.0)  
**Difficulty:** Intermediate  
**Time:** About 1 hour (my estimate, not timed)  
**Repository:** https://github.com/SamuelAlexander/dragonwing-train-countdown

![A red freight train comes down the track toward the camera; a white number painted on the rails counts from 9 to 0 as the train reaches a line drawn across the track](images/hero.gif)

*The blue shape is the gap still to go, measured along the rails. How fast it shrinks gives the seconds. This is the clip we tuned on: a worked example, not a test result. The smoothed clock on screen reached zero 0.2 s after the train did.*

> **Nobody should use this for safety.** On two of the four new real trains there was no number yet 5 seconds before arrival. The "earliest" time on the screen was already too late in 14 of 44 readings on real trains. When a simulated train sped up, the number was 2.9 s too high 10 s before arrival, and further off before that: the train came sooner than the screen said. This is an experiment to learn from. It doesn't replace a lookout or a signal, and it isn't certified for anything.

## The problem

Look down a straight railway line. You notice the train long before you can tell how soon it will be here. A camera has the same trouble, but it can measure. The rails are a ruler lying in the picture: their real spacing is known, so every row of pixels has a distance.

This guide turns that into a countdown on the Dragonwing IQ-9075. You'll mark two rails and a line in a web page, let the board find the train, and check its number with your own eyes.

## What it does on real trains it had never seen

We froze every setting, wrote down what would count as a pass, and ran each clip once. Start with a miss:

![A red train passes a station seen from above. The board shows a dash until the train is almost at the line; the number comes 1.8 seconds ahead](images/real-misses.gif)

*Real train, a miss. The detector finds the train late, under the wires and roofs, so the number comes 1.8 s before arrival.*

![A yellow-fronted train comes round a bend toward a bridge. The board's number and the actual time left run side by side, less than a second apart](images/real-works.gif)

*Real train, a hit. The number comes 5.4 s ahead and is 0.3 s off at the 5 s mark.*

| 4 new real trains, camera above the track | Result | We asked for |
|---|---|---|
| A number within 2 s of the truth, 5 s before arrival | 2 of 4 | a median error of 2 s or less, **missed** |
| "Earliest" time not too late at that moment | 2 of 4 | 9 in 10, **missed** |
| Clips with a false number | 0 of 4 | none, met |

The other two trains had no number at all at that moment, which counts as a miss. We could judge these clips no earlier than 5 s ahead: they show the train for only 8 to 9.4 s. Four clips are too few to say how often it works, and all of them are in daylight. A fifth clip, from a camera too far to the side for our rule, was 0.08 s off at 5 s but had no number at 10 s.

An earlier test was worse:

| 10 new real trains, mixed camera angles | Result | We asked for |
|---|---|---|
| A number within 2 s of the truth, 10 s before arrival | 1 of 10 | a median error of 2 s or less, **missed** |
| "Earliest" time not too late at that moment | 3 of 10 | 9 in 10, **missed** |
| Train seen 15 s ahead, and held | 5 of 10 | 8 in 10, **missed** |
| "Earliest" time already too late, all readings | 16 of 176 | |
| Clips with a false number | 0 of 10 | none, met |

Seven of the ten had no number at all 10 s ahead, and one never got a number. Of the three that had one, the number was 0.5 s off, 4.2 s too low and 5.3 s too high. At 5 s the median error was 2.8 s, counting a train with no number as a miss.

**Daylight only.** In two clips at dusk the detector was nearly blind: it held one train for only the last 1.8 s, and the other not at all.

The good clip in that test was filmed from high above the track, as was the clip we tuned on. So we made that a rule for the camera: 5 m or more above the rails, and no farther to the side than it is high. The four trains in the first table follow that rule. Errors clip by clip: [the four](https://github.com/SamuelAlexander/dragonwing-train-countdown/blob/main/results/r3/score.short.w8a8.csv), [the ten](https://github.com/SamuelAlexander/dragonwing-train-countdown/blob/main/results/r2/score.new.w8a8.csv).

## What it does on simulated trains

![Two charts of the error against the real seconds left. Seven of eight simulated trains have a number 10 seconds ahead. Two of four real trains have one 5 seconds ahead](images/last-test.png)

*Each line starts when the board first shows a number. Look at how late the two copper lines on the right start: those are the real misses.*

**Simulated trains are the easy case.** We drew these clips, so the rails and the arrival line are exact, straight from the 3D scene. A person clicking on rails is never that precise. The track is straight, the speed is steady, and we only used views where the train is at least 30 pixels tall 10 s ahead. The eight clips show three versions of one train body.

With all that help, 7 of 8 simulated trains had a number within 2 s of the truth, 10 s ahead. The eighth got its number just after that mark. The "earliest" time held on the same 7 of 8. We had asked for all of them, so that mark was missed even here. The other three marks were met: a median error of 0.58 s at 10 s, the train seen 15 s ahead on 7 of 8, and no false number. [Errors clip by clip](https://github.com/SamuelAlexander/dragonwing-train-countdown/blob/main/results/r3/score.counting.w8a8.csv).

Then we made it harder:

![Two simulated trains side by side. The braking one gets a number that is too low, the one speeding up a number that is too high](images/speed-changes.gif)

*Simulated. The app assumes the speed stays the same. Braking makes the number too low. Speeding up makes it too high, which is the dangerous way round.*

| Simulated, 10 s before arrival | The number was |
|---|---|
| Train speeds up | 2.9 s too high |
| Train brakes | 1.9 s too low |
| Camera only 2 m above the rails | 4.5 s too high |
| Camera 3.5 m above the rails, 2 m or 6 m to the side | 0.5 s and 0.85 s too high |
| Train at 160 km/h | not there yet: it came 3 s ahead |

So the simulation doesn't prove the camera rule either: all three cameras that broke it stood lower than 5 m, and only the lowest one failed.

## When no train is coming

A countdown that starts for nothing is soon ignored. So we collected clips where no train comes along the marked track: empty track, trains on the next track, and trains driving away.

![Left, a train passes on the next track; right, a train drives away on the marked track. Under both, the board says: no number](images/no-train-coming.gif)

*The board looks at these trains too. A box shows only when a detection falls on your rails, and a number only when that train comes closer along them.*

In 7.6 minutes, 14 stretches from 11 camera views, there was no false number. That is short: a true rate of up to 0.4 false countdowns a minute would still fit it (95 %). Only 1.3 minutes were plain empty track, and all of it was in daylight.

## How it works

![Four panels of the same moment: the picture with two close-ups, the train found, the gap along the rails, and dots falling to zero over time](images/how-it-works.gif)

*Watch the dots at the bottom right. They are the gap still to go; where they are heading for zero, the train arrives.*

1. **Look three times.** A far train is only a few dozen pixels. The board looks at the whole picture, and at two close-ups around the point where the rails seem to meet.
2. **Find the train.** YOLOX, an object detector that already knows trains and people, draws the box. We didn't train anything.
3. **Measure along the rails.** The lower edge of the box sits on the track. Where the rails look half as far apart, they are twice as far away. The width and height of the box help when the train's front is cut off. That turns pixels into a gap, counted in track widths.
4. **Count.** Gap divided by speed gives the seconds. The app wants a few seconds of steady approach before it shows anything, and keeps an "earliest" time beside the likely one.

![The app in three panels: the camera and the one-time setup on the left, the steps on the board in the middle, and the web page with the number 5 on the right](images/how-it-works.png)

*Everything runs on the board. The parts in copper are this repository's own code; the rest is Qualcomm's IMSDK.*

## What you need

- Dragonwing IQ-9075 EVK with Ubuntu, on your network, and about 5 GB of free disk for the container (an estimate)
- A computer with a browser, in the same network. A phone works for watching, but not for marking the track
- For live use: a USB camera that gives 1920 x 1080 MJPG at 30 frames a second (I used a Logitech MX Brio), daylight, and a fixed place high above a track, where you are allowed to be. Never set anything up on railway land

No railway nearby? Steps 1 to 4 use a free clip.

## Step 1: set up the board

On the board, install Docker and add Qualcomm's device and environment files, which tell Docker what the container may use (NPU, GPU, video codec). They come from [Qualcomm's Docker page for image 2.1.0](https://imsdkdocs.qualcomm.com/archives/2.0.0/advanced/docker):

```bash
sudo apt update && sudo apt install docker.io qcom-fastrpc1 curl unzip git
sudo usermod -aG docker $USER    # log out and in again to apply
sudo mkdir -p /etc/cdi /etc/docker/env
BASE=https://git.codelinaro.org/clo/le/sdk-tools/-/raw/fcc71f5f12791f77d8174cb5772eab6c785578d7/qimsdk-debian
sudo curl -fL --retry 5 --retry-delay 10 -o /etc/cdi/qimsdk.json "$BASE/cdi/qcs9075_ubuntu_desktop_qimsdk.json?inline=false"
sudo curl -fL --retry 5 --retry-delay 10 -o /etc/docker/env/qimsdk.env "$BASE/env/qcs9075_ubuntu_desktop_qimsdk.env?inline=false"
```

**Gotcha:** that server limits downloads (HTTP 429). If curl gives up with error 22, wait a few minutes and run the line again.

**Not tested from zero:** my board already had Docker and these two files. I walked through steps 2 to 4 on it from a fresh copy, but not this step.

## Step 2: get the code, the model and a clip

```bash
mkdir -p ~/projects && cd ~/projects
git clone https://github.com/SamuelAlexander/dragonwing-train-countdown.git && cd dragonwing-train-countdown
mkdir -p models/yolox_w8a8 clips
curl -fLO https://qaihub-public-assets.s3.us-west-2.amazonaws.com/qai-hub-models/models/yolox/releases/v0.70.0/yolox-tflite-w8a8.zip
unzip -j yolox-tflite-w8a8.zip -d models/yolox_w8a8 && ls models/yolox_w8a8    # yolox.tflite is the one we need
```

The model is Qualcomm's own 8-bit build of YOLOX, listed on [its model page](https://huggingface.co/qualcomm/Yolo-X).

For the clip, open [this Pixabay page](https://pixabay.com/videos/id-218495/) on your computer, download the 1920 x 1080 version, and copy it to the board as `clips/pixabay-218495.mp4`. Its rails are already marked in `configs/uk218495.json`.

## Step 3: watch a countdown

```bash
app/start_container.sh           # plug a USB camera in before this
docker exec -it qimsdk-train python3 app/server.py --source clips/pixabay-218495.mp4 --config uk218495 --pace --steady --loop
```

Open `http://<the board's address>:8090` in your browser. `hostname -I` on the board prints the address.

![The app's web page. It says Train seen, then a countdown starts at 6 while the train comes down the marked track, then Arrived](images/app-live.gif)

*The page with real detections from the board. First "Train seen", then the number. In the last second the board often loses the number again and shows the last one with its age. Then "Arrived".*

`--pace` plays the clip at its own speed. `--steady` lines every frame up with the setup picture, for a camera that sways or was held by hand. Without it, the camera must not move at all.

**Gotcha:** the log says `Failed to set powerConfig with error 0x32ce`. The fast mode still works, see the speeds below. The line that matters is `Replacing 317 out of 317 node(s) with delegate`: the whole network runs on the NPU.

## Step 4: mark your own track

Click **Setup**, then **Start over** to clear the marks that came with the clip.

![Clicks go up the left rail in pink, then up the right rail in blue, then the arrival line; the app draws the rails back in aqua](images/setup.gif)

*Click up the left rail, then the right rail, then the line. The app draws the rails back the way it understands them.*

- Press **2. Right rail** before you click the right rail, and **3. Arrival line** before the line. The app doesn't move on by itself.
- Zoom in with the scroll wheel. The page has no pinch zoom, so mark on a computer, not a phone. At the far end a pixel is many meters of track, so this is where care pays.
- Click the inner edge of the rail, at least four points on each, more on a bend.
- The far point is where a train first shows. The app guesses it from the rails; click to correct it. The two close-ups are cut around it.
- Check the track gauge (1.435 m on most lines), type a new name such as `bridge-test` and click **Save and start**. The page says "Saved as configs/bridge-test.json" and starts counting. The names that come with this repository are protected.

If the aqua lines don't lie on your rails, the number will be wrong. Undo and click again.

## Step 5: ask what this spot can give

Before you set up a camera for good, ask how much warning that position could give on paper. On the Setup page enter the line speed, the seconds your own rule asks for, and the camera's lens angle or a distance you know.

![The app beside a simulated track. Under the number 11 it says: your rule asks for 20 s, on paper this position is too short](images/site-check.png)

*Simulated clip. At 40 km/h this spot shows a train for 19.1 s. The rule asked for 20 s, so the answer is no.*

It starts counting where a train 3.7 m high is 30 pixels tall, and takes off 6 s for the time the number needs. The slowest of our eight simulated trains took 5.8 s from that point. Two of the four real trains got their number only 1.8 and 2.4 s before arrival, so treat a "yes" as a reason to test, not as an answer. The distance itself was at most 1.12 % off on simulated clips, with exact rails and the true lens angle. Hand-clicked rails will do worse.

## Step 6: go live

Stop the clip with Ctrl-C and plug the camera in. Start the container again, so it can see the camera:

```bash
app/start_container.sh           # prints "camera node: /dev/video..."; with two, take the first
```

Use the node it printed. The first time, start without a setup, mark the track as in Step 4 and give it its own name, such as `my-camera`:

```bash
docker exec -it qimsdk-train python3 app/server.py --source /dev/video0
```

From then on, stop it with Ctrl-C and start it with the name you saved:

```bash
docker exec -it qimsdk-train python3 app/server.py --source /dev/video0 --config my-camera
```

![The app after a simulated train: Arrived, and a row under Last trains with the warning, and the numbers said at 10 and 5 seconds](images/arrived.png)

*Simulated clip. After each train a row appears: how long the warning was, what the app said 10 and 5 s before, and how far off that was.*

The app counts people in the track zone. After each train it adds a line to `log/trains.csv`: when the train's box crossed your line, and the number that was up about 10 and 5 s before. That crossing is the detector's own view, not an independent clock. If the box is lost before the line, the crossing stays empty. A train that was never followed gets no line at all, and neither does a train that never got a number and was lost before the line. So the log hides some misses. And while a train stands across your line, the page stays on "Arrived".

**Not tested yet:** I ran the live camera path indoors. No real train has come through a live camera so far, and people in the zone were tested with made-up boxes only. `--steady` failed on the live camera: it couldn't line up any of the 64 frames it looked at. Fix the camera firmly and leave it out. To judge it, use your own stopwatch, not the log.

**Gotcha:** anyone in your network can open the page and change the setup. Use a network you trust.

## How fast, and is it the same as the test?

The results above come from a test script that ran the 8-bit model on the board's NPU, picture by picture. The app does the same through IMSDK, much faster.

![347 dots along a dotted diagonal: the app's number against the test script's number](images/app-vs-test.png)

*Far away the dots spread; close to the line they agree. This compares two programs. It says nothing new about accuracy.*

| App against test script, same clips | 4 real trains | 8 simulated |
|---|---|---|
| Moments where both show a number | 43 | 304 |
| Difference, median | 0.09 s | 0.17 s |
| Difference, largest | 0.47 s | 2.50 s |
| Only the app shows a number | 3 | 5 |
| Only the test script does | 1 | 8 |

Of the test's train boxes, the app finds 98.3 % again (boxes that overlap by half or more). IMSDK scales pictures and converts colors a little differently from the test script.

![Bars: 106.2 frames a second in fast mode, 75.3 without it, 14.6 from a USB camera](images/speed.png)

*The whole app on the IQ-9075, from decoding to forecast. An open web page doesn't slow it down.*

The clip is 33 s long, 1920 x 1080, with the CPU clock pinned to its highest speed. "Without it" is `--perf 0`. The camera run wasn't pinned and was asked for 15 frames a second. Step 3 is slower on purpose: with `--steady` the app looks at 6 frames a second, and the forecast itself uses three.

## About the video at the top

- The number is the test script's forecast from the board's detections, smoothed by a display rule: a clock pulled gently toward the latest forecasts, so it never counts up. That clock reached zero 0.2 s after the train crossed the line. The "never off by more than 0.7 s" in the last picture is about the forecasts behind it.
- It was filmed by hand from above the track. We steadied it.
- The box is drawn around the train's front, placed from the width of the rails. The detector's own box covers the whole train, back to the horizon.
- For the last moments (from 34.9 s in the original clip) we read the train's position by eye, because the close view cuts the train off there. The number doesn't use those readings.

## When something goes wrong

| What you see | What to do |
|---|---|
| "No picture" and an error about the source | Clips must be H.264, 8 bit. Convert others with `ffmpeg -i in.mp4 -c:v libx264 -pix_fmt yuv420p out.mp4` (to do it on the board, first `sudo apt install ffmpeg`) |
| The camera isn't found | Plug it in, then run `app/start_container.sh` again |
| The camera doesn't start at a smaller size | Use `--camera-size 1920x1080`. The MX Brio refused 1280x720 |
| "Picture moved" | `--steady` can't find the setup picture again: too dark, or the camera was turned. Mark the track again |
| "Train seen" but never a number | The train is too far, too short in view, or not on the marked rails. Zoom in and check the rails |
| A newer container behaves differently | The script names the exact image I ran, IMSDK 2.1. The `latest` tag moves |

## What's in the repository

```text
app/        the live app: pipeline, web page, setup, site check
scripts/    the forecast (eta.py), the test scripts; the chart and clip makers, which need my own drawing tools
configs/    the marked rails of every clip and camera
results/    raw detections, forecasts and scores; the marks written before each test
tests/      checks that run on a computer, and the app against the saved test
images/     pictures and clips of this page
```

The pass marks were written before the runs: [`results/r3/marks.md`](https://github.com/SamuelAlexander/dragonwing-train-countdown/blob/main/results/r3/marks.md) for the last test, [`results/empty/marks.md`](https://github.com/SamuelAlexander/dragonwing-train-countdown/blob/main/results/empty/marks.md) for the track without a train. The clips themselves aren't in the repository; the lists beside the marks link to them.

## Credits

- Video at the top: "[CN train passing through St. Catharines](https://commons.wikimedia.org/wiki/File:CN_train_passing_through_St._Catharines.webm)" by [Gogerr](https://commons.wikimedia.org/wiki/User:Gogerr), Wikimedia Commons, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Edited: steadied, cropped, shortened, with the box, line, number and words added
- Train round the bend, in the clips, the diagram and the app: [MUPHFI](https://pixabay.com/videos/id-218495/), Pixabay. Also by MUPHFI: [the next track](https://pixabay.com/videos/id-341392/) and [driving away](https://pixabay.com/videos/id-221838/)
- Station seen from above: [train_video](https://pixabay.com/videos/id-7503/), Pixabay
- Also in the test: [heztherock](https://pixabay.com/videos/id-48589/), Pixabay, and [Wilmer Álvarez Perdomo](https://www.pexels.com/video/15524997/), Pexels
- YOLOX (Megvii, Apache-2.0), in Qualcomm's build from AI Hub. Montserrat, SIL Open Font License

## License

The code is Apache-2.0, see `LICENSE`. That doesn't cover the footage: the video at the top in every shape, and `images/hero.gif`, are [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), like the clip they are made from. The other clips stay under the Pixabay and Pexels licenses.
