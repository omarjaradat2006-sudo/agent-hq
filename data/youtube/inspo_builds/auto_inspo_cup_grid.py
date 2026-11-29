from auto_bounce2 import *
"""Inspo in-20261125-ff20 (Bounce Theory): 'INSANE MODE - FOLLOW THE GOLD BALL'.

9 glossy metallic cups in a 3x3 grid. A glowing gold ball is shown under one cup, the cup drops, 3-2-1, then ~30 fast
swaps between neighbouring slots (adjacent or diagonal, curved paths so cups never clip), speeding up, with double swaps
near the end. Freeze, numbers 1-9 appear on the cups, 4-tick "WHICH CUP?" window, then the right cup lifts to reveal
the ball: "IT WAS CUP X". Last frame (cup lifted over the ball) matches the first, so it loops.

cup_grid(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 28 s).
"""

CUP_PALS = {   # body dark, body light, rim
    "teal": ((0, 77, 71), (0, 190, 175), (225, 250, 248)),
    "ruby": ((90, 10, 30), (230, 60, 90), (255, 232, 238)),
    "violet": ((48, 20, 96), (150, 100, 245), (238, 230, 255)),
    "silver": ((70, 78, 92), (215, 222, 235), (255, 255, 255)),
    "emerald": ((8, 70, 34), (40, 200, 110), (230, 255, 238)),
}
BALL_COLS = {"gold": (255, 179, 0), "pink": (255, 70, 170), "cyan": (40, 220, 255), "lime": (170, 255, 40)}


def _ease(u): u = min(1.0, max(0.0, u)); return u * u * (3 - 2 * u)


def _cup(c, x, yb, w, h, pal, lift=0.0, num=None, alpha=255, bands=None):
    """Upside-down shell-game cup standing on the table at (x, yb), lifted by `lift` px. Metallic horizontal shading."""
    dark, light, rim = pal
    sa = int(110 * max(0.0, 1 - lift / 260) * alpha / 255)
    if sa > 4: c.drawOval(skia.Rect(x - w * 0.58, yb - w * 0.12, x + w * 0.58, yb + w * 0.14), fill_paint((0, 0, 0), sa, blur=10))
    y0 = yb - lift; wt = w * 0.64; top = y0 - h; bulge = w * 0.13
    body = skia.Path(); body.moveTo(x - w / 2, y0); body.lineTo(x - wt / 2, top); body.lineTo(x + wt / 2, top); body.lineTo(x + w / 2, y0)
    body.quadTo(x, y0 + bulge * 2, x - w / 2, y0); body.close()
    sh = skia.GradientShader.MakeLinear([(x - w / 2, 0), (x + w / 2, 0)],
                                        [rgb(dark, alpha), rgb(light, alpha), rgb(mix(light, (255, 255, 255), 0.5), alpha), rgb(light, alpha), rgb(dark, alpha), rgb(mix(dark, (0, 0, 0), 0.4), alpha)],
                                        [0.0, 0.22, 0.32, 0.45, 0.8, 1.0])
    c.drawPath(body, fill_paint(light, alpha, shader=sh))
    if bands:   # decorative bands, clipped to the body
        c.save(); c.clipPath(body, doAntiAlias=True)
        for fy, col, kind in bands:
            yy = top + h * fy
            if kind == "zig":
                pts = [(x - w / 2 + k * w / 12, yy + (8 if k % 2 else -8)) for k in range(13)]
                c.drawPath(polyline(pts), stroke_paint(col, 7, alpha))
            else:
                c.drawRect(skia.Rect(x - w, yy - h * 0.06, x + w, yy + h * 0.06), fill_paint(col, int(alpha * 0.85)))
        c.restore()
    c.drawPath(body, stroke_paint(mix(dark, (0, 0, 0), 0.3), 2, alpha))
    # rim band at the mouth (front half of the ellipse)
    rimp = skia.Path(); rimp.moveTo(x - w / 2, y0); rimp.quadTo(x, y0 + bulge * 2, x + w / 2, y0)
    c.drawPath(rimp, stroke_paint(mix(light, (255, 255, 255), 0.35), 7, alpha))
    # closed top: white rim ellipse
    cap = skia.Rect(x - wt / 2, top - wt * 0.13, x + wt / 2, top + wt * 0.13)
    c.drawOval(cap, fill_paint(mix(light, dark, 0.35), alpha)); c.drawOval(cap, stroke_paint(rim, 5, alpha))
    c.drawLine(x - w * 0.2, top + h * 0.18, x - w * 0.31, y0 - h * 0.1, stroke_paint((255, 255, 255), 5, int(alpha * 0.45)))
    if num is not None:
        cy_ = top + h * 0.56; c.drawCircle(x, cy_, w * 0.2, fill_paint((255, 255, 255), alpha))
        c.drawCircle(x, cy_, w * 0.2, stroke_paint(dark, 3, alpha))
        draw_text(c, str(num), x, cy_ + w * 0.11, int(w * 0.3), mix(dark, (0, 0, 0), 0.3), stroke=0, shadow=False, a=alpha)


def _ball(c, x, y, r, col, glow=1.0):
    c.drawOval(skia.Rect(x - r * 1.1, y + r * 0.7, x + r * 1.1, y + r * 1.15), fill_paint((0, 0, 0), 120, blur=8))
    if glow > 0: draw_sprite(c, glow_dot(col, a=int(170 * glow)), x, y, r * 2.6)
    draw_sprite(c, sphere(col), x, y, r)


class _Shuffle:
    """Cup -> slot bookkeeping for a sequence of timed swap steps. step = (t0, dur, [(slotA, slotB), ...])."""
    def __init__(self, n, steps):
        self.steps = steps; self.maps = []; m = list(range(n))   # m[cup] = slot
        for _, _, pairs in steps:
            self.maps.append(list(m)); inv = {s: k for k, s in enumerate(m)}
            for a, b in pairs: ca, cb = inv[a], inv[b]; m[ca], m[cb] = b, a
        self.final = m

    def where(self, t, slots, arc=0.32):
        """-> list of (x, y) per cup at time t."""
        k = None
        for i, (t0, d, _) in enumerate(self.steps):
            if t < t0: break
            k = i
        if k is None: m = list(range(len(slots))); return [slots[m[i]] for i in range(len(slots))]
        t0, d, pairs = self.steps[k]; m = self.maps[k]
        if t >= t0 + d: m = self.maps[k + 1] if k + 1 < len(self.maps) else self.final; return [slots[s] for s in m]
        u = _ease((t - t0) / d); pos = [slots[s] for s in m]; inv = {s: i for i, s in enumerate(m)}
        for a, b in pairs:
            (ax, ay), (bx, by) = slots[a], slots[b]; dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy) or 1
            nx, ny = -dy / L, dx / L; off = math.sin(math.pi * u) * L * arc
            pos[inv[a]] = (ax + dx * u + nx * off, ay + dy * u + ny * off)
            pos[inv[b]] = (bx - dx * u - nx * off, by - dy * u - ny * off)
        return pos


def _steps(rng, n_swaps, t0, t1, neighbours, ball_slot, double_from=0.6, d0=0.72, d1=0.42, bias=0.6):
    durs = np.linspace(d0, d1, n_swaps); durs *= (t1 - t0) / durs.sum()
    steps = []; t = t0; slot = ball_slot
    for i, d in enumerate(durs):
        cands = [p for p in neighbours if slot in p] if rng.random() < bias else neighbours
        a, b = cands[int(rng.integers(len(cands)))]; pairs = [(a, b)]
        if i >= n_swaps * double_from:
            free = [p for p in neighbours if not set(p) & {a, b}]
            if free: pairs.append(free[int(rng.integers(len(free)))])
        for p, q in pairs:
            if slot == p: slot = q
            elif slot == q: slot = p
        steps.append((t, d * 0.94, pairs)); t += d
    return steps, slot


def cup_grid(path, seed=1, text=True, dry=False, swaps=30, shuffle_secs=18.0, d0=0.72, d1=0.44, cups="teal", ball="gold",
             start=4, decide=4.0, dx=240.0, dy=280.0, l1="INSANE MODE", l2="FOLLOW THE GOLD BALL", noun="CUP", sfx=False):
    rng = np.random.default_rng(seed)
    pal = CUP_PALS.get(cups, CUP_PALS["teal"]) if isinstance(cups, str) else cups
    bcol = BALL_COLS.get(ball, BALL_COLS["gold"]) if isinstance(ball, str) else tuple(ball)
    cx, cy = W / 2, 1040.0; cw, ch = 150.0, 170.0
    slots = [(cx + (k % 3 - 1) * dx, cy + (k // 3 - 1) * dy + 80) for k in range(9)]   # table contact points
    nb = [(a, b) for a in range(9) for b in range(a + 1, 9) if max(abs(a % 3 - b % 3), abs(a // 3 - b // 3)) == 1]
    T_SH = 3.0; T_DEC = T_SH + shuffle_secs + 0.3; T_REV = T_DEC + decide; total = T_REV + 2.8
    steps, win_slot = _steps(rng, swaps, T_SH, T_SH + shuffle_secs, nb, start, d0=d0, d1=d1)
    S = _Shuffle(9, steps); ball_cup = start   # cup index == its start slot
    A = Audio(); V = Writer(path, dry); fr = Frame()
    A.tone(0, E.midi(45), 0.10, total, "pad"); A.tone(0, E.midi(52), 0.07, total, "pad")
    X = A if sfx else Audio()   # sfx=False (default): no sound effects, only the soft music bed
    X.tone(1.35, 90, 0.5, 0.4, "thud")
    for k, tc in enumerate((0.6, 1.4, 2.2)): X.tone(tc, 880, 0.35, 0.18, "pluck")
    X.tone(3.0, 1320, 0.35, 0.3, "pluck")
    for t0, d, pairs in steps:
        for j, _ in enumerate(pairs):
            X.tone(t0, 700 + 200 * j, 0.13, d, "whoosh"); X.tone(t0 + d, rng.uniform(380, 520), 0.22, 0.12, "clack")
    for k in range(int(decide)): X.tone(T_DEC + k + 0.05, 1700, 0.35, 0.1, "tick"); X.tone(T_DEC + k + 0.55, 1300, 0.2, 0.08, "tick")
    X.tone(T_REV, 500, 0.2, 0.5, "whoosh"); X.chord(T_REV + 0.25, 67, 0.22); X.tone(T_REV + 0.25, 0, 0.25, 1.4, "crash")
    win_num = win_slot + 1
    bg_in, bg_out = (8, 33, 46), (3, 19, 28)
    bgsh = skia.GradientShader.MakeRadial((cx, cy), 1150, [rgb(bg_in), rgb(bg_out)])
    nf = int(total * FPS)
    for f in range(nf):
        t = f / FPS
        if dry: V.write(None); continue
        c = fr.c; c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=bgsh))
        c.drawOval(skia.Rect(cx - 470, cy - 380, cx + 470, cy + 520), fill_paint((40, 160, 170), 22, blur=60))
        pos = S.where(t, slots)
        lift = [0.0] * 9
        if t < 1.35: lift[ball_cup] = 110 * (1 - _ease((t - 0.85) / 0.5))
        if t >= T_REV:
            wc = S.final.index(win_slot); lift[wc] = 125 * _ease((t - T_REV) / 0.45)
        # ball (visible only when its cup is lifted)
        bx, by = pos[ball_cup]
        if lift[ball_cup] > 8:
            _ball(c, bx, by - 36, 35, bcol, glow=min(1, lift[ball_cup] / 80) * (1 + 0.15 * math.sin(t * 9)))
        show_num = T_DEC <= t
        order = sorted(range(9), key=lambda i: pos[i][1])
        for i in order:
            x, y = pos[i]; num = (S.final[i] + 1) if show_num else None
            if t >= T_REV and S.final[i] == win_slot: num = None
            _cup(c, x, y, cw, ch, pal, lift=lift[i], num=num)
        if text:
            title(c, l1, l2, 220, 82)
            if 0.6 <= t < T_SH + 0.5:
                n_ = "3" if t < 1.4 else "2" if t < 2.2 else "1" if t < 3.0 else "GO!"
                u = (t - (0.6 if n_ == "3" else 1.4 if n_ == "2" else 2.2 if n_ == "1" else 3.0)) / 0.8
                c.save(); s_ = 1.35 - 0.35 * _ease(u * 2); c.translate(W / 2, 560); c.scale(s_, s_)
                draw_text(c, n_, 0, 50, 150, WHITE, stroke=10, a=int(255 * (1 - max(0, u - 0.6) * 2.5))); c.restore()
            if T_SH + 0.5 <= t < T_DEC:
                pct = (t - T_SH) / shuffle_secs
                c.drawRoundRect(skia.Rect(240, 548, 840, 566), 9, 9, fill_paint((255, 255, 255), 40))
                c.drawRoundRect(skia.Rect(240, 548, 240 + 600 * pct, 566), 9, 9, fill_paint(bcol, 220))
            if T_DEC <= t < T_REV:
                left = int(math.ceil(T_REV - t))
                draw_text(c, f"WHICH {noun}?", W / 2, 540, 92, YELLOW, stroke=10)
                draw_text(c, "COMMENT THE NUMBER", W / 2, 612, 46, WHITE, stroke=6)
                c.drawCircle(950, 420, 50, fill_paint((0, 0, 0), 150)); c.drawCircle(950, 420, 50, stroke_paint(bcol, 6))
                draw_text(c, str(left), 950, 442, 60, WHITE, stroke=0)
            if t >= T_REV + 0.3:
                a = int(255 * _ease((t - T_REV - 0.3) / 0.3))
                draw_text(c, f"IT WAS {noun} {win_num}", W / 2, 548, 96, YELLOW, stroke=10, a=a)
                draw_text(c, "DID YOU GET IT?", W / 2, 620, 50, WHITE, stroke=6, a=a)
        V.write(fr)
    return V.close(A)


def fit_cup_grid(start=1, lo=24, hi=34, **kw):
    return start, cup_grid(None, start, dry=True, **kw)


TEMPLATES = {"cup_grid": {"fn": cup_grid, "fit": fit_cup_grid, "inspo": "in-20261125-ff20", "engine": "engine2",
                          "desc": "9-cup 3x3 shell game: gold ball shown, 3-2-1, ~30 fast curved swaps (double swaps at the end), numbers 1-9, 4-tick guess window, reveal.",
                          "knobs": ["swaps", "shuffle_secs", "d0", "d1", "cups (teal/ruby/violet/silver/emerald)", "ball (gold/pink/cyan/lime)", "start", "decide", "l1", "l2", "sfx (default off)"],
                          "title": "INSANE MODE: follow the gold ball… which cup? 👀 #shorts #challenge"}}
