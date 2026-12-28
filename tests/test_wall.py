import numpy as np
import pytest
from vinyl_mp4.beats import detect_grid
from PIL import Image
from vinyl_mp4.wall import kick_envelope, schedule


def test_wall_timing():
    boundaries = np.arange(0., 80., 8.)
    cues = list(schedule(boundaries, 16/9, "test"))
    assert cues == list(schedule(boundaries, 16/9, "test"))
    assert [(c.start, c.end) for c in cues] == [(8, 16), (24, 32), (40, 48), (56, 64)]


@pytest.mark.parametrize("bpm", [100, 120, 128, 138, 160, 175])
def test_phrase_detection_through_break(bpm):
    audio = np.zeros(8000*42)
    for i, t in enumerate(np.arange(.18, 42, 60/bpm)):
        if not 10 < t < 15:
            audio[int(t*8000)] = 1 if i%16 == 0 else .45 if i%4 == 0 else .17
    grid = detect_grid(audio, 8000)
    assert abs(grid.bpm-bpm) < .1
    np.testing.assert_allclose(grid.boundaries(42, 4), np.arange(.18, 42, 960/bpm), atol=.025)


def test_silence():
    assert detect_grid(np.zeros(80000), 8000) is None


def test_wall_assets():
    cues = list(schedule(np.arange(60)*8., 16/9, "test"))[:24]
    assert len({c.path for c in cues}) == 24
    for cue in cues:
        x, y, w, h = cue.rect
        assert 0 <= x < x+w <= 1 and 0 <= y < y+h <= 1
        with Image.open(cue.path) as im:
            assert im.n_frames > 1
            im.seek(im.n_frames-1)
            im.load()


def test_kick_release():
    low = np.zeros(60)
    low[4:20] = .7
    low[31:40] = .6
    hits, pulse = kick_envelope(low, 30)
    assert len(hits) == 2
    assert pulse[4] > pulse[7] > pulse[15] > pulse[23] == 0
