"""Boxes in, state out: the frozen forecast (scripts/eta.py, scripts/replay.py), people in the track zone, one log row per train. Pure Python, no GStreamer.

    e = Engine(config, size, log="log/trains.csv"); state = e.feed(t, boxes)      boxes: (view, class, score, x1, y1, x2, y2) in full-frame pixels
The forecast gets three frames a second, as it was tested. Frames in between only move the drawn box and the count of people. A number is given only when the frozen code says `shown`."""
import csv, datetime, sys
from collections import deque
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT / "scripts"), str(Path(__file__).resolve().parent)]
from common import warp  # noqa: E402
from eta import Follow, with_far_errors  # noqa: E402  (frozen)
from replay import candidates  # noqa: E402  (frozen)
from rails import in_zone  # noqa: E402

STILL = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0))        # a fixed camera: nothing to undo
FORECAST_FPS = 3
THR = 0.4                                          # the frozen score limit (replay.py --thr)
GONE_S = 3.0                                       # after an arrival, this long without a train box at or past the line before the next train counts
JOIN_S, JOIN_PX = 6.0, 30.0                        # a trail that breaks and starts again no longer than this after, no farther up the track, is still the same train
FIELDS = ("train when clip first_seen_s first_number_s first_number actual_arrival_s seen_before_s warning_s number_10s left_10s diff_10s number_5s left_5s diff_5s "
          "people_in_zone note").split()


class Train:
    """What was seen of one train: where its lower edge was, and every number that was up."""

    def __init__(self, t): self.first, self.at, self.numbers, self.arrival, self.people = t, [], [], None, 0

    def row(self, n, clip, live, note=""):
        T, r = self.arrival, dict.fromkeys(FIELDS, ""); two = lambda v: round(float(v), 2)
        r.update(train=n, when=datetime.datetime.now().astimezone().isoformat(timespec="seconds") if live else "", clip=clip, first_seen_s=two(self.first), people_in_zone=self.people, note=note)
        if self.numbers: r.update(first_number_s=two(self.numbers[0][0]), first_number=two(self.numbers[0][1]))
        if T is None: return r
        r.update(actual_arrival_s=two(T), seen_before_s=two(T - self.first), warning_s=two(T - self.numbers[0][0]) if self.numbers else 0.0)
        for at in (10, 5):                         # the number that was up nearest to that moment, against the time that was really left then
            near = min(self.numbers, key=lambda q: abs(T - at - q[0]), default=None)
            if near and abs(T - at - near[0]) <= 1 / FORECAST_FPS + .01: r.update({f"number_{at}s": two(near[1]), f"left_{at}s": two(T - near[0]), f"diff_{at}s": two(near[1] - (T - near[0]))})
        return r


class Engine:
    def __init__(self, c, size, log=None, clip="", live=False, person_min=0.4):
        self.c, self.size = dict(c, size=tuple(size)), tuple(size); self.trk = with_far_errors(self.c); self.follow = Follow(self.trk, c["vp"][1]); self.line = c["line_y"]; self.mid = float(np.interp(self.line, self.trk.y, self.trk.mid))
        self.log, self.clip, self.live, self.person_min = log and Path(log), clip, live, person_min; self.tick, self.trains, self.done = -1, {}, deque(maxlen=20)
        self.count, self.passing, self.last_box = 0, False, -1e9; self.eta = []; self.last = dict(state="none", likely=None, early=None)

    def rows(self, boxes, M):
        m = {f"m{i}{j}": M[i][j] for i in range(2) for j in range(3)}
        return [dict(view=v, score=s, x1=a, y1=b, x2=c, y2=d, **m) for v, k, s, a, b, c, d in boxes if k == "train"] or [dict(view="none", score=0, **m)]

    def feed(self, t, boxes, M=STILL):
        """M maps this frame to the setup frame (common.Registrar); the default is a camera that does not move."""
        people = [b for b in boxes if b[1] == "person" and b[0] == "full" and b[2] >= self.person_min]; feet = warp(np.array(M, float), [((b[3] + b[5]) / 2, b[6]) for b in people]) if people else []
        inside = [in_zone(self.trk, self.c, *p) for p in feet]; got = candidates(self.rows(boxes, M), self.c, THR, self.size, self.trk); k = int(np.floor(t * FORECAST_FPS + 1e-6))
        if k > self.tick: self.tick = k; self.step(t, got, sum(inside))
        self.watch(t, boxes, np.array(M, float), sum(inside))
        best = min(got, key=lambda b: b["scale"] - .1 * b["score"], default=None)              # the sharpest view, as the forecast sorts them
        return dict(self.last, t=round(t, 3), box=[round(v, 1) for v in best["box"]] if best else None, score=round(best["score"], 2) if best else None, people=sum(inside),
                    people_boxes=[[*(round(v, 1) for v in b[3:7]), int(i)] for b, i in zip(people, inside)])

    def step(self, t, got, people):
        """One forecast frame."""
        out = self.follow(t, got); fresh = [r for r in self.follow.trails if r["t"] == t]; shown = bool(out and out[1]["shown"])
        if out: r, f = out; self.eta.append(dict(t=round(t, 3), **{k: round(float(v), 3) for k, v in f.items() if k != "shown"}, shown=int(shown), trail=r["id"], view=r["b"]["view"], score=r["b"]["score"]))
        for r in fresh:
            box = r["b"]["box"]; low = box[3] if r["b"]["bottom"] is None else r["b"]["bottom"]           # cut off by the picture: it is at least this far
            if low >= self.line: self.last_box = t                                              # still going past; a train standing farther up the track is not
            if r["id"] not in self.trains: self.trains[r["id"]] = self.join(r["id"], t, low) or Train(t)
            self.moved(self.trains[r["id"]], t, low, box, people)
        if shown and not self.passing: self.trains[out[0]["id"]].numbers.append((t, out[1]["likely"], out[1]["early"]))
        live = {r["id"] for r in self.follow.trails}                                            # trails the forecast has dropped
        for i in [i for i, q in self.trains.items() if i not in live and t - q.at[-1][0] > JOIN_S]:
            q = self.trains.pop(i)
            if q.numbers and q.arrival is None and not self.passing and q not in self.trains.values(): self.write(q, "lost before the line")
        if self.passing and t - self.last_box > GONE_S: self.passing = False; self.trains = {}
        if self.passing: self.last = dict(state="arrived", likely=None, early=None)
        elif shown: self.last = dict(state="counting", likely=round(float(out[1]["likely"]), 2), early=round(float(out[1]["early"]), 2))
        else: self.last = dict(state="seen" if fresh else "none", likely=None, early=None)
        q = max((q for q in self.trains.values() if q.numbers and q.arrival is None and t - q.at[-1][0] <= 1), key=lambda q: q.numbers[-1][0], default=None)
        if self.last["state"] == "seen" and q: self.last["before"] = [round(float(q.numbers[-1][1]), 2), round(t - q.numbers[-1][0], 2)]       # the number went away again: the last one, and how long ago

    def watch(self, t, boxes, M, people):
        """The real arrival, on every analyzed frame. Close to the line a fast train's box can jump too far for the forecast's own trail, so the train that was
        followed is also looked for in the whole picture: a box in the same place across, reaching lower. This only times the arrival; it never touches the forecast."""
        big = [(b, warp(M, [((b[3] + b[5]) / 2, b[6])])[0]) for b in boxes if b[0] == "full" and b[1] == "train" and b[2] >= .2]
        if self.passing and any(b[4] < self.line < b[6] and b[3] < self.mid < b[5] for b, _ in big): self.last_box = t; return         # still going past
        for q in dict.fromkeys(self.trains.values()):
            at, low, x1, y1, x2, y2 = q.at[-1]; w, h = x2 - x1, y2 - y1
            if q.arrival is not None or at >= t or t - at > 1: continue
            near = [(b, p) for b, p in big if b[2] >= THR and x1 - w / 4 < (b[3] + b[5]) / 2 < x2 + w / 4 and p[1] >= low and b[6] - b[4] > .7 * h]
            if near: b, p = max(near, key=lambda q: q[0][2]); self.moved(q, t, p[1], b[3:7], people)

    def moved(self, q, t, low, box, people):
        """A new place for this train's lower edge; past the line, that is the arrival, at the moment between the two frames."""
        was = q.at[-1] if q.at else None
        if was and was[0] == t: return                                                          # the same frame, seen in another view
        q.at.append((t, float(low), *map(float, box)))
        other = any(o is not q and o.numbers and o.arrival is None and t - o.numbers[-1][0] <= 1 for o in self.trains.values())
        if other and not q.numbers: return                                                      # the countdown on the page is for another train: this one never had a number
        if was and was[1] < self.line <= low and q.arrival is None and not self.passing:
            q.arrival = was[0] + (t - was[0]) * (self.line - was[1]) / (low - was[1]); q.people = people; self.passing, self.last_box = True, t; self.write(q); self.last = dict(state="arrived", likely=None, early=None)

    def join(self, new, t, low):
        """The train an earlier, broken trail belonged to, if this one goes on where it stopped."""
        old = [q for i, q in self.trains.items() if i != new and q.arrival is None and 0 < t - q.at[-1][0] <= JOIN_S and low >= q.at[-1][1] - JOIN_PX]
        return max(old, key=lambda q: q.at[-1][0], default=None)

    def write(self, q, note=""):
        self.count += 1; row = q.row(self.count, self.clip, self.live, note or ("" if q.numbers else "no number was shown")); self.done.append(row)
        if self.log:
            self.log.parent.mkdir(parents=True, exist_ok=True); new = not self.log.exists() or not self.log.stat().st_size
            with open(self.log, "a", newline="") as f: w = csv.DictWriter(f, FIELDS); new and w.writeheader(); w.writerow(row)

    def close(self):
        """The clip is over: a train that had a number and never reached the line still gets its row."""
        for q in dict.fromkeys(self.trains.values()):
            if q.numbers and q.arrival is None and not self.passing: self.write(q, "clip ended before the line")
