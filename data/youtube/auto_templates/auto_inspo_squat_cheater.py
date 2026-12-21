from auto_bounce2 import *
"""Inspo in-20261219-02ek (Bounce Theory): 'SPOT THE CHEATER - 1 never squats all the way' (brain-test puzzle).

Cream notebook paper header ('BRAIN TEST #n', black 'SPOT THE' + yellow-highlighted 'CHEATER', red subtitle), an 8 x 10
coordinate grid (A-H, 1-10, yellow number strips) of identical side-view athletes in navy tracksuits, all squatting in sync
(1.0 s stand, 0.75 s down, 0.5 s hold, 0.75 s up, 0.5 s pause, three reps). One random cell only bends its knees a third of
the way. Tan wood floor with a dumbbell and a water bottle at the bottom. A friendly voice states the rule, a clock ticks, a
boing on every rep; at 12 s everybody stands still and a white box pops up: COMMENT THE COORDINATE / who's the cheater?
(the answer is never shown: it is the comment bait).

squat_cheater(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 15 s).
knobs: cheater ("C7" or None = random from seed), cols, rows, reps, suit (RGB tracksuit), cheat (cheater depth 0..1),
test_no (BRAIN TEST #), l1 / l2 (header words, l2 is highlighted), sub (subtitle), voice (True = narration).
"""

NAVY = (28, 40, 96); SKIN = (240, 190, 150)
LET = "ABCDEFGH"


def _ss(x): x = min(max(float(x), 0.0), 1.0); return x * x * (3 - 2 * x)


def _depth(t, t0, cyc):
    """0 standing .. 1 deepest. Cycle: 1.0 stand, .75 down, .5 hold, .75 up, .5 pause (scaled to cyc)."""
    if t < t0: return 0.0
    k = cyc / 3.5; u = ((t - t0) % cyc) / k
    if u < 1.0: return 0.0
    if u < 1.75: return _ss((u - 1.0) / 0.75)
    if u < 2.25: return 1.0
    if u < 3.0: return 1.0 - _ss((u - 2.25) / 0.75)
    return 0.0


def _athlete(c, x, y, d, S, suit, stripe=(240, 240, 245), jitter=0.0):
    """side-view athlete facing right, feet at (x, y); d = squat depth 0..1; S = scale (height ~ 78 S)."""
    sh_, th_, to_ = 21.0 * S, 21.0 * S, 25.0 * S
    phi = math.radians(8 + 112 * d)                  # knee flexion
    a = 0.36 * phi                                   # shin lean (forward)
    ank = np.array([x, y]); kn = ank + sh_ * np.array([math.sin(a), -math.cos(a)])
    b = phi - a; hip = kn + th_ * np.array([-math.sin(b), -math.cos(b)])
    lean = math.radians(4 + 52 * d)
    sho = hip + to_ * np.array([math.sin(lean), -math.cos(lean)])
    head = sho + 8.5 * S * np.array([math.sin(lean) * 0.8, -math.cos(lean) * 0.9 - 0.2])
    hand = sho + np.array([17 * S, (-2 - 3 * d) * S])
    sk = fill_paint(SKIN)
    def limb(p, q, w, col):
        c.drawLine(p[0], p[1], q[0], q[1], stroke_paint(col, w * S, 255))
    c.drawLine(ank[0] - 3 * S, ank[1], ank[0] + 8 * S, ank[1], stroke_paint((245, 245, 245), 5 * S))          # shoe
    limb(ank, kn, 6.2, suit); limb(kn, hip, 7.6, suit)                                                       # legs
    limb(hip, sho, 9.5, suit)                                                                                 # torso
    limb(ank + (0, -4 * S) * np.array([0, 1]) * 0 + (0, 0), ank + (0, 0), 1, suit)
    c.drawLine(kn[0], kn[1], hip[0], hip[1], stroke_paint(stripe, 1.6 * S))                                  # leg stripe
    limb(sho + (0, 1.5 * S), hand, 5.2, suit); c.drawCircle(hand[0], hand[1], 2.9 * S, sk)                  # arm
    c.drawCircle(head[0], head[1], 6.6 * S, sk)
    c.drawArc(skia.Rect(head[0] - 6.8 * S, head[1] - 7.2 * S, head[0] + 6.8 * S, head[1] + 5 * S), 180, 180, False, fill_paint((40, 30, 30)))  # hair
    c.drawCircle(head[0] + 3.0 * S, head[1] - 0.6 * S, 0.9 * S, fill_paint((30, 30, 30)))


def squat_cheater(path, seed=1, text=True, dry=False, cheater=None, cols=8, rows=10, reps=3, suit=NAVY, cheat=0.33, test_no=None,
                  l1="SPOT THE", l2="CHEATER", sub="1 never squats all the way", voice=True, cyc=4.0, t0=2.6, popup_at=None):
    rng = np.random.default_rng(seed)
    if cheater is None: cheater = f"{LET[int(rng.integers(cols))]}{int(rng.integers(1, rows + 1))}"
    cc = LET.index(cheater[0].upper()); cr = int(cheater[1:]) - 1
    test_no = test_no or int(rng.integers(12, 99))
    end_squat = t0 + reps * cyc
    pop = popup_at if popup_at is not None else end_squat
    total = pop + 3.6
    A = Audio(); V = Writer(path, dry); fr = Frame()
    for q in range(int(total * 2)): A.tone(q * 0.5, 2400 if q % 2 == 0 else 1900, 0.05, 0.03, "tick")
    for r_ in range(reps):
        tb = t0 + r_ * cyc; k = cyc / 3.5
        A.tone(tb + 1.0 * k, 520, 0.18, 0.25, "whoosh"); A.tone(tb + 1.75 * k, 150, 0.4, 0.4, "boing"); A.tone(tb + 1.75 * k, 80, 0.3, 0.25, "thud")
        A.tone(tb + 3.0 * k, 260, 0.3, 0.3, "boing"); A.tone(tb + 3.0 * k, 900, 0.1, 0.05, "pop")
    A.note(pop, 76, 0.22, 0.8, "chime"); A.note(pop + 0.08, 83, 0.2, 1.0, "chime"); A.tone(pop, 0, 0.18, 0.5, "whoosh")
    if voice and not dry:
        try:
            a1, sr = E.say(f"Spot the cheater! Eighty people are squatting. But one of them never squats all the way down.", speed=1.08); A.clip(0.2, a1, sr, 1.0)
            a2, sr = E.say("Comment the coordinate!", speed=1.08); A.clip(pop + 0.35, a2, sr, 1.0)
        except Exception as ex:
            print("voice skipped:", ex)
    nf = int(total * FPS)
    gx0, gy0 = 80.0, 385.0; cw, ch = 115.0, 104.0; gw, gh = cols * cw, rows * ch
    if dry:
        for _ in range(nf): V.write(None)
        return V.close(A)
    # static layers
    bg = skia.Surface(W, H); b = bg.getCanvas(); b.clear(rgb((248, 241, 222)))
    for yy in range(60, 380, 44): b.drawLine(0, yy, W, yy, stroke_paint((170, 200, 230), 2, 130, cap=False))
    b.drawLine(58, 0, 58, 380, stroke_paint((230, 110, 110), 3, 150, cap=False))
    # floor
    fy = gy0 + gh + 6
    b.drawRect(skia.Rect(0, fy, W, H), fill_paint((218, 164, 96)))
    pw = 110.0; ry = 0
    for yy in np.arange(fy, H, 70):
        b.drawLine(0, yy, W, yy, stroke_paint((150, 100, 50), 3, 200, cap=False))
        off = (ry % 2) * 220 + 60
        for xx in np.arange(off - 440, W + 440, 440): b.drawLine(xx, yy, xx, yy + 70, stroke_paint((150, 100, 50), 3, 200, cap=False))
        ry += 1
    b.drawRect(skia.Rect(0, fy, W, fy + 14), fill_paint((120, 80, 40), 120, blur=8))
    # dumbbell + bottle
    dy = fy + 120
    b.drawRect(skia.Rect(70, dy - 6, 170, dy + 6), fill_paint((70, 70, 78)))
    for xx in (58, 150): b.drawRoundRect(skia.Rect(xx, dy - 26, xx + 28, dy + 26), 6, 6, fill_paint((58, 58, 66)))
    b.drawRoundRect(skia.Rect(54, dy - 22, 66, dy + 22), 4, 4, fill_paint((95, 95, 105)))
    bx = 520; b.drawRoundRect(skia.Rect(bx, dy - 50, bx + 44, dy + 48), 12, 12, fill_paint((60, 190, 235)))
    b.drawRoundRect(skia.Rect(bx + 6, dy - 44, bx + 14, dy + 40), 4, 4, fill_paint((200, 240, 255), 160)); b.drawRect(skia.Rect(bx + 10, dy - 66, bx + 34, dy - 50), fill_paint((220, 60, 50)))
    # grid cells
    for r_ in range(rows):
        for q in range(cols):
            col = (205, 224, 246) if (q + r_) % 2 == 0 else (218, 233, 250)
            b.drawRect(skia.Rect(gx0 + q * cw, gy0 + r_ * ch, gx0 + (q + 1) * cw, gy0 + (r_ + 1) * ch), fill_paint(col))
    for q in range(cols + 1): b.drawLine(gx0 + q * cw, gy0, gx0 + q * cw, gy0 + gh, stroke_paint((150, 175, 210), 1.5, 255, cap=False))
    for r_ in range(rows + 1): b.drawLine(gx0, gy0 + r_ * ch, gx0 + gw, gy0 + r_ * ch, stroke_paint((150, 175, 210), 1.5, 255, cap=False))
    b.drawRect(skia.Rect(8, gy0 - 34, gx0, gy0 + gh), fill_paint((255, 226, 120))); b.drawRect(skia.Rect(gx0 + gw, gy0 - 34, W - 8, gy0 + gh), fill_paint((255, 226, 120)))
    b.drawRect(skia.Rect(gx0, gy0 - 34, gx0 + gw, gy0), fill_paint((255, 236, 150)))
    b.drawRect(skia.Rect(8, gy0 - 34, W - 8, gy0 + gh), stroke_paint((20, 20, 20), 4, cap=False))
    for q in range(cols): draw_text(b, LET[q], gx0 + (q + 0.5) * cw, gy0 - 9, 26, (30, 30, 30), stroke=0, shadow=False)
    for r_ in range(rows):
        for xx in (gx0 / 2 + 4, gx0 + gw + (W - 8 - gx0 - gw) / 2):
            draw_text(b, str(r_ + 1), xx, gy0 + (r_ + 0.5) * ch + 9, 26, (30, 30, 30), stroke=0, shadow=False)
    # header
    bx0, bw_ = 80, 250
    b.drawRoundRect(skia.Rect(bx0, 78, bx0 + bw_, 122), 8, 8, stroke_paint((210, 40, 50), 3, cap=False))
    draw_text(b, f"BRAIN TEST #{test_no}", bx0 + bw_ / 2, 110, 27, (210, 40, 50), stroke=0, shadow=False)
    f_ = E._font(86); w1 = f_.measureText(l1 + " "); w2 = f_.measureText(l2); x0 = (W - (w1 + w2)) / 2
    b.drawRoundRect(skia.Rect(x0 + w1 - 12, 150, x0 + w1 + w2 + 12, 250), 10, 10, fill_paint((255, 222, 70)))
    draw_text(b, l1 + " ", x0, 232, 86, (20, 20, 20), stroke=0, shadow=False, align="left"); draw_text(b, l2, x0 + w1, 232, 86, (20, 20, 20), stroke=0, shadow=False, align="left")
    draw_text(b, sub, W / 2, 312, 38, (210, 40, 50), stroke=0, shadow=False, bold=False)
    bgimg = bg.makeImageSnapshot()
    S = 0.98
    for f in range(nf):
        t = f / FPS; c = fr.c
        c.drawImage(bgimg, 0, 0)
        d_all = _depth(t, t0, cyc) if t < end_squat else 0.0
        d_ch = d_all * cheat
        for r_ in range(rows):
            for q in range(cols):
                x = gx0 + (q + 0.5) * cw - 4; y = gy0 + (r_ + 1) * ch - 9
                _athlete(c, x, y, d_ch if (q == cc and r_ == cr) else d_all, S, suit)
        if t >= pop:
            u = t - pop; sc = 1.0 + (0.08 * math.sin(min(1.0, u / 0.35) * math.pi) if u < 0.35 else 0.0) * 1.0
            sc *= min(1.0, 0.4 + 0.6 * _ss(u / 0.25)) if u < 0.25 else 1.0
            c.save(); c.translate(W / 2, gy0 + gh / 2); c.scale(sc, sc)
            rr = skia.Rect(-400, -100, 400, 100)
            c.drawRoundRect(rr.makeOffset(0, 8), 26, 26, fill_paint((0, 0, 0), 90, blur=10))
            c.drawRoundRect(rr, 26, 26, fill_paint((255, 255, 255))); c.drawRoundRect(rr, 26, 26, stroke_paint((30, 30, 30), 5, cap=False))
            draw_text(c, "COMMENT THE COORDINATE", 0, -6, 54, (205, 35, 50), stroke=0, shadow=False)
            draw_text(c, "who's the cheater?", 0, 54, 36, (60, 60, 70), stroke=0, shadow=False, bold=False)
            c.restore()
        V.write(fr)
    return V.close(A)


def fit_squat_cheater(start=1, lo=14, hi=38, **kw):
    return start, squat_cheater(None, start, dry=True, **kw)


TEMPLATES = {"squat_cheater": {"fn": squat_cheater, "fit": fit_squat_cheater, "inspo": "in-20261219-02ek", "engine": "engine2",
                               "desc": "Brain-test puzzle: 80 synced squatting athletes on an A-H x 1-10 grid, one random cell only squats a third of the way; voice states the rule, ticking clock, boing per rep, 'COMMENT THE COORDINATE' popup (answer never shown).",
                               "knobs": ["cheater (e.g. C7, default random)", "cols", "rows", "reps", "cheat (depth)", "suit (colour)", "test_no", "l1", "l2", "sub", "cyc"],
                               "title": "Spot the cheater 🏋️ only 1 never squats all the way #shorts #braintest"}}
