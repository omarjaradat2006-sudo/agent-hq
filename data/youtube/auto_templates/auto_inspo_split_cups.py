from auto_bounce2 import *
"""Inspo in-20261125-j4w1 (Bounce Theory): 'SPLIT BRAIN - TRACK BOTH BALLS AT ONCE'.

Split screen: a dark-teal top half and a dark-purple bottom half, each with three striped cups (turquoise/blue bands,
yellow zig-zag) and its own glowing ball (yellow top, pink bottom). Both balls are shown, 3-2-1 on the split line,
then both rows shuffle at the same time on DIFFERENT schedules (curved swaps, getting faster) for ~20 s. Freeze,
numbers 1-3, "TOP = ? BOTTOM = ?", then both answers lift: banner "TOP 3 • BOTTOM 1". Last frame ~ first (loops).

split_cups(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 28 s).
"""
from auto_inspo_cup_grid import _cup, _ball, _Shuffle, _steps, _ease

SPLIT_STYLES = {   # (top bg, bottom bg, cup palette, bands)
    "classic": ((6, 52, 58), (40, 16, 64), ((10, 60, 120), (40, 210, 220), (235, 255, 255)),
                [(0.3, (30, 110, 220), "band"), (0.55, (255, 215, 40), "zig"), (0.8, (30, 110, 220), "band")]),
    "candy": ((60, 14, 40), (14, 40, 70), ((120, 20, 50), (255, 110, 140), (255, 240, 245)),
              [(0.3, (255, 255, 255), "band"), (0.55, (255, 230, 60), "zig"), (0.8, (255, 255, 255), "band")]),
    "forest": ((10, 50, 30), (50, 30, 10), ((20, 80, 40), (90, 210, 120), (240, 255, 240)),
              [(0.35, (240, 200, 60), "zig"), (0.7, (20, 60, 30), "band")]),
}


def split_cups(path, seed=1, text=True, dry=False, swaps=22, shuffle_secs=20.0, d0=1.1, d1=0.6, style="classic",
               balls=((255, 214, 40), (255, 70, 170)), start=0, decide=3.0, l1="SPLIT BRAIN", l2="TRACK BOTH BALLS AT ONCE", sfx=False):
    rng = np.random.default_rng(seed)
    top_bg, bot_bg, pal, bands = SPLIT_STYLES.get(style, SPLIT_STYLES["classic"])
    cw, ch = 180.0, 200.0; xs = (250.0, 540.0, 830.0); base = (760.0, 1390.0)
    nb = [(0, 1), (1, 2), (0, 2)]
    T_SH = 3.4; T_DEC = T_SH + shuffle_secs + 0.3; T_REV = T_DEC + decide; total = T_REV + 2.6
    rows = []
    for k in range(2):
        st, win = _steps(rng, swaps + int(rng.integers(-2, 3)), T_SH + 0.25 * k, T_SH + shuffle_secs, nb, start, double_from=2.0, d0=d0, d1=d1, bias=0.55)
        rows.append((_Shuffle(3, st), st, win, [(x, base[k]) for x in xs]))
    A = Audio(); V = Writer(path, dry); fr = Frame()
    A.tone(0, E.midi(48), 0.10, total, "pad"); A.tone(0, E.midi(55), 0.06, total, "pad")
    X = A if sfx else Audio()   # sfx=False (default): no sound effects, only the soft music bed
    for tc in (0.7, 1.6, 2.5): X.tone(tc, 1500, 0.4, 0.12, "tick"); X.tone(tc + 0.5, 1100, 0.2, 0.08, "tick")
    X.tone(3.4, 1320, 0.3, 0.3, "chime"); X.tone(1.35, 110, 0.4, 0.35, "thud")
    for k, (_, st, _, _) in enumerate(rows):
        for t0, d, _ in st:
            X.tone(t0 + d * 0.15, 640 if k == 0 else 360, 0.24, 0.1, "clack")    # wooden clacks, top higher than bottom
            X.tone(t0 + d, 540 if k == 0 else 300, 0.2, 0.1, "clack")
    for j in range(int(decide)): X.tone(T_DEC + j, 1700, 0.35, 0.1, "tick")
    X.chord(T_REV + 0.2, 64, 0.22); X.tone(T_REV + 0.2, 0, 0.2, 1.3, "crash")
    names = ["TOP", "BOTTOM"]; ans = [r[2] + 1 for r in rows]
    nf = int(total * FPS)
    for f in range(nf):
        t = f / FPS
        if dry: V.write(None); continue
        c = fr.c
        c.drawRect(skia.Rect(0, 0, W, 960), skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, 0), (0, 960)], [rgb(mix(top_bg, (0, 0, 0), 0.4)), rgb(top_bg)])))
        c.drawRect(skia.Rect(0, 960, W, H), skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, 960), (0, H)], [rgb(bot_bg), rgb(mix(bot_bg, (0, 0, 0), 0.5))])))
        c.drawRect(skia.Rect(0, 954, W, 966), fill_paint((255, 255, 255), 200))
        for k, (S, st, win, slots) in enumerate(rows):
            c.drawOval(skia.Rect(80, base[k] - 40, W - 80, base[k] + 50), fill_paint((255, 255, 255), 16, blur=24))
            pos = S.where(t, slots, arc=0.22 if k == 0 else -0.22)
            lift = [0.0] * 3
            if t < 1.35: lift[start] = 120 * (1 - _ease((t - 0.85) / 0.5))
            if t >= T_REV: lift[S.final.index(win)] = 130 * _ease((t - T_REV - 0.1 * k) / 0.45)
            bx, by = pos[start]
            if lift[start] > 8: _ball(c, bx, by - 38, 38, balls[k], glow=min(1, lift[start] / 80) * (1 + 0.15 * math.sin(t * 9)))
            for i in sorted(range(3), key=lambda i: pos[i][1]):
                num = S.final[i] + 1 if T_DEC <= t and not (t >= T_REV and S.final[i] == win) else None
                _cup(c, pos[i][0], pos[i][1], cw, ch, pal, lift=lift[i], num=num, bands=bands)
        if text:
            title(c, l1, l2, 200, 80)
            if 0.7 <= t < T_SH + 0.4:
                n_ = "3" if t < 1.6 else "2" if t < 2.5 else "1" if t < 3.4 else "GO!"
                c.drawCircle(W / 2, 960, 92, fill_paint((0, 0, 0), 190)); c.drawCircle(W / 2, 960, 92, stroke_paint(YELLOW, 8))
                draw_text(c, n_, W / 2, 1000, 110 if n_ != "GO!" else 76, WHITE, stroke=0)
            if T_DEC <= t < T_REV + 0.2:
                c.drawRoundRect(skia.Rect(150, 900, 930, 1020), 60, 60, fill_paint((0, 0, 0), 200))
                draw_text(c, "TOP = ?   BOTTOM = ?", W / 2, 982, 64, YELLOW, stroke=0)
            if t >= T_REV + 0.2:
                a = int(255 * _ease((t - T_REV - 0.2) / 0.3))
                c.drawRoundRect(skia.Rect(110, 895, 970, 1025), 65, 65, fill_paint((20, 160, 90), int(a * 0.95)))
                draw_text(c, f"{names[0]} {ans[0]}  •  {names[1]} {ans[1]}", W / 2, 985, 72, WHITE, stroke=0, a=a)
                draw_text(c, "DID YOU GET BOTH?", W / 2, 862, 54, WHITE, stroke=6, a=a)
        V.write(fr)
    return V.close(A)


def fit_split_cups(start=1, lo=24, hi=34, **kw):
    return start, split_cups(None, start, dry=True, **kw)


TEMPLATES = {"split_cups": {"fn": split_cups, "fit": fit_split_cups, "inspo": "in-20261125-j4w1", "engine": "engine2",
                            "desc": "Split-screen double shell game: two rows of striped cups shuffle on different schedules; track both balls; numbers, reveal banner.",
                            "knobs": ["swaps", "shuffle_secs", "d0", "d1", "style (classic/candy/forest)", "balls", "start", "decide", "l1", "l2", "sfx (default off)"],
                            "title": "SPLIT BRAIN: can you track BOTH balls? 🧠 #shorts #challenge"}}
