from auto_bounce2 import *
"""Inspo in-20261125-vlrz (Bounce Theory): '1 BALL x2 VS 1,000,000 - WHO BREAKS THROUGH FIRST?'

Two tall glowing columns side by side, each with the same stack of floors whose HP grows every floor (10, 17, 28 ...
millions). LEFT: a fixed crowd (1,000,000) of tiny gold dots that smashes the first 20 floors in a second, then stalls.
RIGHT: ONE cyan ball that doubles every time it breaks a floor (1, 2, 4 ... 1,073,741,824): painfully slow, then explodes.
Floors crack into shards, the HP label counts down live, '×2!' pops over the column. The maths is real (HP / balls per
second) and solved so the race is decided by a hair: end card "1 BALL ×2 WINS! 1,000,000 was only 0.4% away!".

floor_race(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 27-31 s).
"""

PALS = {   # left (fixed crowd) colour, right (multiplier) colour
    "gold_cyan": ((255, 205, 60), (70, 220, 255)),
    "red_blue": ((255, 80, 90), (90, 150, 255)),
    "lime_pink": ((170, 255, 70), (255, 90, 200)),
    "orange_violet": ((255, 150, 40), (180, 110, 255)),
}
CTOP, CBOT = 560.0, 1450.0
COLS = ((40.0, 520.0), (560.0, 1040.0))


def _fmt(n): return f"{int(round(n)):,}"


def _short(n):
    for v, s in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if n >= v: return f"{n / v:.3g}{s}"
    return _fmt(n)


def _times(g, N, C, mult):
    return sum(g ** f / C for f in range(N)), sum((g / mult) ** f for f in range(N))


def _solve_g(N, C, mult, want):
    """Floor growth g so that (crowd time / multiplier time) == want. Ratio rises with g."""
    lo, hi = 1.0001, 40.0
    r = lambda g: (lambda L, R: L / R)(*_times(g, N, C, mult))
    if not (r(lo) < want < r(hi)): return None
    for _ in range(80):
        m = math.sqrt(lo * hi)
        if r(m) < want: lo = m
        else: hi = m
    return math.sqrt(lo * hi)


def _gtext(c, t, x, y, size, col, glow=True, a=255):
    f = E._font(size); w = f.measureText(t); x0 = x - w / 2
    if glow: c.drawString(t, x0, y, f, fill_paint(col, int(150 * a / 255), blur=size * 0.22))
    c.drawString(t, x0, y, f, fill_paint(col, a))


def _dots(c, xs, ys, col, d, a=255):
    if len(xs) == 0: return
    p = skia.Paint(AntiAlias=True, Color=rgb(col, a), StrokeWidth=d, StrokeCap=skia.Paint.kRound_Cap)
    c.drawPoints(skia.Canvas.kPoints_PointMode, [skia.Point(float(x), float(y)) for x, y in zip(xs, ys)], p)


class _Side:
    def __init__(self, rng, k, n, col, r):
        self.k, self.col, self.r = k, col, r
        x0, x1 = COLS[k]; self.x0, self.x1 = x0 + 12, x1 - 12
        self.x = rng.uniform(self.x0 + 20, self.x1 - 20, n); self.y = rng.uniform(CTOP + 20, CTOP + 70, n)
        self.vx = rng.uniform(-260, 260, n); self.vy = rng.uniform(0, 200, n)
        if n == 1: self.x[:] = (x0 + x1) / 2 + 120; self.y[:] = CTOP + 30; self.vx[:] = 140

    def step(self, rng, dt, fy, g=2600.0):
        self.vy += g * dt; self.x += self.vx * dt; self.y += self.vy * dt
        lo, hi = self.x0 + self.r, self.x1 - self.r
        m = self.x < lo; self.x[m] = lo; self.vx[m] = np.abs(self.vx[m])
        m = self.x > hi; self.x[m] = hi; self.vx[m] = -np.abs(self.vx[m])
        m = self.y < CTOP + self.r; self.y[m] = CTOP + self.r; self.vy[m] = np.abs(self.vy[m])
        hit = self.y > fy - self.r
        nh = int(hit.sum())
        if nh:
            self.y[hit] = fy - self.r
            self.vy[hit] = -np.minimum(np.abs(self.vy[hit]) * 0.3, 350) - rng.uniform(120, 620, nh)
            self.vx[hit] += rng.uniform(-120, 120, nh)
            np.clip(self.vx, -500, 500, out=self.vx)
        return nh

    def grow(self, rng, n):
        k = len(self.x)
        if n <= k: return
        i = rng.integers(0, k, n - k)
        self.x = np.r_[self.x, self.x[i] + rng.uniform(-4, 4, n - k)]; self.y = np.r_[self.y, self.y[i] - rng.uniform(0, 6, n - k)]
        self.vx = np.r_[self.vx, rng.uniform(-420, 420, n - k)]; self.vy = np.r_[self.vy, -rng.uniform(300, 1100, n - k)]
        self.vx[:k] += rng.uniform(-200, 200, k)


def floor_race(path, seed=1, text=True, dry=False, C=1_000_000, mult=2, N=30, race=24.0, margin=None, winner=None,
               pal=None, hp0=10, vis=1300, l1=None, l2="WHO BREAKS THROUGH FIRST?", hold=3.2):
    rng = np.random.default_rng(seed)
    if winner is None: winner = "multiplier" if rng.random() < 0.75 else "crowd"
    if margin is None: margin = float(rng.uniform(0.003, 0.03))
    want = (1 + margin) if winner == "multiplier" else 1 / (1 + margin)
    g = _solve_g(N, C, mult, want)
    while g is None and N < 40: N += 2; g = _solve_g(N, C, mult, want)
    if g is None: raise ValueError("no floor growth gives a close race for these knobs")
    L, R = _times(g, N, C, mult); unit = race / min(L, R)
    HP = [hp0 * g ** f for f in range(N)]
    lc, rc = PALS.get(pal or list(PALS)[seed % len(PALS)], PALS["gold_cyan"])
    names = (f"{C:,}", f"1 BALL ×{mult}")
    if l1 is None: l1 = f"1 BALL ×{mult} VS {C:,}"
    T0 = 0.5
    # break times per side
    brk = [[], []]
    for k in range(2):
        tt = T0
        for f in range(N):
            cnt = C if k == 0 else mult ** f
            tt += unit * g ** f / cnt; brk[k].append(tt)
    Tw = min(brk[0][-1], brk[1][-1]); wk = 0 if brk[0][-1] < brk[1][-1] else 1; lk = 1 - wk
    pct = (brk[lk][-1] - Tw) / (brk[lk][-1] - T0) * 100
    total = Tw + hold
    A = Audio(); V = Writer(path, dry); fr = Frame(); sub = 2; dt = 1 / (FPS * sub)
    sides = [_Side(rng, 0, vis, lc, 2.6), _Side(rng, 1, 1, rc, 9.0)]
    done = [0, 0]; shards = []; pops = []; last_tick = [-1, -1]; last_brk = [-1, -1]
    scale = [72, 74, 76, 79, 81, 83, 86, 88]
    nf = int(total * FPS)
    for f_ in range(nf):
        t = f_ / FPS
        for k in range(2):
            while done[k] < N and t >= brk[k][done[k]]:
                fl = done[k]; done[k] += 1; fy = CTOP + 80 + fl * (CBOT - 110 - CTOP - 80) / (N - 1)
                if t - last_brk[k] > 0.06:
                    m_ = scale[min(fl, 29) % 8] + 12 * (min(fl, 29) // 8)
                    A.tone(t, 520 if k == 0 else 380, 0.28, 0.12, "clack"); A.note(t, min(m_, 100) - (5 if k == 0 else 0), 0.16, 0.5, "chime")
                    last_brk[k] = t
                    x0, x1 = COLS[k]
                    for _ in range(7):
                        shards.append([rng.uniform(x0 + 30, x1 - 30), fy, rng.uniform(-260, 260), rng.uniform(-300, 50), rng.uniform(0, 180), rng.uniform(-500, 500), t, rng.uniform(18, 44)])
                if k == 1 and done[k] < N:
                    sides[1].grow(rng, min(vis, mult ** done[k])); pops.append(t)
                    A.note(t + 0.03, 84 + min(done[k], 12), 0.10, 0.3, "chime")
        for s_ in range(sub):
            for k in range(2):
                fl = done[k]
                fy = CTOP + 80 + fl * (CBOT - 110 - CTOP - 80) / (N - 1) if fl < N else CBOT - 14
                nh = sides[k].step(rng, dt, fy)
                if nh and fl < N and t - last_tick[k] > (0.07 if k == 0 else 0.05) and t < Tw:
                    A.tone(t, (2100 if k == 0 else 1500) + rng.uniform(-150, 150), 0.07 if k == 0 else 0.10, 0.05, "tick"); last_tick[k] = t
        if f_ == int(Tw * FPS):
            A.tone(Tw, 0, 0.35, 1.4, "crash"); A.chord(Tw + 0.05, 64, 0.22)
        if dry: V.write(None); continue
        c = fr.c
        if f_ == 0:                                   # static layer (background, columns, title, tags) drawn once
            fr.clear((12, 15, 22), (8, 10, 15))
            for k in range(2):
                x0, x1 = COLS[k]; col = (lc, rc)[k]; rect = skia.Rect(x0, CTOP, x1, CBOT)
                c.drawRect(rect, fill_paint((20, 21, 26) if k == 0 else (13, 24, 32)))
                c.drawRect(rect, stroke_paint(col, 14, 60, cap=False, blur=10)); c.drawRect(rect, stroke_paint(col, 5, cap=False))
                if text: _gtext(c, "NEVER CHANGES" if k == 0 else f"×{mult} EACH FLOOR", sum(COLS[k]) / 2, 520, 48, col)
            if text:
                _gtext(c, l1, W / 2, 175, 80 if E.text_w(l1, 80) < 1000 else 64, WHITE)
                _gtext(c, l2, W / 2, 245, 44, (225, 230, 240), glow=False)
            static = fr.surf.makeImageSnapshot()
        c.drawImage(static, 0, 0)
        for k in range(2):
            x0, x1 = COLS[k]; col = (lc, rc)[k]
            fl = done[k]
            for j in range(fl, N):                                   # floors still standing
                fy = CTOP + 80 + j * (CBOT - 110 - CTOP - 80) / (N - 1); cx = (x0 + x1) / 2
                if j == fl:
                    cnt = C if k == 0 else mult ** fl
                    left = HP[j] - (t - (brk[k][j - 1] if j else T0)) * cnt * hp0 / unit if t > T0 else HP[j]
                    lab = _fmt(max(1, min(HP[j], left))); sz = 34; lw, cl, al = 5, (255, 255, 255), 255
                else:
                    lab = _fmt(HP[j]); sz = 21; lw, cl, al = 2, (150, 160, 175), 150
                tw = E.text_w(lab, sz) / 2 + 14
                c.drawLine(x0 + 14, fy, cx - tw, fy, stroke_paint(cl, lw, al, cap=False)); c.drawLine(cx + tw, fy, x1 - 14, fy, stroke_paint(cl, lw, al, cap=False))
                draw_text(c, lab, cx, fy + sz * 0.36, sz, cl, stroke=0, shadow=False, a=al)
            s = sides[k]
            if k == 1 and len(s.x) < 40:
                rr = max(4.5, s.r - 1.1 * math.log2(len(s.x)))
                for x, y in zip(s.x, s.y): draw_sprite(c, glow_dot(col, a=170), x, y, rr * 2.6)
                _dots(c, s.x, s.y, mix(col, (255, 255, 255), 0.35), rr * 2)
            else:
                d = 5.2 if k == 0 else max(4.6, 18 - 2.2 * math.log2(max(1, len(s.x))))
                _dots(c, s.x, s.y, col, d, 235)
        for sh in shards:
            u = t - sh[6]
            if 0 <= u < 0.9:
                x = sh[0] + sh[2] * u; y = sh[1] + sh[3] * u + 900 * u * u; a = math.radians(sh[4] + sh[5] * u); L_ = sh[7]
                c.drawLine(x - L_ * math.cos(a), y - L_ * math.sin(a), x + L_ * math.cos(a), y + L_ * math.sin(a), stroke_paint((220, 225, 235), 3, int(230 * (1 - u / 0.9))))
        shards[:] = [s for s in shards if t - s[6] < 0.9]
        if text:
            fin = t >= Tw
            for k in range(2):
                cx = sum(COLS[k]) / 2; col = (lc, rc)[k]
                cnt = C if k == 0 else mult ** done[k]
                lead = 0 if done[0] >= done[1] else 1
                if fin and k == wk: _gtext(c, "WINNER", cx, 330, 30, YELLOW)
                elif not fin and k == lead: _gtext(c, "LEADER", cx, 330, 30, YELLOW, glow=False)
                _gtext(c, _fmt(cnt) if cnt < 1e12 else _short(cnt), cx, 400, 64 if cnt < 1e9 else 56, WHITE, glow=False)
                _gtext(c, "FINISHED" if (fin and k == wk) else f"FLOOR {min(done[k] + 1, N)}/{N}", cx, 444, 28, (220, 225, 235), glow=False)
            for p in pops:
                u = t - p
                if 0 <= u < 0.6: _gtext(c, f"×{mult}!", sum(COLS[1]) / 2, CTOP - 8 - 30 * u, 40, YELLOW, a=int(255 * (1 - u / 0.6)))
            pops[:] = [p for p in pops if t - p < 0.6]
            if fin:
                u = min(1.0, (t - Tw) / 0.35); a = int(255 * u)
                c.drawRect(skia.Rect(0, 880, W, 1130), fill_paint((8, 9, 14), int(215 * u)))
                _gtext(c, f"{names[wk]} WINS!", W / 2, 975, 84, YELLOW, a=a)
                _gtext(c, f"{names[lk]} was only {pct:.1f}% away!", W / 2, 1040, 44, WHITE, glow=False, a=a)
                if t - Tw > 0.9: _gtext(c, "Did you pick the right side?", W / 2, 1096, 38, YELLOW, glow=False, a=int(255 * min(1, (t - Tw - 0.9) / 0.3)))
        V.write(fr)
    return V.close(A)


def fit_floor_race(start=1, lo=22, hi=36, **kw):
    for s in range(start, start + 20):
        d = floor_race(None, s, dry=True, **kw)
        if lo <= d <= hi: return s, d
    return start, d


TEMPLATES = {"floor_race": {"fn": floor_race, "fit": fit_floor_race, "inspo": "in-20261125-vlrz", "engine": "engine2",
                            "desc": "Two glowing columns: a fixed crowd of 1,000,000 dots vs ONE ball that doubles every floor it breaks; floor HP grows; real maths solved for a photo finish; winner card with % margin.",
                            "knobs": ["C (crowd size)", "mult (2/3)", "N floors", "race secs", "margin", "winner (multiplier/crowd)", "pal (gold_cyan/red_blue/lime_pink/orange_violet)", "hp0", "l1", "l2"],
                            "title": "1 ball ×2 vs 1,000,000… who breaks through first? 🤯 #shorts #satisfying"}}
