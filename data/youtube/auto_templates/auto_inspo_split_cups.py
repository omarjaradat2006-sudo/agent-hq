from auto_bounce2 import *
"""Inspo in-20261125-j4w1 (Bounce Theory): 'SPLIT BRAIN - TRACK BOTH BALLS AT ONCE'. v2, rebuilt 2026-11-29 from the real reel.

Look (matched to the reel): screen split by a thin white line. Top half dark teal with three teal cups wearing a yellow
zig-zag band and a gold ball; bottom half dark purple with three white cups with teal candy stripes and a pink ball. Same
glossy upside-down cups as cup_grid (frosted cap, perspective-free rows). A bell ding on frame 1, the cups drop over the
balls (thump), a black 3-2-1 badge sits on the split line, then BOTH rows move on the same beat with their own random
moves: pair swaps and three-cup rotations that pass through a triangle. Freeze, dark numbers 1-3, "TOP? BOTTOM? /
Comment both numbers" with a shrinking yellow timer and rising ticks, then both answers lift with glowing rings:
"TOP 3 · BOTTOM 1 / Did you get it?".

Sound (matched to the reel): ding, thump, two countdown beeps + a higher GO, a deep boom + swish on every move (tiny click on
some), a falling whoosh at the freeze, ticks that climb in pitch, a bell + sparkle reveal. No music bed.

split_cups(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 30 s).
"""
from auto_inspo_cup_grid import _cup, _ball, _ease
from auto_inspo_sfx import _put, _whoosh, _boom, _click, _thump, _beep, _tick, _bell, _sparkle

SPLIT_STYLES = {   # top bg, bottom bg, top cup pal, top deco, bottom cup pal, bottom deco
    "classic": ((10, 56, 60), (44, 14, 56), ((0, 70, 66), (0, 150, 138), (100, 226, 210), (226, 246, 242)), ("zig", (255, 205, 60)),
                ((150, 170, 176), (236, 242, 244), (255, 255, 255), (246, 250, 252)), ("stripes", (22, 160, 160))),
    "candy": ((60, 14, 40), (14, 40, 70), ((110, 14, 44), (220, 60, 100), (255, 160, 190), (255, 236, 242)), ("zig", (255, 255, 255)),
              ((150, 160, 180), (240, 240, 248), (255, 255, 255), (250, 250, 255)), ("stripes", (230, 60, 110))),
    "forest": ((12, 48, 28), (48, 30, 12), ((10, 70, 34), (34, 160, 80), (150, 240, 170), (232, 252, 236)), ("zig", (250, 210, 70)),
               ((170, 160, 140), (246, 240, 226), (255, 255, 250), (252, 250, 244)), ("stripes", (200, 110, 40))),
}
PINK = (255, 80, 170)


def _moves(rng, t0, n, beats):
    """-> list of (t0, d, perm) for one row; perm[slot] = new slot of the cup that was in `slot`."""
    out = []; t = t0
    for i in range(n):
        r = rng.random()
        if r < 0.3: perm = [1, 2, 0] if rng.random() < 0.5 else [2, 0, 1]           # rotate all three
        else:
            a, b = [(0, 1), (1, 2), (0, 2)][int(rng.integers(3))]; perm = [0, 1, 2]; perm[a], perm[b] = b, a
        d = beats[i]; out.append((t, d * 0.88, perm)); t += d
    return out


class _Row:
    def __init__(self, moves):
        self.moves = moves; self.maps = []; m = [0, 1, 2]                                # m[cup] = slot
        for _, _, perm in moves: self.maps.append(list(m)); m = [perm[s] for s in m]
        self.final = m

    def where(self, t, xs, y, amp):
        k = None
        for i, (t0, d, _) in enumerate(self.moves):
            if t < t0: break
            k = i
        if k is None: return [(xs[i], y) for i in range(3)]
        t0, d, perm = self.moves[k]; m = self.maps[k]
        if t >= t0 + d:
            m = self.maps[k + 1] if k + 1 < len(self.maps) else self.final; return [(xs[s], y) for s in m]
        u = _ease((t - t0) / d); out = []
        for cup in range(3):
            s0 = m[cup]; s1 = perm[s0]; x = xs[s0] + (xs[s1] - xs[s0]) * u
            if s1 == s0: out.append((x, y)); continue
            dirn = -1 if s1 > s0 else 1                                              # rightward = goes back (up), leftward = comes front
            out.append((x, y + dirn * amp * math.sin(math.pi * u) * min(1.4, abs(s1 - s0) * 0.8)))
        return out


def split_cups(path, seed=1, text=True, dry=False, moves=30, beat0=0.72, beat1=0.48, style="classic", start=(0, 0),
               ticks=8, l1="SPLIT BRAIN", l2="TRACK BOTH BALLS AT ONCE", sfx=True):
    rng = np.random.default_rng(seed)
    top_bg, bot_bg, pal_t, deco_t, pal_b, deco_b = SPLIT_STYLES.get(style, SPLIT_STYLES["classic"])
    xs = (210.0, 540.0, 870.0); base = (760.0, 1395.0); cw, ch = 210.0, 168.0; SPLIT = 1078.0; PY = 378.0
    T_DROP = 1.5; T_CD = 1.82; T_SH = T_CD + 3 * 0.6
    beats = np.linspace(beat0, beat1, moves)
    rows = [_Row(_moves(rng, T_SH, moves, beats)), _Row(_moves(rng, T_SH, moves, beats))]
    T_END = T_SH + float(beats.sum()); T_DEC = T_END + 0.25; T_REV = T_DEC + 0.6 + ticks * 0.47; total = T_REV + 3.1
    st = [int(start[0]) % 3, int(start[1]) % 3]
    ans = [rows[k].final[st[k]] + 1 for k in range(2)]
    A = Audio(); V = Writer(path, dry); fr = Frame(); X = A if sfx else Audio()
    _put(X, 0.05, _bell(1318.5, 2.0), 0.28)
    _put(X, T_DROP, _thump(150.0, 0.3), 0.6)
    for k in range(3): _put(X, T_CD + k * 0.6, _beep(668.0 if k < 2 else 991.0, 0.26), 0.4)
    for i, (t0, d, perm) in enumerate(rows[0].moves):
        _put(X, t0, _boom(108.0, 0.8), 0.5)
        _put(X, t0 + 0.03, _whoosh(round(d, 2), 380.0 + 40 * (i % 5), 1400.0, 0.55, i % 6), 0.34)
        if i % 3 == 1: _put(X, t0 + d - 0.04, _click(3208.0, 0.05), 0.12)
    _put(X, T_END, _whoosh(0.6, 2600.0, 260.0, 0.6, 7), 0.35)
    for k in range(ticks): _put(X, T_DEC + 0.6 + k * 0.47, _tick(1809.0 + 88 * k), 0.4)
    _put(X, T_REV, _whoosh(0.35, 700.0, 2000.0, 0.5, 2), 0.22)
    _put(X, T_REV + 0.2, _bell(830.6, 2.4), 0.4); _put(X, T_REV + 0.22, _bell(1244.5, 2.0, 0.6), 0.22); _put(X, T_REV + 0.3, _sparkle(0.9, 2200.0, seed % 5), 0.22)
    sh_t = skia.GradientShader.MakeRadial((W / 2, 700), 760, [rgb(mix(top_bg, (255, 255, 255), 0.06)), rgb(top_bg), rgb(mix(top_bg, (0, 0, 0), 0.55))], [0, 0.5, 1])
    sh_b = skia.GradientShader.MakeRadial((W / 2, 1380), 760, [rgb(mix(bot_bg, (255, 255, 255), 0.06)), rgb(bot_bg), rgb(mix(bot_bg, (0, 0, 0), 0.55))], [0, 0.5, 1])
    bcols = [(255, 190, 30), PINK]; pals = [pal_t, pal_b]; decos = [deco_t, deco_b]
    nf = int(total * FPS)
    for f in range(nf):
        t = f / FPS
        if dry: V.write(None); continue
        c = fr.c
        c.drawRect(skia.Rect(0, 0, W, SPLIT), skia.Paint(Shader=sh_t)); c.drawRect(skia.Rect(0, SPLIT, W, H), skia.Paint(Shader=sh_b))
        c.drawRect(skia.Rect(0, SPLIT - 2, W, SPLIT + 2), fill_paint((235, 235, 240), 210))
        for k in range(2):
            R = rows[k]; pos = R.where(t, xs, base[k], 70.0)
            lift = [0.0] * 3
            if t < T_DROP: lift[st[k]] = 150 * (1 - _ease((t - (T_DROP - 0.45)) / 0.45))
            win_cup = st[k]
            if t >= T_REV: lift[win_cup] = 112 * _ease((t - T_REV - 0.08 * k) / 0.45)
            bx, by = pos[win_cup]
            if lift[win_cup] > 8:
                _ball(c, bx, by - 34, 32, bcols[k], glow=min(1, lift[win_cup] / 90), rings=(t - T_REV) if t >= T_REV else 0.0)
            for i in sorted(range(3), key=lambda i: pos[i][1]):
                x, y = pos[i]; num = (R.final[i] + 1) if (t >= T_DEC and not (t >= T_REV and i == win_cup)) else None
                _cup(c, x, y, cw, ch, pals[k], lift=lift[i], num=num, deco=decos[k])
        if text:
            draw_text(c, l1, W / 2, 210, 92, WHITE, stroke=0)
            draw_text(c, l2, W / 2, 268, 34, WHITE, stroke=0, shadow=False)
            if T_CD <= t < T_SH:
                k = int((t - T_CD) / 0.6); u = (t - T_CD - k * 0.6) / 0.6; s_ = 1.2 - 0.2 * _ease(u * 3)
                c.drawCircle(W / 2, SPLIT, 70 * s_, fill_paint((0, 0, 0), 235)); c.drawCircle(W / 2, SPLIT, 70 * s_, stroke_paint((255, 255, 255), 3, 120))
                draw_text(c, str(3 - k), W / 2, SPLIT + 30 * s_, int(84 * s_), WHITE, stroke=0, shadow=False)
            if T_DEC <= t < T_REV:
                a = int(255 * _ease((t - T_DEC) / 0.3)); u = (t - T_DEC) / (T_REV - T_DEC)
                c.drawRoundRect(skia.Rect(250, PY - 70, 830, PY + 70), 30, 30, fill_paint((0, 0, 0), int(a * 0.82)))
                draw_text(c, "TOP? BOTTOM?", W / 2, PY - 6, 58, WHITE, stroke=0, shadow=False, a=a)
                draw_text(c, "Comment both numbers", W / 2, PY + 34, 32, (205, 205, 215), stroke=0, shadow=False, a=a)
                c.drawRoundRect(skia.Rect(360, PY + 50, 720, PY + 58), 4, 4, fill_paint((255, 255, 255), int(a * 0.25)))
                c.drawRoundRect(skia.Rect(360, PY + 50, 360 + 360 * (1 - u), PY + 58), 4, 4, fill_paint((255, 200, 50), a))
            if t >= T_REV + 0.3:
                a = int(255 * _ease((t - T_REV - 0.3) / 0.3))
                c.drawRoundRect(skia.Rect(210, PY - 70, 870, PY + 70), 30, 30, fill_paint((0, 0, 0), int(a * 0.82)))
                s1, s2 = f"TOP {ans[0]}", f"BOTTOM {ans[1]}"; dot = "  ·  "
                w1, wd, w2 = E.text_w(s1, 58), E.text_w(dot, 58), E.text_w(s2, 58); x0 = W / 2 - (w1 + wd + w2) / 2
                draw_text(c, s1, x0, PY + 2, 58, (255, 200, 50), stroke=0, shadow=False, align="left", a=a)
                draw_text(c, dot, x0 + w1, PY + 2, 58, WHITE, stroke=0, shadow=False, align="left", a=a)
                draw_text(c, s2, x0 + w1 + wd, PY + 2, 58, PINK, stroke=0, shadow=False, align="left", a=a)
                draw_text(c, "Did you get it?", W / 2, PY + 46, 34, WHITE, stroke=0, shadow=False, a=a)
        V.write(fr)
    return V.close(A)


def fit_split_cups(start=1, lo=24, hi=36, **kw):
    return start, split_cups(None, start, dry=True, **kw)


TEMPLATES = {"split_cups": {"fn": split_cups, "fit": fit_split_cups, "inspo": "in-20261125-j4w1", "engine": "engine2",
                            "desc": "Split-screen double shell game: zig-zag teal cups on top, candy-striped cups below, both rows move on the same beat with their own swaps and 3-cup rotations; numbers, rising ticks, ring reveal.",
                            "knobs": ["moves", "beat0", "beat1", "style (classic/candy/forest)", "start (top, bottom)", "ticks", "l1", "l2", "sfx"],
                            "title": "SPLIT BRAIN: can you track BOTH balls? 🧠 #shorts #challenge"}}
