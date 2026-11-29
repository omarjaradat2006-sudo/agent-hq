from auto_bounce2 import *
"""Inspo in-20261125-ff20 (Bounce Theory): 'INSANE MODE - FOLLOW THE GOLD BALL'. v2, rebuilt 2026-11-29 from the real reel.

Look (matched to the reel): dark teal radial glow, big white "INSANE MODE" with a small orange "FOLLOW THE GOLD BALL" under
it. Nine glossy teal cups, upside down, seen from slightly above: frosted pale top cap, vertical metallic shading, thin
bright base rim, soft contact shadow; the back row is smaller than the front row (perspective). The centre cup is lifted
over a glossy gold ball, drops, 3-2-1, then the cups swap in pairs on curved paths ON THE BEAT (120 BPM), doubling up
near the end. Freeze, dark numbers 1-9 on the cups, "WHICH CUP? / Comment the number" with 7 fading clock ticks, then the
winning cup lifts: "IT WAS CUP 4 / Did you get it?".

Sound (matched to the reel): 3 clean countdown beeps + a higher GO beep, a soft kick on every beat with an airy off-beat
hat while shuffling, a swish per swap and a soft plastic set-down, a falling whoosh on the freeze, clock ticks, and a
glassy bell + sparkle on the reveal. No pad, no crash.

cup_grid(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 29 s).
"""
from auto_inspo_sfx import _put, _whoosh, _slide, _plastic, _thump, _beep, _tick, _bell, _sparkle, _beat_bed, _kick

CUP_PALS = {   # dark edge, body, highlight, cap
    "teal": ((0, 70, 66), (0, 158, 142), (110, 232, 214), (222, 244, 240)),
    "ruby": ((80, 8, 26), (200, 40, 72), (255, 150, 170), (250, 228, 234)),
    "violet": ((44, 18, 92), (128, 82, 224), (210, 186, 255), (238, 230, 255)),
    "silver": ((64, 70, 82), (160, 168, 182), (240, 244, 250), (250, 252, 255)),
    "emerald": ((6, 64, 30), (30, 170, 90), (150, 245, 180), (228, 252, 236)),
}
BALL_COLS = {"gold": (255, 179, 0), "pink": (255, 70, 170), "cyan": (40, 220, 255), "lime": (170, 255, 40)}
ORANGE_T = (255, 186, 64)


def _ease(u): u = min(1.0, max(0.0, u)); return u * u * (3 - 2 * u)


def _cup(c, x, yb, w, h, pal, lift=0.0, num=None, alpha=255, deco=None):
    """Upside-down cup standing on the table at (x, yb) (base centre), w = base width, h = height, lifted by `lift` px.
    deco: None | ("zig", colour) | ("stripes", colour)."""
    dark, body, hi, cap = pal
    sa = int(120 * max(0.0, 1 - lift / 240) * alpha / 255)
    if sa > 4: c.drawOval(skia.Rect(x - w * 0.62, yb - w * 0.13, x + w * 0.62, yb + w * 0.16), fill_paint((0, 0, 0), sa, blur=w * 0.09))
    y0 = yb - lift; wt = w * 0.70; top = y0 - h; eb = w * 0.15; et = wt * 0.36
    path = skia.Path(); path.moveTo(x - w / 2, y0); path.lineTo(x - wt / 2, top); path.lineTo(x + wt / 2, top); path.lineTo(x + w / 2, y0)
    path.arcTo(skia.Rect(x - w / 2, y0 - eb, x + w / 2, y0 + eb), 0, 180, False); path.close()
    sh = skia.GradientShader.MakeLinear([(x - w / 2, 0), (x + w / 2, 0)],
                                        [rgb(dark, alpha), rgb(body, alpha), rgb(hi, alpha), rgb(body, alpha), rgb(mix(body, dark, 0.55), alpha),
                                         rgb(mix(hi, body, 0.4), alpha), rgb(dark, alpha)], [0.0, 0.12, 0.27, 0.44, 0.82, 0.94, 1.0])
    c.drawPath(path, fill_paint(body, alpha, shader=sh))
    c.save(); c.clipPath(path, doAntiAlias=True)
    c.drawRect(skia.Rect(x - w, top, x + w, y0 + eb), fill_paint((0, 0, 0), int(alpha * 0.25),
               shader=skia.GradientShader.MakeLinear([(0, top), (0, y0 + eb)], [rgb((0, 0, 0), 0), rgb((0, 0, 0), int(alpha * 0.3))])))
    if deco:
        kind, col = deco[0], deco[1]
        if kind == "zig":
            yy = top + h * 0.42; n = 12
            pts = [(x - w / 2 + k * w / n, yy + (h * 0.05 if k % 2 else -h * 0.05)) for k in range(n + 1)]
            c.drawPath(polyline(pts), stroke_paint(col, max(2.0, w * 0.022), alpha))
        elif kind == "stripes":
            for k in range(-4, 5):
                u0 = k / 4.6
                q = [(x + u0 * wt / 2 - wt * 0.026, top), (x + u0 * wt / 2 + wt * 0.026, top), (x + u0 * w / 2 + w * 0.034, y0 + eb), (x + u0 * w / 2 - w * 0.034, y0 + eb)]
                c.drawPath(polyline(q, True), fill_paint(col, int(alpha * 0.92)))
    c.restore()
    rim = skia.Path(); rim.addArc(skia.Rect(x - w / 2, y0 - eb, x + w / 2, y0 + eb), 5, 170)
    c.drawPath(rim, stroke_paint(mix(hi, (255, 255, 255), 0.4), max(2.0, w * 0.02), int(alpha * 0.85)))
    capr = skia.Rect(x - wt / 2, top - et, x + wt / 2, top + et)
    csh = skia.GradientShader.MakeRadial((x - wt * 0.12, top - et * 0.25), wt * 0.62, [rgb(mix(cap, (255, 255, 255), 0.6), alpha), rgb(cap, alpha), rgb(mix(cap, body, 0.35), alpha)], [0, 0.55, 1])
    c.drawOval(capr, fill_paint(cap, alpha, shader=csh)); c.drawOval(capr, stroke_paint(mix(cap, body, 0.45), max(1.5, w * 0.012), alpha))
    if num is not None:
        draw_text(c, str(num), x, top + h * 0.6, int(w * 0.2), mix(dark, (0, 0, 0), 0.35), stroke=0, shadow=False, a=alpha)


def _ball(c, x, y, r, col, glow=1.0, rings=0.0):
    c.drawOval(skia.Rect(x - r * 1.9, y + r * 0.35, x + r * 1.9, y + r * 1.25), fill_paint((0, 0, 0), 150, blur=r * 0.5))
    if rings > 0:
        for k in range(3):
            u = (rings * 1.4 + k / 3) % 1.0
            c.drawCircle(x, y, r * (1.3 + 2.2 * u), stroke_paint(col, 3, int(170 * (1 - u))))
    if glow > 0: draw_sprite(c, glow_dot(col, a=int(120 * glow)), x, y, r * 2.4)
    draw_sprite(c, sphere(col, 96, 0.9, 0.55), x, y, r)


class _Shuffle:
    """Cup -> slot bookkeeping for a sequence of timed swap steps. step = (t0, dur, [(slotA, slotB), ...])."""
    def __init__(self, n, steps):
        self.steps = steps; self.maps = []; m = list(range(n))   # m[cup] = slot
        for _, _, pairs in steps:
            self.maps.append(list(m)); inv = {s: k for k, s in enumerate(m)}
            for a, b in pairs: ca, cb = inv[a], inv[b]; m[ca], m[cb] = b, a
        self.final = m

    def where(self, t, slots, arc=0.30):
        """-> list of (x, y) per cup at time t, and the set of cups moving."""
        k = None
        for i, (t0, d, _) in enumerate(self.steps):
            if t < t0: break
            k = i
        if k is None: return [slots[i] for i in range(len(slots))], set()
        t0, d, pairs = self.steps[k]; m = self.maps[k]
        if t >= t0 + d: m = self.maps[k + 1] if k + 1 < len(self.maps) else self.final; return [slots[s] for s in m], set()
        u = _ease((t - t0) / d); pos = [slots[s] for s in m]; inv = {s: i for i, s in enumerate(m)}; mv = set()
        for a, b in pairs:
            (ax, ay), (bx, by) = slots[a], slots[b]; dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy) or 1
            nx, ny = -dy / L, dx / L
            if ny > 0: nx, ny = -nx, -ny                                   # bulge upward on screen
            off = math.sin(math.pi * u) * L * arc
            pos[inv[a]] = (ax + dx * u + nx * off, ay + dy * u + ny * off)
            pos[inv[b]] = (bx - dx * u - nx * off * 0.35, by - dy * u - ny * off * 0.35)
            mv |= {inv[a], inv[b]}
        return pos, mv


def _beat_steps(rng, t0, n, beat, neighbours, ball_slot, double_from=0.6, bias=0.55):
    steps = []; slot = ball_slot
    for i in range(n):
        cands = [p for p in neighbours if slot in p] if rng.random() < bias else neighbours
        a, b = cands[int(rng.integers(len(cands)))]; pairs = [(a, b)]
        if i >= n * double_from:
            free = [p for p in neighbours if not set(p) & {a, b}]
            if free: pairs.append(free[int(rng.integers(len(free)))])
        for p, q in pairs:
            if slot == p: slot = q
            elif slot == q: slot = p
        steps.append((t0 + i * beat, beat * 0.9, pairs))
    return steps, slot


def _grid_slots(cx=W / 2, rows=(850.0, 1120.0, 1440.0), dxs=(310.0, 330.0, 360.0)):
    return [(cx + (k % 3 - 1) * dxs[k // 3], rows[k // 3]) for k in range(9)]


def _persp(y, y0=850.0, y1=1440.0, s0=0.84, s1=1.06): return s0 + (s1 - s0) * (y - y0) / (y1 - y0)


def cup_grid(path, seed=1, text=True, dry=False, bpm=120.0, shuffle_secs=17.5, cups="teal", ball="gold", start=4, ticks=7,
             double_from=0.6, rings=False, l1="INSANE MODE", l2="FOLLOW THE GOLD BALL", noun="CUP", sfx=True):
    rng = np.random.default_rng(seed)
    pal = CUP_PALS.get(cups, CUP_PALS["teal"]) if isinstance(cups, str) else cups
    bcol = BALL_COLS.get(ball, BALL_COLS["gold"]) if isinstance(ball, str) else tuple(ball)
    slots = _grid_slots(); cw, ch = 172.0, 138.0
    nb = [(a, b) for a in range(9) for b in range(a + 1, 9) if max(abs(a % 3 - b % 3), abs(a // 3 - b // 3)) == 1]
    beat = 60.0 / bpm; T_DROP = 1.5; T_CD = 1.76; T_SH = T_CD + 3 * 0.6
    n_sw = max(12, int(shuffle_secs / beat)); T_END = T_SH + n_sw * beat; T_DEC = T_END + 0.15
    T_REV = T_DEC + 1.25 + ticks * 0.5; total = T_REV + 3.3
    for _ in range(6):                                   # an answer that differs from the start feels fair
        steps, win_slot = _beat_steps(rng, T_SH, n_sw, beat, nb, start, double_from)
        if win_slot != start: break
    S = _Shuffle(9, steps); ball_cup = start
    A = Audio(); V = Writer(path, dry); fr = Frame()
    X = A if sfx else Audio()
    _put(X, T_DROP, _thump(110.0, 0.25), 0.55); _put(X, T_DROP + 0.01, _plastic(820.0), 0.18)
    for k in range(3): _put(X, T_CD + k * 0.6, _beep(880.0, 0.2), 0.35)
    _put(X, T_SH - 0.02, _beep(1318.5, 0.32), 0.38)
    _put(X, T_SH, _beat_bed(T_END - T_SH + 0.2, bpm, 55.0), 0.42)
    for i, (t0, d, pairs) in enumerate(steps):
        for j, _ in enumerate(pairs):
            _put(X, t0 + 0.02 + 0.03 * j, _whoosh(round(d, 2), 700.0 + 150 * (i % 4), 2600.0 + 300 * j, 0.5, i % 5), 0.30)
            _put(X, t0 + d - 0.05, _slide(0.12, 2000.0, j), 0.10)
    _put(X, T_END, _whoosh(0.7, 3000.0, 300.0, 0.6, 9), 0.4); _put(X, T_END + 0.05, _kick(90.0, 45.0, 0.5), 0.5)
    for k in range(ticks): _put(X, T_DEC + 1.0 + k * 0.5, _tick(1507.0), 0.45 * (1 - 0.1 * k))
    _put(X, T_REV - 0.05, _whoosh(0.4, 600.0, 1800.0, 0.5, 3), 0.25)
    _put(X, T_REV + 0.25, _bell(1046.5, 2.6), 0.42); _put(X, T_REV + 0.3, _sparkle(0.9, 2400.0, seed % 5), 0.25)
    win_num = win_slot + 1
    bgsh = skia.GradientShader.MakeRadial((W / 2, 1060), 980, [rgb((16, 62, 70)), rgb((9, 36, 44)), rgb((5, 18, 24))], [0, 0.55, 1])
    nf = int(total * FPS)
    for f in range(nf):
        t = f / FPS
        if dry: V.write(None); continue
        c = fr.c; c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=bgsh))
        pos, mv = S.where(t, slots)
        lift = [0.0] * 9
        if t < T_DROP: lift[ball_cup] = 150 * (1 - _ease((t - (T_DROP - 0.45)) / 0.45))
        if t >= T_REV: lift[S.final.index(win_slot)] = 170 * _ease((t - T_REV) / 0.45)
        bx, by = pos[ball_cup] if t < T_SH else slots[win_slot]
        bc = ball_cup if t < T_SH else S.final.index(win_slot)
        if lift[bc] > 8:
            s_ = _persp(by); _ball(c, bx, by - 34 * s_, 33 * s_, bcol, glow=min(1, lift[bc] / 90), rings=(t - T_REV) if (t >= T_REV and rings) else 0.0)
        show_num = t >= T_DEC
        for i in sorted(range(9), key=lambda i: (pos[i][1], i in mv)):
            x, y = pos[i]; s_ = _persp(y); num = (S.final[i] + 1) if show_num else None
            if t >= T_REV and S.final[i] == win_slot: num = None
            _cup(c, x, y, cw * s_, ch * s_, pal, lift=lift[i], num=num)
        if text:
            draw_text(c, l1, W / 2, 330, 104, WHITE, stroke=0)
            draw_text(c, l2, W / 2, 400, 40, ORANGE_T, stroke=0)
            if T_CD <= t < T_SH:
                k = int((t - T_CD) / 0.6); u = (t - T_CD - k * 0.6) / 0.6
                c.save(); s_ = 1.25 - 0.25 * _ease(u * 3); c.translate(W / 2, 585); c.scale(s_, s_)
                draw_text(c, str(3 - k), 0, 34, 96, WHITE, stroke=0, a=int(255 * min(1, (1 - u) * 3))); c.restore()
            if T_DEC <= t < T_REV:
                a = int(255 * _ease((t - T_DEC) / 0.3))
                draw_text(c, f"WHICH {noun}?", W / 2, 560, 64, WHITE, stroke=0, a=a)
                draw_text(c, "Comment the number", W / 2, 616, 38, (150, 205, 205), stroke=0, shadow=False, a=a)
            if t >= T_REV + 0.3:
                a = int(255 * _ease((t - T_REV - 0.3) / 0.3))
                draw_text(c, f"IT WAS {noun} {win_num}", W / 2, 560, 64, ORANGE_T, stroke=0, a=a)
                draw_text(c, "Did you get it?", W / 2, 616, 38, WHITE, stroke=0, shadow=False, a=a)
        V.write(fr)
    return V.close(A)


def fit_cup_grid(start=1, lo=24, hi=34, **kw):
    return start, cup_grid(None, start, dry=True, **kw)


TEMPLATES = {"cup_grid": {"fn": cup_grid, "fit": fit_cup_grid, "inspo": "in-20261125-ff20", "engine": "engine2",
                          "desc": "9-cup 3x3 shell game in perspective: gold ball shown, 3-2-1, swaps on the beat (doubles near the end), numbers 1-9, ticking guess, reveal.",
                          "knobs": ["bpm", "shuffle_secs", "cups (teal/ruby/violet/silver/emerald)", "ball (gold/pink/cyan/lime)", "start", "ticks", "double_from", "l1", "l2", "sfx"],
                          "title": "INSANE MODE: follow the gold ball… which cup? 👀 #shorts #challenge"}}
