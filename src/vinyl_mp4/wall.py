"""Beat-driven DSNK Wall stickers, scheduled on the audio timeline."""
from dataclasses import dataclass
from pathlib import Path
from random import Random

import numpy as np
from PIL import Image
from scipy.signal import find_peaks


@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    path: Path
    rect: tuple[float, float, float, float]


def kick_envelope(low, fps):
    # Measure short rises above the preceding bass, ignoring sustained notes.
    lag = max(1, round(.075 * fps))
    rise = low - np.pad(low, (lag, 0))[:len(low)]
    strength = np.clip(rise / max(.08, np.percentile(rise, 98)), 0, 1)
    hits, _ = find_peaks(strength, height=.32, distance=max(1, .24 * fps))
    pulse = np.zeros_like(low)
    decay = np.exp(-np.arange(max(1, round(.45 * fps))) / (.115 * fps))
    for i in hits:
        tail = pulse[i:i+len(decay)]
        np.maximum(tail, strength[i] * decay[:len(tail)], out=tail)
    return hits / fps, pulse


def schedule(boundaries, aspect, seed):
    paths = sorted(Path(__file__).with_name("gifs").glob("*.gif"))
    rng = Random(seed)
    pool = []
    for start, end in zip(boundaries[1::2], boundaries[2::2]):
        if not pool:
            if not paths:
                return
            pool = paths.copy()
            rng.shuffle(pool)
        path = pool.pop(0)
        with Image.open(path) as im:
            ratio = im.width / im.height / aspect
        # Allow a little overlap with the foreground disc on wide shots.
        h = min(rng.uniform(.22, .42), (.30 if aspect > 1.4 else .45) / ratio)
        w = h * ratio
        x = rng.uniform(.02, max(.02, .295-w))
        if rng.random() < .5:
            x = 1.-w-x
        yield Cue(start, end, path, (x, rng.uniform(.02, .98-h), w, h))


class Wall:
    """Decode only the active clip, observing each frame's GIF delay."""
    def __init__(self, low, fps, aspect, seed, offset, boundaries):
        self.fps, self.offset = fps, offset
        _, self.pulse = kick_envelope(low, fps)
        self.cues = list(schedule(boundaries, aspect, seed))
        self.active = self.image = self.texture = None

    def release(self):
        if self.image is not None:
            self.image.close()
            self.texture.release()
            self.active = self.image = self.texture = None

    def update(self, ctx, program, time):
        t = time
        index = max(0, min(len(self.pulse)-1, round((t-self.offset)*self.fps)))
        program["u_kick"].value = float(self.pulse[index])
        program["u_sticker"].value = 3  # Bound tape texture while the sticker is idle.
        program["u_opacity"].value = 0.
        cue = next((c for c in self.cues if c.start <= t < c.end), None)
        if cue != self.active:
            self.release()
            if cue:
                self.image = Image.open(cue.path)
                self.texture = ctx.texture(self.image.size, 4)
                self.texture.repeat_x = self.texture.repeat_y = False
                self.active = cue
                self.next_frame = self.previous = cue.start
        if not cue:
            return
        if t < self.previous:
            self.image.seek(0)
            self.next_frame = cue.start
        self.previous = t
        if t >= self.next_frame:
            while t >= self.next_frame:
                if self.next_frame > cue.start:
                    try:
                        self.image.seek(self.image.tell()+1)
                    except EOFError:
                        self.image.seek(0)
                self.next_frame += max(20, self.image.info.get("duration") or 100)/1000
            self.texture.write(self.image.convert("RGBA").tobytes())
        self.texture.use(location=4)
        program["u_sticker"].value = 4
        # Cut on the downbeat; keep the wall flicker inside the phrase.
        program["u_rect"].value = cue.rect
        program["u_opacity"].value = float(.92*(.35 if int(t*18)%17 == 0 else 1.))
