"""Which frames are analyzed. Its own file, so it can be tested without GStreamer."""
import math


class Gate:
    """Which frames are analyzed. Tick k is at k/fps; the frame that is on screen at that time is kept and stamped with it, as in the tests.
    If frames went missing the next one is taken, with its own time."""

    def __init__(self, fps): self.fps, self.last = fps, -1

    def __call__(self, t, dur):
        k = math.floor((t + dur - 1e-6) * self.fps - 1e-9)
        if k <= self.last: return None
        first = max(self.last + 1, math.ceil((t - 1e-6) * self.fps - 1e-9)); self.last = k; tick = min(first, k) / self.fps       # a clip slower than fps: one frame covers several ticks, and the first counts
        return t if t > tick + 1e-3 else tick                       # exactly k/3: the forecast's 8 s window ends on a frame, and a nanosecond moves it in or out
