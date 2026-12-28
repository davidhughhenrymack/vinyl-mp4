"""Estimate a steady dance tempo, beat phase and 4/4 phrase origin."""
from dataclasses import dataclass

import numpy as np
from scipy import signal
from scipy.ndimage import gaussian_filter1d

RATE = 200  # analysis frames/sec, independent of video FPS


@dataclass(frozen=True)
class Grid:
    bpm: float
    origin: float

    def boundaries(self, duration, bars):
        step = bars * 4 * 60 / self.bpm
        return self.origin + np.arange(max(0, int((duration-self.origin)/step)+1))*step


def features(samples, sr):
    audio = signal.resample_poly(samples, 8000, sr)
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(audio, 128), 256)[::40]
    window = np.hanning(256).astype('f')
    # Keep only subband summaries and positive spectral changes for long mixes.
    bands, flux = [], []
    prev = np.zeros(129)
    for i in range(0, len(frames), 4096):
        spec = np.log1p(5*np.abs(np.fft.rfft(frames[i:i+4096]*window)))
        delta = np.maximum(0, np.diff(spec, axis=0, prepend=prev[None]))
        flux.append(delta.sum(1)+3*delta[:, :5].sum(1))
        bands.append(np.add.reduceat(spec, [0, 5, 10, 21, 42, 84], axis=1))
        prev = spec[-1]
    return np.concatenate(flux), np.concatenate(bands)


def detect_grid(samples, sr, bars=4):
    """Return None for silence or weak periodicity instead of inventing cues."""
    if len(samples) < 3*sr:
        return None
    flux, bands = features(samples, sr)
    env = gaussian_filter1d(flux, 1.6)
    centered = env-env.mean()
    ac = signal.correlate(centered, centered, method="fft")[len(env)-1:]
    if ac[0] < 1e-7:
        return None
    ac /= ac[0]
    # Search 85–180 BPM. Reward repeated beats and their bar-length echoes.
    periods = np.arange(RATE/3, RATE*60/85, .025)
    lags = np.arange(1, min(9, int(len(env)/periods[-1])+1))
    echoes = np.interp(periods[:, None]*lags, np.arange(len(ac)), ac, right=0)
    score = np.average(echoes, axis=1, weights=1/np.sqrt(lags))
    if score.max() < .095:
        return None
    period = periods[score.argmax()]
    # Refine against long spans so rounding the initial lag cannot accumulate.
    for span in (16, 64, 256, 1024):
        count = min(span, int(.65*len(ac)/period))
        if count < 4:
            break
        center = round(count*period)
        radius = round(.16*period)
        peak = center-radius+np.argmax(ac[center-radius:center+radius+1])
        if ac[peak] > .05:
            period = peak/count
        if count < span:
            break

    phases = np.arange(round(period))
    positions = phases[:, None]+period*np.arange(int(len(env)/period))
    phase = phases[np.interp(positions, np.arange(len(env)), env).sum(1).argmax()]
    beats = np.arange(phase, len(env), period)
    idx = np.round(beats).astype(int).clip(0, len(env)-1)
    # Compare spectra on both sides of each beat. Strong changes and bass
    # accents help distinguish the downbeat from an equally loud backbeat.
    acc = np.vstack([np.zeros(bands.shape[1]), np.cumsum(bands, axis=0, dtype=float)])
    def change(width):
        w = round(width*period)
        before = acc[idx]-acc[np.maximum(0, idx-w)]
        after = acc[np.minimum(len(env), idx+w)]-acc[idx]
        novelty = np.linalg.norm((after-before)/w, axis=1)
        novelty[(idx < w) | (idx+w > len(env))] = 0
        return np.minimum(2., novelty/max(1e-6, novelty.mean()))

    bass = acc[np.minimum(len(env), idx+round(period*.25)), 0]-acc[idx, 0]
    accent = change(1)+2*bass/max(1e-6, bass.mean())
    first = np.argmax(env > env.max()*.12)
    anchor = int(np.argmin(abs(idx-first)))
    accent[anchor] += 4
    def choose(values, stride):
        return int(np.argmax([values[k::stride].mean() if k < len(values) else -1
                              for k in range(stride)]))
    down = choose(accent, 4)
    novelty = change(4) + env[idx] / max(1e-6, env[idx].mean())
    novelty[anchor] += 4
    phrase = down + 4*choose(novelty[down::4], bars)
    return Grid(60*RATE/period, beats[phrase]/RATE)
