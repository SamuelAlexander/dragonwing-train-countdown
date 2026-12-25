"""The app without the board: engine, track zone, log row, frame gate, site check, page wording. .venv/bin/python tests/test_app.py"""
import csv, json, re, sys, tempfile
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(R / "app"), str(R / "scripts")]
import rails, site_check
from engine import FIELDS, STILL, Engine
from eta import Follow, with_far_errors
from gate import Gate
from replay import candidates
SIZE = (1920, 1080); C = json.loads((R / "configs/sim_c1.json").read_text()); TRK = with_far_errors(dict(C, size=SIZE))


def train(seconds_left, v=11.0, view="full"):
    """A perfect box round a 3.0 x 3.7 m front that many seconds from the line, on the straight track of sim_c1; None once it has left the picture."""
    lam = 1 + v * seconds_left / TRK.line_m; y = float(np.interp(lam, TRK.lam[::-1], TRK.y[::-1]))
    if lam < TRK.lam[-1] or lam > TRK.lam[0]: return None
    g, m = np.interp(y, TRK.y, TRK.g), np.interp(y, TRK.y, TRK.mid); w = 3.0 / 2 / 1.435 * g; h = 3.7 * TRK.px_per_m / float(TRK.depth_at(np.array([lam]))[0])
    return (view, "train", .9, m - w, y - h, m + w, y)


def person(gauges, y=800.0, view="full", score=.8):
    x = np.interp(y, TRK.y, TRK.mid) + gauges * np.interp(y, TRK.y, TRK.g); return (view, "person", score, x - 20, y - 120, x + 20, y)


def drive(e, fps=15, arrive=20.0, until=28.0, extra=lambda t: [], M=STILL, shift=(0, 0)):
    out = []
    for i in range(int(until * fps)):
        t = i / fps; b = train(arrive - t); boxes = ([b] if b else []) + extra(t); dx, dy = shift
        out.append(e.feed(t, [(v, k, s, x1 - dx, y1 - dy, x2 - dx, y2 - dy) for v, k, s, x1, y1, x2, y2 in boxes], M))
    e.close(); return out


def refused(f, *a, **k):
    try: f(*a, **k)
    except ValueError as e: return str(e)
    raise AssertionError(f"accepted: {a} {k}")


def test_one_train():
    with tempfile.TemporaryDirectory() as d:
        log = Path(d) / "sub/trains.csv"; e = Engine(C, SIZE, log, "clip"); out = drive(e, extra=lambda t: [person(0)] if 19 < t < 21 else [])
        names = [s["state"] for s in out]; states = [s for i, s in enumerate(names) if not i or s != names[i - 1]]
        assert states == ["seen", "counting", "arrived", "none"], states
        assert all((s["likely"] is not None) == (s["state"] == "counting") for s in out)
        rows = list(csv.DictReader(open(log))); assert len(rows) == 1 and list(rows[0]) == FIELDS, rows; r = rows[0]
        assert abs(float(r["actual_arrival_s"]) - 20) < .03, r
        assert r["people_in_zone"] == "1" and r["note"] == "" and r["first_seen_s"] == "0.0", r
        assert abs(float(r["warning_s"]) - (float(r["actual_arrival_s"]) - float(r["first_number_s"]))) < .011, r
        for at in (10, 5):
            n, left, diff = (float(r[f"{k}_{at}s"]) for k in ("number", "left", "diff")); assert abs(left - at) < .35 and abs(n - left - diff) < .011 and abs(diff) < 1.5, r
        drive(Engine(C, SIZE, log, "clip")); assert len(log.read_text().splitlines()) == 3, "one header, two rows"


def test_same_numbers_as_the_frozen_code():
    """Every number is the one scripts/replay.py's loop gives for the same boxes at 3 frames a second, whatever the detection rate."""
    fo = Follow(TRK, C["vp"][1]); want = {}; m = {f"m{i}{j}": float(i == j) for i in range(2) for j in range(3)}
    for k in range(60):
        v, _, s, *b = train(20 - k / 3); got = fo(k / 3, candidates([dict(view=v, score=s, **dict(zip(("x1", "y1", "x2", "y2"), b)), **m)], C, .4, SIZE, TRK))
        if got and got[1]["shown"]: want[k] = round(float(got[1]["likely"]), 3)
    for fps in (3, 15, 30):
        e = Engine(C, SIZE); drive(e, fps, until=20); have = {round(r["t"] * 3): r["likely"] for r in e.eta if r["shown"]}; assert have == want and len(want) > 20, (fps, len(have), len(want))


def test_no_number_without_an_approach():
    e = Engine(C, SIZE); assert {e.feed(i / 15, [])["state"] for i in range(150)} == {"none"}; e.close(); assert not e.done
    e = Engine(C, SIZE); b = train(8); s = {e.feed(i / 15, [b])["state"] for i in range(450)}; e.close(); assert s == {"seen"} and not e.done, "a parked train"
    e = Engine(C, SIZE); s = {e.feed(i / 15, [("full", "train", .9, 100, 500, 400, 800)])["state"] for i in range(150)}; assert s == {"none"}, "a train away from the marked track"


def test_train_lost_before_the_line():
    e = Engine(C, SIZE); [e.feed(i / 15, [train(20 - i / 15)] if i / 15 < 14 else []) for i in range(450)]
    assert len(e.done) == 1 and e.done[0]["note"] == "lost before the line" and e.done[0]["actual_arrival_s"] == "" and e.last["state"] == "none", e.done


def test_standing_train():
    """A train that stands farther up the marked track must not hold the page on "Arrived": the next train still gets its number and its row."""
    e = Engine(C, SIZE); stand = train(24); out = []
    for i in range(int(60 * 15)):
        t = i / 15; b = train(20 - t) or (train(50 - t) if t > 27 else None); out.append(e.feed(t, [stand] + ([b] if b else [])))
    e.close(); r = [q for q in e.done if q["actual_arrival_s"] != ""]; assert len(r) == 2 and all(q["first_number_s"] != "" for q in r) and abs(r[0]["actual_arrival_s"] - 20) < .1 and abs(r[1]["actual_arrival_s"] - 50) < .1, e.done


def test_no_false_arrival():
    """Real detections of a clip with parked wagons near the line: a trail that never had a number must not end another train's countdown."""
    import replay
    c = json.loads((R / "configs/zavodskaya.json").read_text()); e = Engine(c, c.get("size", SIZE))
    for t, q in replay.load("zavodskaya", "w8a8").items(): e.feed(t, [(r["view"], "train", float(r["score"]), *(float(r[k]) for k in ("x1", "y1", "x2", "y2"))) for r in q if r["view"] != "none"], [[float(q[0][f"m{i}{j}"]) for j in range(3)] for i in range(2)])
    e.close(); assert len(e.done) == 1 and abs(e.done[0]["actual_arrival_s"] - c["arrival_t"]) < .2, e.done


def test_moved_camera_is_undone():
    """--steady: the same scene seen by a camera that has shifted by a known amount gives the same people and the same numbers."""
    a, b = Engine(C, SIZE), Engine(C, SIZE); P = lambda t: [person(1.4)]; x = drive(a, 3, extra=P, until=18); y = drive(b, 3, extra=P, until=18, M=((1.0, 0.0, 12.0), (0.0, 1.0, -7.0)), shift=(12, -7))
    d = [abs(p["likely"] - q["likely"]) for p, q in zip(x, y) if p["likely"] and q["likely"]]; assert len(d) > 20 and max(d) < .01 and all(q["people"] == 1 for q in y), d



def test_last_number_stays():
    """The number often goes away just before the line. Then the page must give the last one and its age, not start over with "Working out the seconds"."""
    d = R / "results/app/film/uk218495"; e = Engine(json.loads((R / "configs/uk218495.json").read_text()), SIZE); B, S = {}, []
    for r in csv.DictReader(open(d / "boxes.csv")): B.setdefault(float(r["t"]), []).append(r)
    for t, q in B.items(): S.append(e.feed(t, [(r["view"], r["class"], float(r["score"]), *(float(r[k]) for k in ("x1", "y1", "x2", "y2"))) for r in q if r["view"] != "none"], [[float(q[0][f"m{i}{j}"]) for j in range(3)] for i in range(2)]))
    first = next(i for i, s in enumerate(S) if s["state"] == "counting"); end = next(i for i, s in enumerate(S) if s["state"] == "arrived"); gone = [s for s in S[first:end] if s["state"] == "seen"]
    assert gone and all("before" in s and s["before"][1] < 2 for s in gone), gone

def test_zone():
    e = Engine(C, SIZE); n = lambda *p: e.feed((e.tick + 1) / 3, list(p))["people"]
    assert n(person(0)) == 1 and n(person(1.45)) == 1 and n(person(-1.45)) == 1 and n(person(1.55)) == 0 and n(person(-1.55)) == 0
    assert n(person(0), person(1), person(3)) == 2 and n(person(0, view="c640")) == 0 and n(person(0, score=.2)) == 0
    far, near = rails.marked(TRK, C); mid = lambda y: np.interp(y, TRK.y, TRK.mid)
    assert rails.in_zone(TRK, C, mid(far), far) and not rails.in_zone(TRK, C, mid(far), far - 5) and not rails.in_zone(TRK, C, mid(near), near + 1)
    z = np.array(rails.zone(TRK, C)); assert z[:, 1].min() == round(far, 2) and z[:, 1].max() == round(near, 2)


def test_gate():
    """It keeps the newest frame at or before each tick, as common.frames() does, stamped with the tick; a late frame keeps its own time."""
    for rate in (3, 25, 30000 / 1001, 30, 60):
        for fps in (3, 15):
            if fps > rate: continue
            ts = [i / rate for i in range(int(12 * rate))]; g = Gate(fps); got = [(k, t) for t in ts if (k := g(t, 1 / rate)) is not None]; want = [max(t for t in ts if t <= k / fps + 1e-9) for k in range(int(11 * fps))]
            assert [t for _, t in got][:len(want)] == want and [k for k, _ in got][:len(want)] == [k / fps for k in range(len(want))], (rate, fps)
    g = Gate(15); slow = [g(i / 3, 1 / 3) for i in range(30)]; assert slow == [i / 3 for i in range(30)], slow              # a 3 fps clip analyzed at 15
    g = Gate(3); late = [g(t, 1 / 30) for t in (0, .32, 1.1, 1.32)]; assert late == [0, 1 / 3, 1.1, 4 / 3], late


def test_site_check():
    """Rows and meters to the line from the simulated clip C1's truth file; the farthest sight is 3.7 m at 30 px and f = 2000 px, 246.7 m from the camera, which stands 30 m before the line."""
    hf = float(np.degrees(2 * np.arctan(960 / 2000))); true = [(648.69, 10), (524.71, 50), (483.14, 90), (449.8, 170), (433.1, 270)]
    t = site_check.Track(dict(C, size=SIZE, hfov_deg=hf)); err = [abs(site_check.meters(t, y) / d - 1) for y, d in true]; assert max(err) < .005, err
    assert abs(site_check.lens_from_distance(dict(C, size=SIZE), 483.14, 90) - hf) < .3
    s = site_check.site(C, SIZE, 40, 19, hf); assert abs(s["meters"] - 216.7) < 6 and abs(s["seconds"] - s["meters"] / 40 * 3.6) < .06 and s["enough"] and not s["enough_with_number"] and s["limited_by"] == "the size of the train", s
    k = site_check.site(C, SIZE, 40, 30, known=(483.14, 90)); assert abs(k["meters"] - s["meters"]) < 2 and not k["enough"], k
    short = dict(C, **{r: [p for p in C[r] if p[1] > 490] for r in ("rail_left", "rail_right")}); q = site_check.site(short, SIZE, 40, 10, hf); assert q["limited_by"] == "the end of the marked rails" and abs(q["meters"] - 70) < 1.5, q
    refused(site_check.site, C, SIZE, 0, 1, 50); refused(site_check.site, C, SIZE, 50, 1); refused(site_check.site, C, SIZE, 50, 1, known=(483, 1e6)); d = site_check.delays(); assert len(d) == 8 and site_check.LATER_S - 1 < max(d.values()) <= site_check.LATER_S, d


def test_setup():
    assert np.allclose(rails.vanishing(C["rail_left"], C["rail_right"]), C["vp"], atol=.3); rails.check(C, SIZE)
    for change in (dict(rail_left=C["rail_left"][:3]), dict(rail_left=C["rail_right"], rail_right=C["rail_left"]), dict(line_y=0), dict(line_y=200), dict(gauge_m=9)): assert refused(rails.check, dict(C, **change), SIZE).endswith("."), change


def test_wording():
    page = "".join((R / "app/page" / f).read_text() for f in ("index.html", "app.js")); shown = page + "".join((R / "app" / f).read_text() for f in ("server.py", "engine.py", "rails.py", "site_check.py", "README.md"))
    assert not re.search(r"\bsafe", shown, re.I), "the word that must not be there"
    assert "An experiment: nobody should rely on it near a track. It does not replace a lookout or a signal, and is not certified." in page
    assert not re.search(r"(src|href|url|fetch|import)[\s=(\"'`]+(https?:)?//", page), "a request to the outside"
    assert not re.search("waylandsink|autovideosink|ximagesink|glimagesink", (R / "app/source.py").read_text()), "something on the board's monitor"


if __name__ == "__main__":
    bad = 0
    for n, f in [(n, f) for n, f in list(globals().items()) if n.startswith("test_")]:
        try: f(); print("ok  ", n)
        except Exception as e: bad += 1; print("FAIL", n, type(e).__name__, str(e)[:500])
    sys.exit(bool(bad))
