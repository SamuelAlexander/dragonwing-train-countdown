# The live app

It watches one camera or clip, counts down to a train's arrival at the line you draw, and shows it on a web page. Everything runs on the IQ-9075. This is an experiment: nobody should rely on it near a track. It does not replace a lookout or a signal, and is not certified.

## Start it on the board

You need Docker with Qualcomm's IMSDK 2.1 image, and the 8-bit YOLOX model at `models/yolox_w8a8/yolox.tflite`.

```bash
cd ~/projects/dragonwing-train-countdown
app/start_container.sh            # plug the USB camera in first
```

A clip (H.264, 8 bit), at its own speed:

```bash
docker exec -it qimsdk-train python3 app/server.py --source clips/pixabay-218495.mp4 --config uk218495 --pace --steady
```

A USB camera. The first time, leave out `--config` and mark the track on the Setup page. After that, give the name you saved:

```bash
docker exec -it qimsdk-train python3 app/server.py --source /dev/video0
docker exec -it qimsdk-train python3 app/server.py --source /dev/video0 --config platform-2
```

Then open `http://<the board's address>:8090` on any computer or phone in the same network. The board's own monitor stays dark. Anyone in that network can open the page and change the setup, so use a network you trust. Ctrl-C stops the app, `docker stop qimsdk-train` the container.

## Set up a camera

1. On the Setup page, zoom in and click up the left rail, then press "2. Right rail" and click up the right rail, from near to far. Then press "3. Arrival line" and click the line. The app draws the rails back as it understands them.
2. Check the far point, where a train first shows. The two close views are cut out around it.
3. Name it and save. That writes `configs/NAME.json`.
4. Site check: enter the line speed, the seconds your rule asks for, and the lens angle or a distance you know. You get an estimate on paper, for daylight. It takes 6 s off for the time the number needs: the slowest of the 8 simulated clips took 5.8 s (`delays()` in `site_check.py`).

## Options

| Option | What it does |
|---|---|
| `--fps 15` | frames analyzed a second, a multiple of 3; the forecast always takes 3 |
| `--steady` | undoes camera shake by lining every frame up with the setup picture (6 frames a second). Without it the camera must not move |
| `--pace`, `--loop` | play a clip at its own speed, again and again |
| `--camera-size 1920x1080` | the camera's picture size |
| `--no-page --record DIR` | no page, as fast as it goes; saves boxes, forecasts and speed |

Each train adds a row to `log/trains.csv`: first seen, first number, the numbers 10 and 5 s before the real arrival, and the people in the track zone.

## Files

| File | What it does |
|---|---|
| `source.py`, `gate.py` | camera or clip, three views on the NPU through IMSDK, boxes out |
| `engine.py` | boxes in; the forecast (`scripts/eta.py`, unchanged), people, log |
| `rails.py`, `site_check.py` | the marked track, the zone around it, the site check |
| `server.py`, `page/` | the web page |

`python tests/test_app.py` checks everything that runs without the board. It needs `numpy`, `opencv-python-headless` and `pillow`.
