from auto_bounce2 import *
"""Inspo in-20261205-lmyz (Bounce Theory): 'ONLY 1% CAN DO THIS - FREEZE THE BALL ON THE TARGET'.

White screen. A pink ball with a soft trail bounces fast inside a ring of 8 thick black bars that rotate slowly; a small
yellow target ring with a crosshair sits in the middle. Each attempt the ball suddenly freezes and gets graded by how
close it stopped: MISS (red), GOOD (blue), GREAT (green)... the last one lands dead centre: PERFECT! purple ribbon,
3 stars, confetti burst over pink concentric rings. Upbeat chiptune loop + grading jingles. Encourages people to
pause the video themselves (comment your result).

freeze_ball(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 21 s).
"""

FB_GRADES = [("MISS", (235, 70, 80)), ("GOOD", (80, 140, 240)), ("GREAT", (40, 180, 110)), ("PERFECT!", (130, 80, 220))]


def _fb_sq(f, d, v=0.5, duty=0.5):
    n = int(d * 44100); t = np.arange(n) / 44100
    return (np.where((t * f) % 1 < duty, 1.0, -1.0) * np.exp(-t * 9) * np.minimum(1, t * 3000) * v).astype(np.float32)


def freeze_ball(path, seed=1, text=True, dry=False, attempts=None, R=330.0, speed=1250.0, bars=8, spin=60.0, bpm=140,
                l0="ONLY 1% CAN DO THIS", l1="FREEZE THE BALL", l2="ON THE TARGET", ball=(240, 110, 170)):
    rng = np.random.default_rng(seed)
    if attempts is None:
        pool = ["MISS", "GOOD", "MISS", "GREAT", "GOOD", "MISS", "GREAT", "MISS", "GOOD", "GREAT", "MISS"]
        k = int(rng.integers(9, 12)); attempts = list(rng.permutation(pool)[:k]) + ["PERFECT!"]
    cx, cy = W / 2, 1060.0; rb = 26.0
    plan = []; t = 0.6
    for g in attempts:
        run = rng.uniform(0.8, 1.2); hold = 4.2 if g == "PERFECT!" else 0.75
        plan.append((t, run, hold, g)); t += run + hold
    total = t + 0.3
    if PREV: total = min(total, PREV)
    A = Audio(); V = Writer(path, dry); fr = Frame(); nf = int(total * FPS)
    # chiptune loop
    beat = 60.0 / bpm / 2; arp = [72, 76, 79, 84, 79, 76, 74, 77, 81, 86, 81, 77]
    for i in range(int(total / beat)):
        A.clip(i * beat, _fb_sq(E.midi(arp[i % len(arp)]), beat * 0.9, 0.09, 0.25), 44100)
        if i % 4 == 0: A.clip(i * beat, _fb_sq(E.midi(48 + (i // 16 % 2) * 5), beat * 1.8, 0.12), 44100)
    # trajectories: per attempt, a straight-ish bounce path that freezes at the planned distance
    paths = []
    for t0, run, hold, g in plan:
        target_d = {"MISS": rng.uniform(140, 260), "GOOD": rng.uniform(42, 62), "GREAT": rng.uniform(16, 26), "PERFECT!": 0.0}[g]
        a = rng.uniform(0, TAU); dirv = np.array([math.cos(a), math.sin(a)])
        stop = np.array([cx, cy]) + target_d * np.array([math.cos(a + 1.7), math.sin(a + 1.7)])
        # walk backwards from the stop point for `run` seconds, reflecting off the ring
        pts = [stop.copy()]; p = stop.copy(); d = -dirv; left = speed * run
        while left > 0:
            o = p - (cx, cy); b = o @ d; c_ = o @ o - (R - rb) ** 2; s = -b + math.sqrt(max(0.0, b * b - c_))
            if s >= left: p = p + d * left; pts.append(p.copy()); break
            p = p + d * s; pts.append(p.copy()); left -= s; n = (p - (cx, cy)) / np.linalg.norm(p - (cx, cy)); d = d - 2 * (d @ n) * n
        pts = pts[::-1]; seg = np.r_[0, np.cumsum([np.linalg.norm(pts[i + 1] - pts[i]) for i in range(len(pts) - 1)])]
        paths.append((np.array(pts), seg))
        bounces = [seg[i] / speed + t0 for i in range(1, len(pts) - 1)]
        for tb in bounces: A.tone(tb, 900, 0.12, 0.06, "pop")
        tf = t0 + run
        if g == "MISS": A.clip(tf, _fb_sq(220, 0.18, 0.3), 44100); A.clip(tf + 0.16, _fb_sq(160, 0.3, 0.3), 44100)
        elif g == "GOOD": A.note(tf, 76, 0.3, 0.4, "pluck"); A.note(tf + 0.1, 79, 0.25, 0.4, "pluck")
        elif g == "GREAT": A.note(tf, 76, 0.3, 0.4, "pluck"); A.note(tf + 0.08, 81, 0.3, 0.4, "pluck"); A.note(tf + 0.16, 84, 0.3, 0.5, "chime")
        else:
            A.chord(tf, 72, 0.3); A.tone(tf, 0, 0.3, 0.2, "pop")
            for q in range(8): A.note(tf + 0.15 + q * 0.07, 84 + [0, 4, 7, 12, 7, 12, 16, 19][q], 0.12, 0.3, "chime")
    conf = []
    def ball_at(i, u):
        pts, seg = paths[i]; L = seg[-1]; s = min(u * speed, L)
        j = min(np.searchsorted(seg, s, side="right") - 1, len(pts) - 2); k = (s - seg[j]) / max(seg[j + 1] - seg[j], 1e-9)
        return pts[j] + (pts[j + 1] - pts[j]) * k
    for f in range(nf):
        t = f / FPS
        i = max([q for q, pl in enumerate(plan) if pl[0] <= t], default=0); t0, run, hold, g = plan[i]
        u = max(0.0, t - t0); frozen = u >= run
        if g == "PERFECT!" and frozen and not conf:
            for _ in range(160):
                an = rng.uniform(0, TAU); sp_ = rng.uniform(300, 1300)
                conf.append([cx, cy, sp_ * math.cos(an), sp_ * math.sin(an) - 500, rng.uniform(0, TAU), rng.uniform(-9, 9),
                             [(255, 200, 40), (240, 90, 160), (90, 200, 255), (120, 220, 120), (170, 110, 240)][int(rng.integers(5))], rng.random() < 0.3])
        if conf and f % 3 == 0:
            for _ in range(3):
                conf.append([rng.uniform(0, W), -30, rng.uniform(-60, 60), rng.uniform(150, 400), rng.uniform(0, TAU), rng.uniform(-6, 6),
                             [(255, 200, 40), (240, 90, 160), (90, 200, 255), (120, 220, 120), (170, 110, 240)][int(rng.integers(5))], rng.random() < 0.45])
            conf[:] = [q for q in conf if q[1] < H + 40]
        for q in conf: q[0] += q[2] / FPS; q[1] += q[3] / FPS; q[3] = min(q[3] + 900 / FPS, 520); q[2] *= 0.985; q[4] += q[5] / FPS
        if dry: V.write(None); continue
        c = fr.c
        perfect_bg = g == "PERFECT!" and frozen
        fr.clear((255, 255, 255))
        if perfect_bg:
            for k in range(26, 0, -1):
                c.drawCircle(cx, cy, k * 70 + (t * 60) % 70, fill_paint((250, 200, 220) if k % 2 else (255, 230, 240)))
        # bars
        ang0 = math.radians(spin * t)
        for k in range(bars):
            a = ang0 + k * TAU / bars; half = TAU / bars * 0.28
            p1 = (cx + R * math.cos(a - half), cy + R * math.sin(a - half)); p2 = (cx + R * math.cos(a + half), cy + R * math.sin(a + half))
            c.drawLine(*p1, *p2, stroke_paint((20, 20, 24), 15))
            a2 = a + TAU / bars / 2
            for s in (-0.07, 0, 0.07):
                c.drawLine(cx + (R + 18) * math.cos(a2 + s - 0.02), cy + (R + 18) * math.sin(a2 + s - 0.02),
                           cx + (R + 30) * math.cos(a2 + s + 0.02), cy + (R + 30) * math.sin(a2 + s + 0.02), stroke_paint((200, 200, 205), 3))
        # target
        c.drawCircle(cx, cy, 34, fill_paint((255, 230, 120), 120)); c.drawCircle(cx, cy, 34, stroke_paint((240, 190, 40), 5))
        for k in range(4):
            a = k * math.pi / 2; c.drawLine(cx + 42 * math.cos(a), cy + 42 * math.sin(a), cx + 56 * math.cos(a), cy + 56 * math.sin(a), stroke_paint((60, 60, 60), 4))
        c.drawCircle(cx, cy, 5, fill_paint((60, 60, 60)))
        # ball + trail
        uu = min(u, run)
        for k in range(14, 0, -1):
            if uu - k * 0.012 < 0: continue
            q = ball_at(i, uu - k * 0.012); c.drawCircle(q[0], q[1], rb * (1 - k / 18), fill_paint(ball, int(110 * (1 - k / 15)) if not frozen else int(60 * (1 - k / 15))))
        p = ball_at(i, uu)
        c.drawCircle(p[0] + 3, p[1] + 5, rb, fill_paint((0, 0, 0), 40, blur=5))
        draw_sprite(c, sphere(tuple(int(v) for v in ball), 96, 0.7, 0.25), p[0], p[1], rb)
        if frozen and g != "PERFECT!":
            k = min(1.0, (u - run) / 0.15); c.drawCircle(p[0], p[1], rb + 10 + 20 * k, stroke_paint((255, 255, 255), 4, int(200 * (1 - k))))
        for x, y, vx, vy, a, _, col, star in conf:
            c.save(); c.translate(x, y); c.rotate(math.degrees(a))
            if star: c.drawPath(_fb_star(0, 0, 14), fill_paint(col)); c.drawPath(_fb_star(0, 0, 14), stroke_paint((60, 40, 20), 2))
            else: c.drawRect(skia.Rect(-7, -4, 7, 4), fill_paint(col))
            c.restore()
        if text:
            f_ = E._font(32); w0 = f_.measureText(l0) + 40
            c.drawRoundRect(skia.Rect(W / 2 - w0 / 2, 140, W / 2 + w0 / 2, 192), 26, 26, fill_paint((20, 20, 24)))
            draw_text(c, l0, W / 2, 178, 32, WHITE, stroke=0, shadow=False)
            _fb_two(c, l1, "BALL", 290, 96, (240, 90, 160), None)
            _fb_two(c, l2, "TARGET", 395, 96, (25, 25, 30), (255, 220, 90))
            if frozen or i > 0:
                gi, gp = (i, g) if frozen else (i - 1, plan[i - 1][3])
                col = dict(FB_GRADES)[gp]; k = min(1.0, (u - run) / 0.12) if frozen else 1.0
                if gp == "PERFECT!":
                    s_ = 1 + 0.3 * (1 - k)
                    c.save(); c.translate(W / 2, 610); c.scale(s_ * 1.25, s_ * 1.25)
                    rib = skia.Path(); rib.moveTo(-260, -48); rib.lineTo(260, -48); rib.lineTo(230, 0); rib.lineTo(260, 48); rib.lineTo(-260, 48); rib.lineTo(-230, 0); rib.close()
                    c.drawPath(rib, fill_paint((120, 80, 210))); c.drawPath(rib, stroke_paint((40, 20, 70), 5))
                    draw_text(c, "PERFECT!", 0, 26, 78, WHITE, stroke=8, shadow=False)
                    for q, dx in enumerate((-90, 0, 90)):
                        c.drawPath(_fb_star(dx, -88 - (12 if q == 1 else 0), 34), fill_paint((255, 205, 50))); c.drawPath(_fb_star(dx, -88 - (12 if q == 1 else 0), 34), stroke_paint((90, 60, 20), 3))
                    c.restore()
                else:
                    fw = E._font(58).measureText(gp) + 80; s_ = (1 + 0.3 * (1 - k)) * 1.2
                    c.save(); c.translate(W / 2, 500); c.scale(s_, s_)
                    c.drawRoundRect(skia.Rect(-fw / 2, -46, fw / 2, 46), 24, 24, fill_paint((255, 255, 255)))
                    c.drawRoundRect(skia.Rect(-fw / 2, -46, fw / 2, 46), 24, 24, stroke_paint((25, 25, 30), 5))
                    draw_text(c, gp, 0, 21, 58, col, stroke=0, shadow=False); c.restore()
        V.write(fr)
    return V.close(A)


def _fb_star(x, y, r):
    p = skia.Path()
    for k in range(10):
        rr = r if k % 2 == 0 else r * 0.45; a = -math.pi / 2 + k * math.pi / 5
        (p.moveTo if k == 0 else p.lineTo)(x + rr * math.cos(a), y + rr * math.sin(a))
    p.close(); return p


def _fb_two(c, line, hi, y, size, hicol, hibg):
    f = E._font(size); sp = f.measureText(" "); words = line.split(); tot = sum(f.measureText(w) for w in words) + sp * (len(words) - 1); x = W / 2 - tot / 2
    for w in words:
        ww = f.measureText(w)
        if w.upper() == hi.upper() and hibg: c.drawRoundRect(skia.Rect(x - 8, y - size * 0.82, x + ww + 8, y + size * 0.16), 8, 8, fill_paint(hibg))
        draw_text(c, w, x, y, size, hicol if w.upper() == hi.upper() else (25, 25, 30), stroke=0, shadow=False, align="left"); x += ww + sp


TEMPLATES = {"freeze_ball": {"fn": freeze_ball, "fit": None, "inspo": "in-20261205-lmyz", "engine": "engine2",
                             "desc": "White arcade challenge: pink ball bounces inside rotating black bars; it freezes each attempt and gets graded MISS/GOOD/GREAT by distance to the yellow target; last one is PERFECT! (ribbon, stars, confetti, pink rings). Chiptune loop + jingles. Makes viewers pause to try.",
                             "knobs": ["attempts (list of MISS/GOOD/GREAT/PERFECT!)", "R", "speed", "bars", "spin", "bpm", "ball (rgb)", "l0", "l1", "l2"],
                             "title": "Only 1% can freeze the ball on the target 🎯 pause it! #shorts #challenge"}}
