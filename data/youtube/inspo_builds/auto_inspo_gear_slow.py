from auto_bounce2 import *
"""Inspo in-20261205-g7bb (Bounce Theory): 'Each gear is 4x slower'.

Black screen. 12 chunky pastel gears (yellow -> green -> cyan -> blue -> purple -> pink) snake down the screen in an S,
numbered 1-12 on their hubs. Gear 1 spins at 120 RPM, every next gear 4x slower, so the last one only creeps (red dot).
Live counters: 'Gear 1 turns: 41.0' and 'Gear 12 moved: 0.003519°'. Clockwork ticks from the faster gears (each its own
pitch) over a soft pulsing bed. Near the end the payoff: '1 TURN = 24 DAYS' (worked out from the knobs).

gear_slow(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 30 s).
"""
import functools

GS_HUES = (0.15, 0.85)   # yellow -> pink, going through green/cyan/blue/purple


@functools.lru_cache(maxsize=64)
def _gs_sprite(col, r, teeth, holes, label, dark):
    s = int(r * 2 + 8); S = skia.Surface(s * 2, s * 2); c = S.getCanvas(); c.clear(skia.Color(0, 0, 0, 0)); c.scale(2, 2)
    o = s / 2; path = skia.Path()
    for j in range(teeth * 2):
        rr = r if j % 2 == 0 else r * 0.9
        for q in (-0.5, 0.5):
            a = (j + q * (0.62 if j % 2 == 0 else 0.9)) * math.pi / teeth
            (path.moveTo if (j == 0 and q == -0.5) else path.lineTo)(o + rr * math.cos(a), o + rr * math.sin(a))
    path.close()
    for k in range(holes):
        a = k * TAU / holes; path.addCircle(o + r * 0.56 * math.cos(a), o + r * 0.56 * math.sin(a), r * 0.13)
    path.setFillType(skia.PathFillType.kEvenOdd)
    hi = mix(col, (255, 255, 255), 0.45); lo = mix(col, (0, 0, 0), 0.25)
    c.drawPath(path, fill_paint(col, shader=skia.GradientShader.MakeRadial((o - r * 0.3, o - r * 0.35), r * 1.5, [rgb(hi), rgb(col), rgb(lo)], [0, 0.5, 1])))
    c.drawPath(path, stroke_paint(mix(col, (0, 0, 0), 0.45), 2.2, 230))
    c.drawCircle(o, o, r * 0.74, stroke_paint(mix(col, (0, 0, 0), 0.2), 2, 120))
    c.drawCircle(o, o, r * 0.21, fill_paint(mix(col, (255, 255, 255), 0.7)))
    c.drawCircle(o, o, r * 0.21, stroke_paint(mix(col, (0, 0, 0), 0.5), 2))
    if label:
        f = E._font(int(r * 0.24)); w = f.measureText(label)
        c.drawString(label, o - w / 2, o + r * 0.085, f, fill_paint(dark))
    return S.makeImageSnapshot()


def _gs_path(shape, n, step, rng):
    """Centres of n gears along a snake shape, consecutive ones `step` apart."""
    flip = shape.endswith("_flip"); shape = shape.replace("_flip", "")
    if shape == "s":
        ctrl = [(-330, -380), (-80, -440), (200, -360), (310, -170), (150, -10), (-130, 30), (-310, 200), (-200, 380), (60, 430), (300, 380)]
    elif shape == "zig":
        ctrl = [(-320, -420), (320, -420), (330, -300), (-320, -150), (-330, 0), (320, 120), (330, 250), (-320, 400)]
    else:  # spiral-in
        ctrl = [(-330, 400), (-360, -100), (-200, -420), (220, -420), (360, -60), (260, 300), (-60, 320), (-160, 60), (0, -140), (130, 0)]
    P = np.array(ctrl, float); dense = []
    if flip: P[:, 0] *= -1
    for a, b, c_, d in zip(np.r_[[P[0]], P[:-2]], P[:-1], P[1:], np.r_[P[2:], [P[-1]]]):
        for u in np.linspace(0, 1, 40, endpoint=False):     # Catmull-Rom
            dense.append(0.5 * ((2 * b) + (-a + c_) * u + (2 * a - 5 * b + 4 * c_ - d) * u * u + (-a + 3 * b - 3 * c_ + d) * u ** 3))
    dense.append(P[-1]); dense = np.array(dense)
    seg = np.r_[0, np.cumsum(np.hypot(*np.diff(dense, axis=0).T))]
    tot = seg[-1]; L = step * (n - 1); sc = L / tot if tot > L * 1.0 else L / tot
    out = []
    for k in range(n):
        s = k * step / sc; i = min(np.searchsorted(seg, s), len(seg) - 1); out.append(dense[i] * sc)
    out = np.array(out)
    # relax so neighbours are exactly `step` apart and non-neighbours don't overlap too much
    for _ in range(200):
        for k in range(1, n):
            d = out[k] - out[k - 1]; dl = np.linalg.norm(d) + 1e-9; out[k] = out[k - 1] + d / dl * step
        for i in range(n):
            for j in range(i + 2, n):
                d = out[j] - out[i]; dl = np.linalg.norm(d) + 1e-9
                if dl < step * 1.12: out[j] += d / dl * (step * 1.12 - dl) * 0.5; out[i] -= d / dl * (step * 1.12 - dl) * 0.5
    return out - (out.min(0) + out.max(0)) / 2


def _gs_human(sec):
    for lim, div, name in ((120, 1, "SECONDS"), (7200, 60, "MINUTES"), (172800, 3600, "HOURS"), (86400 * 120, 86400, "DAYS"),
                           (86400 * 365 * 3, 86400 * 30.44, "MONTHS"), (1e99, 86400 * 365.25, "YEARS")):
        if sec < lim:
            v = sec / div; return f"{v:,.0f} {name}" if v >= 10 else f"{v:.1f} {name}".replace(".0 ", " ")
    return ""


def gear_slow(path, seed=1, text=True, dry=False, n=12, ratio=4, rpm=120, r=None, shape=None, hue0=None, secs=31.0, reveal_at=None,
              l1=None, l2=None):
    rng = np.random.default_rng(seed)
    shape = shape or ["s", "s_flip", "spiral", "spiral_flip"][int(rng.integers(4))]
    hue0 = GS_HUES[0] + rng.uniform(-0.05, 0.05) if hue0 is None else hue0
    r = r or (118.0 if n <= 12 else 100.0); step = r * 1.74
    C = _gs_path(shape, n, step, rng); fit = min(1.0, 980 / (np.ptp(C[:, 0]) + 2 * r), 900 / (np.ptp(C[:, 1]) + 2 * r))
    C = C * fit + np.array([W / 2, 760.0]); r *= fit
    cols = [tuple(int(v) for v in hsv(hue0 + (GS_HUES[1] - GS_HUES[0]) * k / (n - 1) * 0.92, 0.42, 1.0)) for k in range(n)]
    om1 = rpm / 60.0 * TAU; ph = rng.uniform(0, TAU, n)
    T_last = 60.0 / rpm * ratio ** (n - 1)
    l1 = l1 or f"Each gear is {ratio}x slower"; l2 = l2 or f"Gear 1: {rpm} RPM  -  Gear {n}: ?"
    reveal = f"1 TURN = {_gs_human(T_last)}"
    total = secs if not PREV else min(secs, PREV); reveal_at = reveal_at or secs - 5.0
    A = Audio(); V = Writer(path, dry); fr = Frame(); nf = int(total * FPS)
    for k in range(0, 10): A.tone(k * secs / 10, E.midi([45, 45, 48, 43, 45, 45, 48, 50, 45, 45][k]), 0.07, secs / 10 + 0.4, "pad")
    teeth = 30
    for g in range(1, 5):                       # clockwork: a tick each time a tooth of gears 2..5 passes
        rate = rpm / 60.0 / ratio ** g * teeth
        if rate < 0.12: break
        dt = 1.0 / rate; t_ = rng.uniform(0, dt); base = [2400, 1500, 900, 520][g - 1]
        if rate > 40: dt *= math.ceil(rate / 40)
        while t_ < secs - 0.5:
            A.tone(t_, base * (1 - 0.05 * t_ / secs), 0.10 + 0.04 * g, 0.05, "tick" if g < 3 else "clack"); t_ += dt
    for k in range(int(secs * rpm / 60.0 * 2)): A.tone(k / (rpm / 60.0 * 2) + 0.01, 3200, 0.035, 0.03, "tick")
    A.tone(reveal_at, 0, 0.35, 1.0, "thud"); A.chord(reveal_at + 0.05, 57, 0.18)
    for f in range(nf):
        t = f / FPS
        if dry: V.write(None); continue
        c = fr.c; fr.clear((0, 0, 0), (26, 20, 10))
        for k in range(n):
            ang = (-1) ** k * om1 / ratio ** k * t + ph[k]
            img = _gs_sprite(cols[k], r, teeth, 6, str(k + 1), (70, 70, 90))
            c.drawCircle(C[k][0] + 6, C[k][1] + 10, r * 0.95, fill_paint((0, 0, 0), 120, blur=12))
            c.save(); c.translate(*C[k]); c.rotate(math.degrees(ang)); s = img.width() / 4
            c.drawImageRect(img, skia.Rect(-s, -s, s, s), skia.SamplingOptions(skia.FilterMode.kLinear)); c.restore()
        a_last = (-1) ** (n - 1) * om1 / ratio ** (n - 1) * t + ph[n - 1] - 0.6
        mx, my = C[n - 1][0] + r * 0.56 * math.cos(a_last), C[n - 1][1] + r * 0.56 * math.sin(a_last)
        c.drawCircle(mx, my, r * 0.1, fill_paint((230, 40, 50)))
        if text:
            draw_text(c, l1, W / 2, 170, 76, WHITE); draw_text(c, l2, W / 2, 235, 40, GREY, stroke=4)
            turns = rpm / 60.0 * t; moved = 360.0 * t / T_last
            draw_text(c, f"Gear 1 turns: {turns:.1f}", W / 2, 1300, 54, WHITE)
            draw_text(c, f"Gear {n} moved: {moved:.6f}°", W / 2, 1362, 50, (255, 105, 120))
            if t >= reveal_at:
                u = min(1.0, (t - reveal_at) / 0.25); s_ = 1 + 0.25 * (1 - u)
                c.save(); c.translate(W / 2, 1462); c.scale(s_, s_); draw_text(c, reveal, 0, 0, 92, YELLOW, a=int(255 * u)); c.restore()
        V.write(fr)
    return V.close(A)


TEMPLATES = {"gear_slow": {"fn": gear_slow, "fit": None, "inspo": "in-20261205-g7bb", "engine": "engine2",
                           "desc": "12 pastel numbered gears snake down the screen, each N x slower than the last; live 'Gear 1 turns' / 'Gear 12 moved: 0.000xx°' counters, layered clockwork ticks, payoff '1 TURN = 24 DAYS' (computed).",
                           "knobs": ["n (gears)", "ratio", "rpm", "shape (s/zig/spiral)", "hue0", "r", "secs", "reveal_at", "l1", "l2"],
                           "title": "Each gear is 4x slower… how long for gear 12 to turn once? ⚙️ #shorts #satisfying"}}
