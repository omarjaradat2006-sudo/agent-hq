from auto_bounce2 import *
"""Inspo in-20261213-byc9 (Bounce Theory): 'PAUSE BEFORE THE EGG CRACKS - can you stop at 0 ms?' (built 2026-12-13 from the real reel).

Look (matched to the reel): dark warm room with a soft spotlight, a cartoon man on a wooden bench dropping eggs onto the
floor, white title + small orange question on top, and a dark reaction panel at the bottom with a colour bar
(red - yellow - green - yellow - red), a marker, the verdict (EARLY / TOO EARLY / TOO LATE / PERFECT) and a millisecond
readout. Every drop the picture "pauses" at a random moment: early = the egg hangs in the air, late = it already splatted.
The man reacts (meh / shades). The last drop is a near-perfect pause with confetti.

Sound: soft whoosh when the egg is dropped, a click when it pauses, a meter ding (low buzz for TOO EARLY/LATE, bright tink for
close, bell + sparkle for perfect), a wet splat with a short sizzle, warm low pad bed.

egg_pause(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 21 s).
Knobs: drops (5-9), fall (egg fall time, s), shirt/hat colours, l1/l2 title, final (ms of the last pause).
"""
import functools
from auto_inspo_sfx import _put, _whoosh, _pop, _bell, _sparkle, _chime, _tick, _thump, _hiss, _beep, _plastic


def _ease(u): u = min(1.0, max(0.0, u)); return u * u * (3 - 2 * u)
def _el(c, x, y, rx, ry, col, a=255): c.drawOval(skia.Rect(x - rx, y - ry, x + rx, y + ry), fill_paint(col, a))
def _rr(c, x0, y0, x1, y1, r, col, a=255, shader=None):
    p = fill_paint(col, a)
    if shader is not None: p.setShader(shader)
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x0, y0, x1, y1), r, r), p)


FLOOR = 1040.0; EGG_X0, EGG_Y0 = 372.0, 500.0; LAND_X = 640.0; LAND_Y = 1026.0
MAN_X, MAN_FEET = 240.0, 880.0


def _limb(c, a, b, d, col, w=34):
    c.drawPath(polyline([a, b, d]), stroke_paint(col, w))


def _man(c, t, mood, arm_t, shirt, hat, up=0.0):
    x, y = MAN_X, MAN_FEET
    # bench
    _rr(c, 70, y, 430, y + 38, 8, (120, 80, 44)); _rr(c, 70, y, 430, y + 10, 6, (150, 104, 60))
    for bx in (100, 380): _rr(c, bx - 14, y + 38, bx + 14, FLOOR + 6, 4, (92, 60, 34))
    # legs
    for s in (-1, 1):
        _rr(c, x + s * 24 - 22, y - 165, x + s * 24 + 22, y - 6, 10, (236, 232, 222))
        _el(c, x + s * 30, y - 4, 34, 15, (28, 24, 24))
    # left arm (waves or cheers)
    sh_l = (x - 66, y - 322); sh_r = (x + 66, y - 322)
    # torso
    c.drawPath(polyline([(x - 74, y - 330), (x + 74, y - 330), (x + 92, y - 128), (x - 92, y - 128)], True), fill_paint(shirt))
    c.drawPath(polyline([(x - 20, y - 332), (x + 20, y - 332), (x + 6, y - 270), (x - 6, y - 270)], True), fill_paint(mix(shirt, (0, 0, 0), 0.35)))
    c.drawRect(skia.Rect(x - 92, y - 140, x + 92, y - 126), fill_paint(mix(shirt, (0, 0, 0), 0.18)))
    for k in range(4): _el(c, x, y - 255 + k * 28, 5, 5, mix(shirt, (0, 0, 0), 0.4))
    if up > 0.5:
        wav = math.sin(t * 9) * 12
        _limb(c, sh_l, (x - 130, y - 400), (x - 140 + wav, y - 470), shirt); _el(c, x - 140 + wav, y - 480, 22, 22, (214, 160, 120))
    else:
        wav = math.sin(t * 7) * 28
        _limb(c, sh_l, (x - 128, y - 360), (x - 160 + wav * 0.4, y - 440 + wav * 0.3), shirt); _el(c, x - 160 + wav * 0.4, y - 452 + wav * 0.3, 22, 22, (214, 160, 120))
    # head
    hx, hy = x, y - 410
    _el(c, hx - 64, hy + 4, 14, 20, (200, 148, 108)); _el(c, hx + 64, hy + 4, 14, 20, (200, 148, 108))
    _el(c, hx, hy, 62, 68, (214, 160, 120))
    c.drawArc(skia.Rect(hx - 68, hy - 96, hx + 68, hy + 20), 180, 180, True, fill_paint(hat))
    _rr(c, hx - 68, hy - 44, hx + 68, hy - 22, 8, mix(hat, (0, 0, 0), 0.3))
    _el(c, hx - 18, hy - 78, 22, 9, mix(hat, (255, 255, 255), 0.3), 140)
    if mood in ("shades", "cool"):
        _rr(c, hx - 56, hy - 14, hx - 6, hy + 14, 10, (14, 14, 16)); _rr(c, hx + 6, hy - 14, hx + 56, hy + 14, 10, (14, 14, 16))
        c.drawLine(hx - 6, hy - 2, hx + 6, hy - 2, stroke_paint((14, 14, 16), 6))
        _el(c, hx - 40, hy - 6, 8, 3, (255, 255, 255), 130); _el(c, hx + 22, hy - 6, 8, 3, (255, 255, 255), 130)
    else:
        for s in (-1, 1):
            _el(c, hx + s * 28, hy - 4, 12, 13, (250, 250, 250)); _el(c, hx + s * 28 + (4 if mood == "meh" else 0), hy - 2, 6, 7, (20, 16, 14))
            c.drawLine(hx + s * 42, hy - 26 - (6 if mood == "meh" and s > 0 else 0), hx + s * 16, hy - 22, stroke_paint((50, 30, 20), 6))
    # nose, moustache, mouth
    _el(c, hx, hy + 16, 10, 9, (196, 140, 104))
    c.drawPath(polyline([(hx - 40, hy + 36), (hx - 10, hy + 26), (hx, hy + 30), (hx + 10, hy + 26), (hx + 40, hy + 36), (hx + 12, hy + 42), (hx - 12, hy + 42)], True), fill_paint((40, 26, 22)))
    if mood in ("cool", "shades"): c.drawArc(skia.Rect(hx - 24, hy + 34, hx + 24, hy + 66), 0, 180, False, stroke_paint((60, 30, 24), 7))
    elif mood == "meh": c.drawLine(hx - 14, hy + 56, hx + 14, hy + 52, stroke_paint((60, 30, 24), 7))
    else: c.drawArc(skia.Rect(hx - 20, hy + 40, hx + 20, hy + 62), 0, 180, False, stroke_paint((60, 30, 24), 6))
    # right arm (throwing arm): raised with egg, then drops
    if up > 0.5:
        hand = (x + 140, y - 470); _limb(c, sh_r, (x + 130, y - 400), (hand[0] - 10, hand[1] + 10), shirt)
        _el(c, hand[0] - 10, hand[1] + 0, 22, 22, (214, 160, 120)); return hand
    u = _ease(arm_t)
    hand = (EGG_X0 - 12 + (352 - EGG_X0 + 12) * u, EGG_Y0 + 20 + (650 - EGG_Y0 - 20) * u)
    elb = (x + 118 + 20 * u, y - 330 + 60 * u + 10)
    _limb(c, sh_r, elb, hand, shirt); _el(c, hand[0], hand[1] - 4, 22, 22, (214, 160, 120))
    return hand


def _egg(c, x, y, rot, glow=0.0, trail=0.0):
    if trail > 0:
        for k in range(1, 5):
            _el(c, x - 6 * k, y - 34 * k * trail, 10 - k, 14 - k, (255, 255, 255), int(30 * trail / k))
    if glow > 0:
        c.drawCircle(x, y, 48, skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeRadial((x, y), 48, [rgb((120, 220, 255), int(110 * glow)), rgb((120, 220, 255), 0)])))
    c.save(); c.translate(x, y); c.rotate(rot)
    p = skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeRadial((-5, -8), 24, [rgb((255, 255, 250)), rgb((236, 226, 206)), rgb((196, 182, 158))], [0, 0.6, 1]))
    c.drawOval(skia.Rect(-15, -20, 15, 20), p)
    c.restore()


def _splat(c, x, y, p, seed, t_age):
    e = _ease(p) ; rng = np.random.default_rng(seed)
    pts = []
    for k in range(16):
        a = TAU * k / 16; r = (1 + 0.28 * math.sin(a * 3 + seed) + 0.12 * math.cos(a * 5)) * 74 * e
        pts.append((x + math.cos(a) * r, y + math.sin(a) * r * 0.30))
    c.drawPath(polyline(pts, True), fill_paint((0, 0, 0), 70, blur=10))
    c.drawPath(polyline([(px, py - 4) for px, py in pts], True), fill_paint((250, 246, 236)))
    c.drawPath(polyline([(px, py - 4) for px, py in pts], True), stroke_paint((226, 216, 196), 3))
    _el(c, x + 6, y - 8, 30 * e, 22 * e, (255, 170, 30)); _el(c, x - 2, y - 14, 10 * e, 6 * e, (255, 236, 160), 230)
    for k in range(9):
        a = rng.uniform(0.15, 0.85) * math.pi; sp = rng.uniform(260, 520) * (1 if k % 2 else -1); vy = -rng.uniform(260, 520)
        px = x + sp * t_age * 0.55 * math.cos(a) * 0.6; py = y + vy * t_age + 1500 * t_age * t_age
        if py < y + 4 and t_age < 0.55: _el(c, px, py, 7 * (1 - t_age), 7 * (1 - t_age), (252, 248, 238))


def _panel(c, drop_i, drops, off_ms, label, col, shown_ms, mark_a):
    x0, x1, y0, y1 = 70.0, 1010.0, 1218.0, 1440.0
    _rr(c, x0, y0, x1, y1, 30, (14, 10, 8), 220); c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x0, y0, x1, y1), 30, 30), stroke_paint((70, 56, 46), 3))
    draw_text(c, f"DROP {drop_i}/{drops}", x0 + 46, y0 + 48, 28, GREY, stroke=0, align="left", shadow=False)
    draw_text(c, label, x0 + 46, y0 + 118, 62, col, stroke=0, align="left", shadow=False, maxw=520)
    sign = "+" if shown_ms > 0 else ("−" if shown_ms < 0 else "")
    txt = f"{sign}{abs(int(round(shown_ms)))} ms"
    f = E._font(62); wv = f.measureText(txt)
    draw_text(c, txt, x1 - 46 - wv, y0 + 118, 62, col, stroke=0, align="left", shadow=False)
    bx0, bx1, by = x0 + 46, x1 - 46, y0 + 154
    stops = [(235, 64, 56), (246, 140, 40), (244, 206, 52), (80, 210, 90), (244, 206, 52), (246, 140, 40), (235, 64, 56)]
    sh = skia.GradientShader.MakeLinear([(bx0, 0), (bx1, 0)], [rgb(s) for s in stops], [0, 0.17, 0.36, 0.5, 0.64, 0.83, 1.0])
    _rr(c, bx0, by, bx1, by + 14, 7, (255, 255, 255), 255, sh)
    for k, lab in ((0, "−1s"), (0.5, "0 ms"), (1, "+1s")):
        draw_text(c, lab, bx0 + (bx1 - bx0) * k, by + 52, 24, (170, 160, 150), stroke=0, shadow=False)
    if mark_a > 0:
        mx = (bx0 + bx1) / 2 + max(-1.0, min(1.0, off_ms / 1000.0)) * (bx1 - bx0) / 2
        c.drawLine(mx, by - 16, mx, by + 30, stroke_paint((255, 255, 255), 5, int(255 * mark_a)))
        c.drawPath(polyline([(mx - 13, by - 28), (mx + 13, by - 28), (mx, by - 10)], True), fill_paint((255, 255, 255), int(255 * mark_a)))


def _label(ms):
    a = abs(ms)
    if a <= 30: return "PERFECT", (96, 226, 110)
    if a < 350: return ("EARLY" if ms < 0 else "LATE"), (255, 170, 60)
    return ("TOO EARLY" if ms < 0 else "TOO LATE"), (255, 84, 72)


def egg_pause(path, seed=1, text=True, dry=False, drops=7, fall=0.85, shirt=(236, 186, 40), hat=(146, 26, 62), final=-8,
              l1="Pause Before the Egg Cracks!", l2="Can you actually stop at 0 ms?"):
    rng = np.random.default_rng(seed)
    drops = int(min(9, max(5, drops)))
    mags = [100, 150, 250, 300, 400, 500, 600, 350, 200]; rng.shuffle(mags)
    offs = [int(m * (1 if rng.random() < 0.5 else -1)) for m in mags[:drops - 1]] + [int(final)]
    for i in range(1, drops - 1):                    # no two same-side extremes in a row looks samey: alternate sides loosely
        if i % 2 == 0: offs[i] = abs(offs[i])
        else: offs[i] = -abs(offs[i])
    TR = 0.40; H = 0.80; TAIL = 0.55; start0 = 0.0
    sched = []; t = start0
    for i, o in enumerate(offs):
        sp = min(max(fall + o / 1000.0, 0.04), fall + 0.6)
        xl = fall if sp >= fall else fall + H
        xend = max(fall, sp) + H + TAIL + (0.4 if i == drops - 1 else 0)
        sched.append(dict(i=i, t0=t, off=o, sp=sp, xl=xl, dur=TR + xend)); t += TR + xend
    total = t + 0.3
    A = Audio(); V = Writer(path, dry); fr = Frame()
    A.tone(0, E.midi(43), 0.14, total, "pad"); A.tone(0, E.midi(50), 0.07, total, "pad")
    g = 2 * (LAND_Y - 14 - EGG_Y0) / fall ** 2
    for d in sched:
        t0 = d["t0"]; rel = t0 + TR; lab, _ = _label(d["off"]); ps = rel + d["sp"]
        _put(A, rel, _whoosh(0.5, 700, 1800, 0.4, seed=d["i"]), 0.22)
        _put(A, ps, _tick(2400, 0.08), 0.5); _put(A, ps, _beep(1320, 0.07), 0.12)
        if lab == "PERFECT":
            _put(A, ps + 0.12, _bell(1318.5, 2.4, 1.0), 0.32); _put(A, ps + 0.12, _sparkle(1.2, 2800, seed=4), 0.4); _chime(A, ps + 0.12, root=72, v=0.2)
        elif lab.startswith("TOO"):
            A.tone(ps + 0.1, 150, 0.26, 0.45, "boing"); _put(A, ps + 0.1, _thump(70, 0.3), 0.4)
        else:
            _put(A, ps + 0.1, _bell(880 if d["off"] < 0 else 740, 0.9, 0.7), 0.2); A.note(ps + 0.1, 70 if d["off"] < 0 else 66, 0.12, 0.5, "chime")
        tl = rel + d["xl"]
        _put(A, tl, _pop(130, 0.3, seed=d["i"] + 3), 0.55); _put(A, tl + 0.02, _plastic(480, 0.12), 0.25)
        _put(A, tl + 0.12, _hiss(0.7, 5600, seed=d["i"]), 0.05)
    if PREV: total = min(total, PREV)
    shown = dict(label="GET READY", col=(200, 190, 180), ms=0.0, off=0, mark=0.0, idx=1)
    for f in range(int(total * FPS)):
        t = f / FPS
        if dry: V.write(None); continue
        d = next((s for s in reversed(sched) if t >= s["t0"]), sched[0])
        tau = t - d["t0"]; x = tau - TR
        sp, xl = d["sp"], d["xl"]
        if x < 0: s = -1.0
        elif x < sp: s = x
        elif x < sp + H: s = sp
        else: s = x - H
        frozen = (x >= sp) and (x < sp + H)
        lab, col = _label(d["off"])
        after = x >= sp
        # panel state: previous result until the pause
        if after:
            k = _ease((x - sp) / 0.25); shown = dict(label=lab, col=col, ms=d["off"] * k, off=d["off"], mark=min(1, (x - sp) / 0.12), idx=d["i"] + 1)
        elif d["i"] == 0:
            shown = dict(label="GET READY", col=(200, 190, 180), ms=0.0, off=0, mark=0.0, idx=1)
        else:
            pv = sched[d["i"] - 1]; pl, pc = _label(pv["off"]); shown = dict(label=pl, col=pc, ms=pv["off"], off=pv["off"], mark=1.0, idx=d["i"] + 1)
        # background
        fr.clear((22, 15, 11), (10, 7, 6)); c = fr.c
        c.drawCircle(560, 780, 780, skia.Paint(Shader=skia.GradientShader.MakeRadial((560, 760), 780, [rgb((120, 78, 40), 70), rgb((120, 78, 40), 0)])))
        c.drawRect(skia.Rect(0, FLOOR, W, H), fill_paint((12, 9, 8), shader=skia.GradientShader.MakeLinear([(0, FLOOR), (0, H)], [rgb((44, 30, 20)), rgb((8, 6, 5))])))
        c.drawLine(0, FLOOR, W, FLOOR, stroke_paint((70, 50, 34), 3))
        c.drawOval(skia.Rect(LAND_X - 190, FLOOR - 26, LAND_X + 190, FLOOR + 40), fill_paint((255, 200, 120), 26, blur=24))
        mood = "neutral"
        if after and lab.startswith("TOO EARLY"): mood = "meh"
        elif after and lab == "EARLY": mood = "meh"
        elif after: mood = "shades"
        up = 1.0 if (after and lab == "PERFECT" and x > sp + 0.1) else 0.0
        hand_up = d["i"] > -1 and x < 0
        arm_t = 0.0 if x < 0 else min(1.0, x / 0.3)
        if up > 0.5: hand = _man(c, t, mood, arm_t, shirt, hat, up=1.0)
        else: hand = _man(c, t, mood, arm_t, shirt, hat)
        # egg
        if s < 0:
            _egg(c, EGG_X0 + math.sin(t * 6) * 1.5, EGG_Y0 - 6, -12 + math.sin(t * 5) * 4)
        elif x < xl:
            ss = min(s, fall); u = ss / fall
            ex = EGG_X0 + (LAND_X - EGG_X0) * u; ey = EGG_Y0 + 0.5 * g * ss * ss
            sw = math.sin((x - sp) * 40) * 2 if frozen else 0
            c.drawOval(skia.Rect(LAND_X - 20 * (0.3 + u), FLOOR - 6, LAND_X + 20 * (0.3 + u), FLOOR + 6), fill_paint((0, 0, 0), int(120 * u)))
            _egg(c, ex + sw, ey, u * 540, glow=1.0 if frozen else 0.0, trail=0.0 if frozen else min(1.0, u * 1.2))
        # splat: landed?
        if x >= xl:
            sprog = min(1.0, (x - xl) / 0.16)
            _splat(c, LAND_X + 10, LAND_Y, sprog, d["i"] * 7 + 3, max(0.0, x - xl))
        elif s >= fall - 1e-9 and x >= 0 and not frozen and sp >= fall:
            pass
        # frozen egg that landed at/after pause (late): splat is drawn above since xl<=x
        # pause icon + vignette
        if frozen or (after and x < sp + H + 0.15):
            pa = _ease((x - sp) / 0.12) * (1 - _ease((x - sp - H) / 0.15))
            if pa > 0.02:
                c.drawRect(skia.Rect(0, 0, W, H), fill_paint((0, 0, 0), int(60 * pa)))
                _rr(c, 905, 300, 1005, 400, 22, (255, 255, 255), int(230 * pa)); _rr(c, 931, 322, 947, 378, 5, (20, 20, 20), int(255 * pa)); _rr(c, 963, 322, 979, 378, 5, (20, 20, 20), int(255 * pa))
        # confetti on perfect
        if lab == "PERFECT" and d["i"] == drops - 1 and after:
            ca = x - sp; r2 = np.random.default_rng(11)
            for k in range(90):
                a = r2.uniform(0, TAU); v = r2.uniform(200, 900); px = LAND_X + math.cos(a) * v * ca * 0.7; py = LAND_Y - 120 + math.sin(a) * v * ca * 0.7 + 900 * ca * ca
                if 0 <= px <= W and py < 1210: _rr(c, px - 6, py - 4, px + 6, py + 4, 2, hsv(r2.uniform(0, 1), 0.8, 1.0), int(255 * max(0, 1 - ca / 1.6)))
        if text:
            draw_text(c, l1, W / 2, 150, 60, WHITE, stroke=0, shadow=False); draw_text(c, l2, W / 2, 210, 38, (255, 178, 70), stroke=0, shadow=False, bold=False)
        _panel(c, min(shown["idx"], drops), drops, shown["off"], shown["label"], shown["col"], shown["ms"], shown["mark"])
        V.write(fr)
    return V.close(A)
