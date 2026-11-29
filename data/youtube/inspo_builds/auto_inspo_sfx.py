from auto_bounce2 import *
"""auto_inspo_sfx: designed sound effects for Engine 2 templates (2026-11-29).

engine2's Audio synth kinds are quick sketches. These are built like real foley/UI sounds: filtered noise with moving
band-pass (whooshes, slides, hiss), modal synthesis (wood, metal, plastic, bells with inharmonic partials), pitch-enveloped
kicks and thumps, motor hum + gear-tooth buzz, relay chatter, electric crackle, water. Each helper returns a float32 array
at E.SR; put it in a mix with  A.clip(t, x, E.SR, vol)  (or the shortcut _put(A, t, x, vol)).

Every name starts with "_" so the template catalog never mistakes a helper for a format.
"""
import functools

SR = E.SR


def _put(A, t, x, v=1.0):
    A.clip(t, x, SR, v)


def _tt(d): return np.arange(int(max(d, 0.001) * SR)) / SR


def _env(d, a=0.004, r=None, curve=6.0):
    """Attack a s, then exponential decay to silence over d (curve = how fast)."""
    t = _tt(d); e = np.minimum(1.0, t / max(a, 1e-4)) * np.exp(-t * curve / max(d, 1e-3))
    if r: e *= np.clip((d - t) / r, 0, 1)
    return e


def _noise(n, seed=0): return np.random.default_rng(seed).standard_normal(n).astype(np.float32)


def _bandnoise(d, f0, f1=None, q=0.35, seed=0, shape=None):
    """Noise through a band-pass whose centre glides f0 -> f1 (STFT masking, smooth). q = relative bandwidth."""
    f1 = f0 if f1 is None else f1; n = int(d * SR); N = 1024; hop = 256
    x = _noise(n + N, seed); out = np.zeros(n + N, np.float32); win = np.hanning(N).astype(np.float32)
    fr = np.fft.rfftfreq(N, 1 / SR); norm = np.zeros(n + N, np.float32)
    for i in range(0, n, hop):
        u = i / max(n, 1); fc = f0 * (f1 / f0) ** (shape(u) if shape else u)
        m = np.exp(-0.5 * (np.log(np.maximum(fr, 1) / fc) / q) ** 2)
        S = np.fft.rfft(x[i:i + N] * win) * m
        out[i:i + N] += np.fft.irfft(S, N).astype(np.float32) * win; norm[i:i + N] += win ** 2
    y = out[:n] / np.maximum(norm[:n], 1e-3)
    return y / (np.abs(y).max() + 1e-9)


@functools.lru_cache(maxsize=256)
def _whoosh(d=0.35, f0=500.0, f1=2600.0, q=0.45, seed=0):
    """Air whoosh: swelling band-passed noise whose pitch sweeps (cup swap, swing, fly-by)."""
    t = _tt(d); x = _bandnoise(d, f0, f1, q, seed, shape=lambda u: math.sin(u * math.pi / 2))
    e = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 1.6 * (0.6 + 0.4 * (t / d))
    return (x * e).astype(np.float32)


@functools.lru_cache(maxsize=128)
def _slide(d=0.3, f=1800.0, seed=0):
    """Plastic/felt slide: soft 'shhk' (cup sliding on a table)."""
    t = _tt(d); x = _bandnoise(d, f * 0.7, f, 0.6, seed)
    e = np.minimum(1, t / 0.03) * np.clip((d - t) / (d * 0.5), 0, 1) * (0.7 + 0.3 * np.sin(TAU * 23 * t))
    return (x * e * 0.8).astype(np.float32)


@functools.lru_cache(maxsize=64)
def _kick(f0=150.0, f1=50.0, d=0.38, click=0.1):
    """Soft electronic kick: sine with a fast pitch drop + a tiny click."""
    t = _tt(d); f = f1 + (f0 - f1) * np.exp(-t * 28); ph = np.cumsum(f) / SR
    x = np.sin(TAU * ph) * np.exp(-t * 7.5) * np.minimum(1, t / 0.002)
    x += click * _noise(len(t), 3) * np.exp(-t * 400)
    return x.astype(np.float32)


@functools.lru_cache(maxsize=64)
def _boom(f=108.0, d=0.9):
    """Deep sub swell under a swap (split-screen cups): sine + 2nd harmonic, soft attack."""
    t = _tt(d); e = np.minimum(1, t / 0.03) * np.exp(-t * 4.5)
    return ((np.sin(TAU * f * t) + 0.25 * np.sin(TAU * 2 * f * t)) * e).astype(np.float32)


@functools.lru_cache(maxsize=64)
def _thump(f=95.0, d=0.22):
    """Soft landing thump (cup set down, block placed)."""
    t = _tt(d); ph = np.cumsum(f * (1 + 1.2 * np.exp(-t * 40))) / SR
    x = np.sin(TAU * ph) * np.exp(-t * 22) + 0.35 * _bandnoise(d, 400, 250, 0.7, 5) * np.exp(-t * 60)
    return x.astype(np.float32)


@functools.lru_cache(maxsize=64)
def _modal(f, partials=(1.0, 2.76, 5.4, 8.93), decays=(9, 16, 28, 45), amps=(1, 0.5, 0.25, 0.12), d=0.6, noise=0.2, seed=1):
    """Modal hit: inharmonic partials with their own decays + a short noise strike."""
    t = _tt(d); x = np.zeros(len(t))
    for p, k, a in zip(partials, decays, amps): x += a * np.sin(TAU * f * p * t + p) * np.exp(-t * k)
    x *= np.minimum(1, t / 0.0015)
    if noise:
        nz = _bandnoise(0.04, f * 2.5, f * 2.5, 0.9, seed); m = min(len(nz), len(x))
        x[:m] += noise * nz[:m] * np.exp(-_tt(0.04)[:m] * 90)
    return x.astype(np.float32)


def _wood(f=520.0, d=0.18): return _modal(f, (1.0, 2.57, 4.21), (38, 60, 90), (1, 0.45, 0.2), d, 0.35, 2)
def _plastic(f=900.0, d=0.12): return _modal(f, (1.0, 1.9, 3.3), (55, 80, 120), (1, 0.5, 0.25), d, 0.5, 4)
def _metal(f=640.0, d=0.9): return _modal(f, (1.0, 2.41, 3.87, 5.62, 7.91), (5, 7, 11, 16, 24), (1, 0.6, 0.4, 0.25, 0.15), d, 0.3, 6)
def _clunk(f=130.0, d=0.35): return _modal(f, (1.0, 1.7, 2.9, 4.6), (18, 26, 40, 60), (1, 0.7, 0.4, 0.2), d, 0.6, 7)
def _click(f=3200.0, d=0.04): return _modal(f, (1.0, 1.6, 2.3), (180, 240, 320), (1, 0.5, 0.3), d, 0.6, 8)


@functools.lru_cache(maxsize=64)
def _tick(f=1500.0, d=0.07, tock=False):
    """Clock tick: wooden click + short resonant ping (tock = lower, rounder)."""
    t = _tt(d); f_ = f * (0.72 if tock else 1.0)
    x = (np.sin(TAU * f_ * t) + 0.4 * np.sin(TAU * f_ * 2.3 * t)) * np.exp(-t * 85)
    nz = _bandnoise(0.02, f_ * 2, f_ * 2, 0.8, 9); x[:len(nz)] += 0.6 * nz * np.exp(-_tt(0.02) * 300)
    return x.astype(np.float32)


@functools.lru_cache(maxsize=64)
def _beep(f=880.0, d=0.16, soft=True):
    """Clean UI beep (no click): sine + a little 2nd/3rd harmonic, smooth edges."""
    t = _tt(d); e = np.minimum(1, t / 0.008) * np.clip((d - t) / 0.03, 0, 1)
    x = np.sin(TAU * f * t) + (0.18 if soft else 0.4) * np.sin(TAU * 2 * f * t) + (0.06 if soft else 0.2) * np.sin(TAU * 3 * f * t)
    return (x * e).astype(np.float32)


@functools.lru_cache(maxsize=64)
def _bell(f=1046.5, d=2.4, bright=1.0):
    """Glassy bell / ding: inharmonic partials, the high ones die first, slight shimmer."""
    t = _tt(d); x = np.zeros(len(t))
    for p, k, a in ((1.0, 1.6, 1.0), (2.0, 2.6, 0.45 * bright), (2.76, 3.8, 0.35 * bright), (4.07, 6, 0.22 * bright), (5.4, 9, 0.12 * bright), (0.5, 1.2, 0.18)):
        x += a * np.sin(TAU * f * p * t * (1 + 0.0008 * np.sin(TAU * 5 * t))) * np.exp(-t * k / d * 2.4)
    return (x * np.minimum(1, t / 0.002)).astype(np.float32)


def _chime(A, t, root=72, v=0.3, notes=(0, 4, 7, 12), gap=0.07, d=2.2):
    """Arpeggiated bell chord (success / reveal)."""
    for k, iv in enumerate(notes): _put(A, t + k * gap, _bell(round(E.midi(root + iv), 2), d), v * (1 - 0.08 * k))


@functools.lru_cache(maxsize=32)
def _sparkle(d=0.9, f0=2400.0, seed=0):
    """Rising glittery shimmer (reveal ring, magic moment)."""
    rng = np.random.default_rng(seed); x = np.zeros(int(d * SR), np.float32)
    for k in range(14):
        t0 = d * 0.7 * k / 14; f = f0 * 2 ** (k / 14 * 1.2 + rng.uniform(-0.05, 0.05)); b = _bell(round(f, 1), 0.35, 0.5)
        i = int(t0 * SR); m = min(len(b), len(x) - i); x[i:i + m] += b[:m] * 0.35 * (1 - k / 20)
    return x


# ---------------------------------------------------------------- machines
@functools.lru_cache(maxsize=32)
def _motor(d=2.0, f=110.0, load=0.5, seed=0):
    """Electric motor hum: fundamental + harmonics, slight wobble, brush noise, soft start/stop."""
    t = _tt(d); wob = 1 + 0.01 * np.sin(TAU * 3.1 * t)
    x = sum(a * np.sin(TAU * f * h * wob * t) for h, a in ((1, 1.0), (2, 0.5), (3, 0.3), (5, 0.12)))
    x = x + load * 0.5 * _bandnoise(d, 3000, 3000, 0.7, seed)
    e = np.minimum(1, t / 0.12) * np.clip((d - t) / 0.12, 0, 1)
    return (x * e * 0.5).astype(np.float32)


@functools.lru_cache(maxsize=32)
def _servo(d=1.2, f0=380.0, f1=620.0, teeth=55.0, seed=0):
    """Small geared motor whir: rising whine + gear-tooth buzz (sawtooth AM at the tooth rate)."""
    t = _tt(d); u = np.clip(t / d, 0, 1); f = f0 + (f1 - f0) * np.sin(u * math.pi / 2); ph = np.cumsum(f) / SR
    whine = np.sin(TAU * ph) + 0.3 * np.sin(TAU * 2 * ph)
    tooth = ((np.cumsum(teeth * f / f0) / SR) % 1.0); buzz = (1 - tooth) ** 3
    x = whine * (0.55 + 0.45 * buzz) + 0.4 * _bandnoise(d, 2500, 3500, 0.6, seed) * buzz
    e = np.minimum(1, t / 0.05) * np.clip((d - t) / 0.08, 0, 1)
    return (x * e * 0.5).astype(np.float32)


@functools.lru_cache(maxsize=16)
def _chatter(d=1.2, rate=16.0, f=2800.0, seed=0):
    """Relay / contact chatter: irregular train of tiny metal clicks."""
    rng = np.random.default_rng(seed); x = np.zeros(int(d * SR), np.float32); t = 0.0
    while t < d - 0.05:
        c = _click(round(f * rng.uniform(0.8, 1.25), 0)); i = int(t * SR); m = min(len(c), len(x) - i)
        x[i:i + m] += c[:m] * rng.uniform(0.4, 1.0); t += rng.exponential(1 / rate)
    return x


@functools.lru_cache(maxsize=16)
def _zap(d=0.8, seed=0):
    """Electric arc: crackle impulses + 120 Hz buzz + bright hiss, flickering."""
    rng = np.random.default_rng(seed); t = _tt(d); n = len(t)
    crack = np.zeros(n, np.float32); idx = rng.integers(0, n, int(d * 900)); crack[idx] = rng.uniform(-1, 1, len(idx))
    crack = np.convolve(crack, np.exp(-np.arange(40) / 6), "same")
    buzz = np.sign(np.sin(TAU * 120 * t)) * 0.25 + np.sin(TAU * 240 * t) * 0.2
    hiss = _bandnoise(d, 6000, 7000, 0.5, seed)
    fl = (rng.random(int(d * 40) + 2) > 0.35).astype(float); fl = np.repeat(fl, int(SR / 40) + 1)[:n]
    e = np.minimum(1, t / 0.005) * np.clip((d - t) / 0.1, 0, 1)
    return ((crack * 0.9 + buzz * 0.5 + hiss * 0.5) * fl * e).astype(np.float32)


@functools.lru_cache(maxsize=16)
def _datatone(d=1.5, f=4000.0):
    """Steady data / verification tone with soft digital stutter."""
    t = _tt(d); g = 0.7 + 0.3 * (np.sin(TAU * 11 * t) > 0)
    e = np.minimum(1, t / 0.03) * np.clip((d - t) / 0.08, 0, 1)
    return ((np.sin(TAU * f * t) + 0.2 * np.sin(TAU * f * 1.5 * t)) * g * e).astype(np.float32)


@functools.lru_cache(maxsize=16)
def _hum(d=10.0, f=220.0):
    """Quiet electrical room tone (machine interior): 220 Hz family + air."""
    t = _tt(d); x = np.sin(TAU * f * t) + 0.5 * np.sin(TAU * f / 2 * t) + 0.25 * np.sin(TAU * f * 2 * t)
    x = x * 0.5 + 0.08 * _bandnoise(d, 500, 500, 0.6, 11)
    return (x * np.minimum(1, t / 0.5) * np.clip((d - t) / 0.5, 0, 1)).astype(np.float32)


@functools.lru_cache(maxsize=16)
def _water(d=2.0, f=900.0, seed=0, swirl=0.0):
    """Running / rushing water: wide noise + random bubble blips; swirl > 0 adds a falling gurgle."""
    rng = np.random.default_rng(seed); t = _tt(d); x = _bandnoise(d, f, f * (0.6 if swirl else 1.0), 1.0, seed) * 0.6
    for _ in range(int(d * 26)):
        t0 = rng.uniform(0, d - 0.06); fb = rng.uniform(500, 1600) * (1 - swirl * t0 / d * 0.5); m = int(0.05 * SR); tb = np.arange(m) / SR
        b = np.sin(TAU * np.cumsum(fb * (1 + 3 * tb / 0.05)) / SR) * np.exp(-tb * 70); i = int(t0 * SR); x[i:i + m] += b[:len(x) - i] * 0.3
    e = np.minimum(1, t / 0.15) * np.clip((d - t) / 0.3, 0, 1)
    return (x * e).astype(np.float32)


@functools.lru_cache(maxsize=16)
def _hiss(d=0.6, f=5000.0, seed=0):
    """Air/steam hiss (valve, spray)."""
    t = _tt(d); return (_bandnoise(d, f, f, 0.9, seed) * np.minimum(1, t / 0.02) * np.clip((d - t) / (d * 0.6), 0, 1)).astype(np.float32)


@functools.lru_cache(maxsize=16)
def _ratchet(d=0.8, rate=40.0, f=2200.0, seed=0, accel=0.0):
    """Zipper / ratchet: regular tiny plastic-metal clicks (rate per second, optional acceleration)."""
    rng = np.random.default_rng(seed); x = np.zeros(int(d * SR), np.float32); t = 0.0
    while t < d - 0.03:
        c = _click(round(f * rng.uniform(0.9, 1.1), 0), 0.025); i = int(t * SR); m = min(len(c), len(x) - i)
        x[i:i + m] += c[:m] * rng.uniform(0.6, 1.0); t += 1 / (rate * (1 + accel * t / d))
    return x


@functools.lru_cache(maxsize=16)
def _pop(f=180.0, d=0.25, seed=0):
    """Combustion pop / small explosion: noise burst + low pitch drop."""
    t = _tt(d); ph = np.cumsum(f * (1 + 2 * np.exp(-t * 30))) / SR
    x = np.sin(TAU * ph) * np.exp(-t * 18) + 0.8 * _bandnoise(d, 1500, 400, 1.0, seed) * np.exp(-t * 25)
    return x.astype(np.float32)


@functools.lru_cache(maxsize=16)
def _spring(f=320.0, d=0.5):
    """Metal spring twang (boing with a wobble)."""
    t = _tt(d); ph = np.cumsum(f * (1 + 0.5 * np.exp(-t * 12)) * (1 + 0.03 * np.sin(TAU * 26 * t))) / SR
    return ((np.sin(TAU * ph) + 0.3 * np.sin(TAU * 2.1 * ph)) * np.exp(-t * 7) * np.minimum(1, t / 0.002)).astype(np.float32)


@functools.lru_cache(maxsize=8)
def _beat_bed(d=20.0, bpm=120.0, f=55.0, v_hat=0.08):
    """Light driving pulse (kick on every beat, airy off-beat hat) for shuffle/tension sections."""
    x = np.zeros(int(d * SR), np.float32); k = _kick(150.0, f, 0.34, 0.15); hat = _hiss(0.05, 8000.0, 2) * 0.6; sp = 60 / bpm; t = 0.0
    while t < d - 0.05:
        i = int(t * SR); m = min(len(k), len(x) - i); x[i:i + m] += k[:m]
        j = int((t + sp / 2) * SR); mh = min(len(hat), len(x) - j)
        if mh > 0: x[j:j + mh] += hat[:mh] * v_hat / 0.08 * 0.5
        t += sp
    return x
