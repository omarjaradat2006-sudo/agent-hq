from auto_bounce2 import *
"""Inspo in-20261219-04fc (Bounce Theory): 'MATH IN TUNE' Fourier epicycles tracing a goat.

Black screen. A faint grey goat silhouette is the target. Two chains of rotating circles (cyan chain on top drives x,
green chain on the left drives y) with dashed guide lines meet at a glowing yellow pen that draws the outline.
N = 1, 3, 7, 15, 31, 63, 127, 255 harmonics: each round the outline hugs the goat closer and the error % drops
(computed for real from the Fourier series). A siren-like synth sweep follows the pen; chime per round. At N = 255 the
outline fills with an orange-yellow gradient, grows to the centre and the x(t)/y(t) formula appears.

fourier_goat(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 26 s).
knobs: shape ("goat" | "fish" | "heart" | "star" | "bird"), steps (list of N), per (seconds per round), hue (0..1 shift of
chain colours), l1 (top-left label), wobble (random shape jitter, 0..0.04).
"""

_GOAT = [(6, 46), (10, 50), (16, 56), (20, 60), (21, 67), (27, 73), (35, 74), (42, 70), (36, 70), (30, 67), (27, 62), (31, 60),
         (36, 58), (42, 54), (50, 52), (60, 50), (72, 50), (82, 52), (88, 55), (93, 60), (92, 55), (89, 48), (87, 40), (86, 33),
         (84, 25), (86, 14), (88, 2), (81, 2), (80, 13), (77, 25), (74, 32), (66, 31), (56, 32), (49, 32), (47, 24), (47, 13),
         (48, 2), (40, 2), (40, 13), (39, 25), (37, 34), (32, 38), (28, 38), (25, 34), (21, 39), (14, 42)]
_FISH = [(2, 40), (10, 54), (26, 64), (44, 68), (62, 62), (76, 50), (84, 56), (96, 70), (92, 46), (96, 24), (84, 36), (74, 28),
         (60, 14), (42, 10), (24, 16), (10, 28), (36, 40), (22, 44), (10, 42)]
_BIRD = [(4, 44), (12, 48), (20, 56), (28, 64), (34, 74), (40, 62), (46, 56), (60, 70), (78, 76), (96, 72), (80, 60), (70, 48),
         (80, 34), (92, 28), (70, 26), (56, 22), (46, 12), (38, 20), (32, 30), (22, 38), (10, 40)]


def _smooth(x): x = min(max(float(x), 0.0), 1.0); return x * x * (3 - 2 * x)


def _catmull(pts, per=24):
    P = np.array(pts, float); n = len(P); out = []
    for i in range(n):
        p0, p1, p2, p3 = P[(i - 1) % n], P[i], P[(i + 1) % n], P[(i + 2) % n]
        for u in np.linspace(0, 1, per, endpoint=False):
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3))
    return np.array(out)


def _shape_pts(name, rng, wob):
    if name == "heart":
        t = np.linspace(0, TAU, 600, endpoint=False)
        x = 16 * np.sin(t) ** 3; y = 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)
        P = np.c_[x * 2.6 + 50, y * 2.6 + 38]
    elif name == "star":
        t = np.linspace(0, TAU, 10, endpoint=False) + math.pi / 2
        rr = np.where(np.arange(10) % 2 == 0, 46, 20)
        P = _catmull(np.c_[50 + rr * np.cos(t), 38 + rr * np.sin(t)], 40)
    elif name == "fish": P = _catmull(_FISH)
    elif name == "bird": P = _catmull(_BIRD)
    else: P = _catmull(_GOAT)
    P = np.array(P, float)
    P[:, 1] = -P[:, 1]                                   # y up -> screen coordinates later
    # resample by arc length
    seg = np.hypot(*np.diff(np.vstack([P, P[:1]]), axis=0).T); s = np.r_[0, np.cumsum(seg)]
    M = 2048; u = np.linspace(0, s[-1], M, endpoint=False)
    Pc = np.vstack([P, P[:1]])
    X = np.interp(u, s, Pc[:, 0]); Y = np.interp(u, s, Pc[:, 1])
    if wob > 0:                                          # low-order wobble so every day's outline differs a little
        t = np.linspace(0, TAU, M, endpoint=False)
        for k in (2, 3, 5):
            X = X + wob * 100 * rng.normal() / k * np.sin(k * t + rng.uniform(0, TAU)); Y = Y + wob * 100 * rng.normal() / k * np.cos(k * t + rng.uniform(0, TAU))
    X -= (X.min() + X.max()) / 2; Y -= (Y.min() + Y.max()) / 2
    sc = 100.0 / max(np.ptp(X), np.ptp(Y) * 1.3)
    return X * sc, Y * sc


def _series(X, Y, N):
    """x(t) = a0 + sum a_k cos(kt - phi_k), same for y. Returns coefficient arrays truncated to N harmonics."""
    out = []
    for V in (X, Y):
        F = np.fft.rfft(V) / len(V); a0 = F[0].real
        a = 2 * np.abs(F[1:N + 1]); ph = -np.angle(F[1:N + 1])        # cos(kt - ph)
        out.append((a0, a, ph))
    return out


def _eval(co, N, t):
    (ax0, ax, px), (ay0, ay, py) = co
    k = np.arange(1, N + 1)[:, None]
    return ax0 + (ax[:N, None] * np.cos(k * t[None] - px[:N, None])).sum(0), ay0 + (ay[:N, None] * np.cos(k * t[None] - py[:N, None])).sum(0)


def _sigma(c, x, y, h, col, a=255):
    p = skia.Path(); p.moveTo(x + h * 0.5, y - h * 0.5); p.lineTo(x - h * 0.5, y - h * 0.5); p.lineTo(x + h * 0.05, y)
    p.lineTo(x - h * 0.5, y + h * 0.5); p.lineTo(x + h * 0.5, y + h * 0.5)
    c.drawPath(p, stroke_paint(col, max(2.0, h * 0.11), a, cap=False))


def _formula(c, x, y, lab, col, size, a):
    """lab(t) = a0 + SUM a_k cos(kt - phi_k) drawn with a path sigma (the font has no Greek)."""
    f = E._font(size, False); x0 = x
    def tw(s, sz=size): return E._font(sz, False).measureText(s)
    def put(s, sz=size, dy=0):
        nonlocal x0
        c.drawString(s, x0, y + dy, E._font(sz, False), fill_paint(col, a)); x0 += tw(s, sz) + 1
    put(f"{lab}(t) = {'a' if lab == 'x' else 'b'}"); put("0", int(size * 0.6), 7); x0 += 10
    put("+"); x0 += 8
    _sigma(c, x0 + size * 0.32, y - size * 0.3, size * 0.72, col, a); x0 += size * 0.8
    put(f"{'a' if lab == 'x' else 'b'}"); put("k", int(size * 0.6), 7); x0 += 6
    put("cos(kt − ")   # no Greek glyph in the font: phi is drawn as a path below
    cx_, cy_ = x0 + size * 0.28, y - size * 0.2
    c.drawOval(skia.Rect(cx_ - size * 0.2, cy_ - size * 0.17, cx_ + size * 0.2, cy_ + size * 0.17), stroke_paint(col, 3, a))
    c.drawLine(cx_, cy_ - size * 0.42, cx_, cy_ + size * 0.45, stroke_paint(col, 3, a)); x0 += size * 0.56
    put("k", int(size * 0.6), 7); put(")")


def _siren(freq, vol):
    ph = np.cumsum(freq) / E.SR * TAU
    return ((np.sin(ph) + 0.28 * np.sin(2 * ph + 0.6) + 0.1 * np.sin(3 * ph)) * vol).astype(np.float32)


def fourier_goat(path, seed=1, text=True, dry=False, shape="goat", steps=None, per=2.55, hue=0.0, l1="MATH IN TUNE", wobble=0.0,
                 scale=5.4, final=5.6):
    rng = np.random.default_rng(seed)
    X, Y = _shape_pts(shape, rng, wobble); M = len(X)
    steps = steps or [1, 3, 7, 15, 31, 63, 127, 255]
    ox, oy = 650.0, 1010.0; S = scale
    tt = np.linspace(0, TAU, M, endpoint=False)
    full = _series(X, Y, 255)
    diag = math.sqrt(np.mean((X - X.mean()) ** 2 + (Y - Y.mean()) ** 2))
    curves = []; errs = []
    for N in steps:
        co = _series(X, Y, N); cx_, cy_ = _eval(co, N, tt); curves.append((cx_, cy_))
        errs.append(100.0 * math.sqrt(np.mean((cx_ - X) ** 2 + (cy_ - Y) ** 2)) / diag)
    draw_t = per * 0.78
    total = per * len(steps) + final
    A = Audio(); V = Writer(path, dry); fr = Frame()
    cyan = hsv(0.5 + hue, 0.55, 1.0); green = hsv(0.22 + hue, 0.7, 0.95); yel = (255, 224, 40)
    tail = np.zeros(int(total * E.SR) + E.SR, np.float32)
    A.tone(0, E.midi(38), 0.07, total, "pad")
    for i, N in enumerate(steps):
        t0 = i * per; n = int(draw_t * E.SR); u = np.arange(n) / n
        f = (330 + 70 * i) * (1 + 0.55 * np.sin(math.pi * u) ** 1.2 + 0.25 * np.sin(TAU * (2 + i % 3) * u))
        i0 = int(t0 * E.SR); env = np.minimum(1, np.minimum(u * 30, (1 - u) * 20))
        tail[i0:i0 + n] += _siren(f, 0.16) * env
        A.note(t0, 69 + 2 * i, 0.16, 0.7, "chime"); A.tone(t0, 90, 0.18, 0.2, "thud")
    A.note(per * len(steps), 57, 0.2, 3.0, "chime"); A.chord(per * len(steps) + 0.1, 57, 0.22)
    A.clip(0, tail[:int(total * E.SR)], E.SR, 1.0)
    # filled silhouette path (target) in screen coords
    def spath(Xc, Yc, sc, cx0, cy0):
        return polyline(list(zip(cx0 + Xc * sc, cy0 + Yc * sc)), close=True)
    nf = int(total * FPS); glowsh = None
    for f in range(nf):
        t = f / FPS
        if dry: V.write(None); continue
        c = fr.c; c.clear(rgb((0, 0, 0)))
        idx = min(len(steps) - 1, int(t / per)); late = t >= per * len(steps)
        tl = t - idx * per
        if late: idx = len(steps) - 1
        N = steps[idx]; cxs, cys = curves[idx]
        pu = 1.0 if late else min(1.0, tl / draw_t)
        k = int(pu * (M - 1)); k = max(k, 1)
        fin = _smooth((t - per * len(steps)) / 1.3) if late else 0.0
        zoom = _smooth((t - per * len(steps) - 0.6) / 1.6) if late else 0.0
        gx, gy = ox, oy
        sc = S * (1 + 0.55 * zoom); gx = ox + (540 - ox) * zoom; gy = oy + (850 - oy) * zoom
        # target silhouette (faint)
        a_t = int(60 * (1 - fin))
        if a_t > 0: c.drawPath(spath(X, Y, S, ox, oy), fill_paint((120, 120, 105), a_t))
        if not late or fin < 1:
            ga = 1.0 - fin
            # trail (previous round stays until next round replaces it)
            Pp = list(zip(ox + cxs[:k + 1] * S, oy + cys[:k + 1] * S))
            if idx > 0 and tl < draw_t:
                pcx, pcy = curves[idx - 1]
                prev = polyline(list(zip(ox + pcx * S, oy + pcy * S)), close=True)
                c.drawPath(prev, stroke_paint(yel, 5, int(55 * ga)))
            path_ = polyline(Pp)
            c.drawPath(path_, stroke_paint(yel, 20, int(95 * ga), blur=9)); c.drawPath(path_, stroke_paint((255, 240, 120), 6, int(255 * ga)))
            c.drawPath(path_, stroke_paint((255, 255, 235), 2.2, int(255 * ga)))
            # epicycle chains
            (ax0, ax, px), (ay0, ay, py) = _series(X, Y, N)
            tk = tt[k]; kk = np.arange(1, N + 1)
            # x chain (cyan, top): vectors along (cos, sin); projection on horizontal = a cos(kt-ph)
            bx, by = ox + ax0 * S, 500.0
            pts = [(bx, by)]
            for j in range(N):
                ang = kk[j] * tk - px[j]; pts.append((pts[-1][0] + ax[j] * S * math.cos(ang), pts[-1][1] - ax[j] * S * math.sin(ang)))
            cb, cy2 = 190.0, oy + ay0 * S
            # y chain: rotate so the vertical projection equals the pen's y offset
            pts2 = [(cb, cy2)]
            for j in range(N):
                ang = kk[j] * tk - py[j]; pts2.append((pts2[-1][0] + ay[j] * S * math.sin(ang), pts2[-1][1] + ay[j] * S * math.cos(ang)))
            pen = (ox + cxs[k] * S, oy + cys[k] * S)
            # dashed guide lines: x chain end drops down to the pen, y chain end runs across to the pen
            dash = skia.DashPathEffect.Make([7, 9], 0)
            gp = skia.Paint(AntiAlias=True, Color=rgb((190, 190, 190), int(150 * ga)), Style=skia.Paint.kStroke_Style, StrokeWidth=2, PathEffect=dash)
            c.drawLine(pen[0], pts[-1][1] if False else 500, pen[0], pen[1], gp); c.drawLine(cb, pen[1], pen[0], pen[1], gp)
            for chain, col in ((pts, cyan), (pts2, green)):
                for j in range(len(chain) - 1):
                    r_ = (ax if chain is pts else ay)[j] * S
                    if r_ < 0.9: break
                    c.drawCircle(chain[j][0], chain[j][1], r_, stroke_paint(col, 2.2 if j < 3 else 1.5, int((200 if j < 4 else 120) * ga), cap=False))
                    c.drawLine(chain[j][0], chain[j][1], chain[j + 1][0], chain[j + 1][1], stroke_paint(col, 2.4, int(220 * ga)))
                ex, ey = chain[-1]; draw_sprite(c, glow_dot(col, a=210), ex, ey, 22 * (1 if N < 60 else 0.6))
            # projection dots on the guide lines
            draw_sprite(c, glow_dot(yel, a=230), pen[0], pen[1], 46 * ga); c.drawCircle(pen[0], pen[1], 5.5, fill_paint((255, 255, 240), int(255 * ga)))
        if late and fin > 0:
            g = skia.GradientShader.MakeLinear([(0, gy - 210 * sc / S), (0, gy + 210 * sc / S)], [rgb((255, 238, 70)), rgb((255, 140, 20)), rgb((200, 50, 10))],
                                               [0.0, 0.5, 1.0])
            pth = spath(X, Y, sc, gx, gy)
            c.drawPath(pth, fill_paint((255, 170, 30), int(110 * fin), blur=26)); c.drawPath(pth, fill_paint((255, 170, 30), int(255 * fin), shader=g))
        if text:
            c.drawString(l1, 40, 106, E._font(30, False), fill_paint((235, 235, 235), 230))
            if not late:
                w1 = E.text_w("N = ", 100, False); w2 = E.text_w(str(N), 100, False); x_ = W / 2 - (w1 + w2) / 2
                pop = 1 + 0.25 * math.exp(-tl * 9) * (1 if tl < 0.5 else 0)
                c.drawString("N = ", x_, 1360, E._font(100, False), fill_paint((235, 235, 235)))
                c.save(); c.translate(x_ + w1 + w2 / 2, 1330); c.scale(pop, pop); c.translate(-(x_ + w1 + w2 / 2), -1330)
                c.drawString(str(N), x_ + w1, 1360, E._font(100, False), fill_paint(yel)); c.restore()
                e = errs[idx]; es = f"error = {e:.1f}%" if e >= 10 else (f"error = {e:.2f}%" if e >= 0.995 else f"error = {e:.2f}%")
                draw_text(c, es, W / 2, 1450, 50, (235, 235, 235), stroke=0, shadow=False, bold=False)
            else:
                a_ = int(255 * _smooth((t - per * len(steps) - 1.3) / 0.9))
                _formula(c, 175, 1560 - 20, "x", cyan, 54, a_); _formula(c, 175, 1660 - 20, "y", green, 54, a_)
                draw_text(c, f"N = {steps[-1]}", W / 2, 1750, 40, (200, 200, 200), stroke=0, shadow=False, bold=False, a=a_)
        V.write(fr)
    return V.close(A)


def fit_fourier_goat(start=1, lo=18, hi=38, **kw):
    return start, fourier_goat(None, start, dry=True, **kw)


TEMPLATES = {"fourier_goat": {"fn": fourier_goat, "fit": fit_fourier_goat, "inspo": "in-20261219-04fc", "engine": "engine2",
                              "desc": "Fourier epicycles (two circle chains, cyan x / green y) trace an outline with N = 1, 3, 7 ... 255 harmonics; real error % falls each round; siren sweep per round; outline fills with a gradient and the x(t)/y(t) formula appears.",
                              "knobs": ["shape (goat/fish/heart/star/bird)", "steps", "per", "hue", "wobble", "scale", "l1"],
                              "title": "Math in tune: a goat drawn by 255 spinning circles 🐐 #shorts #math"}}
