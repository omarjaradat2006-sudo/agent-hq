from auto_bounce2 import *
"""Inspo in-20261125-ht2t (Bounce Theory): 'ROCK PAPER SCISSORS - STAGE: TRIANGLE'.

105 little rocks, papers and scissors (35 each) start in three corner gangs of a glowing blue triangle on black.
Everyone chases the thing it beats and runs from the thing that beats it; touch = convert (rock smashes scissors,
scissors cut paper, paper wraps rock). The walls keep closing in ("WALLS CLOSING"), so the swarms crash into each other
harder and harder. Live tri-colour bar + counts under the arena, "ONLY 2 SCISSORS LEFT!" in red near the end,
then the arena dims and the winner's icon + green "WINS!" fills it.

rps_arena(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 20-34 s; fit_rps_arena finds a seed).
"""

STAGES = {"triangle": 3, "square": 4, "hexagon": 6, "circle": 40}
NAMES = ("ROCK", "PAPER", "SCISSORS")
BAR = ((150, 150, 156), (200, 222, 242), (236, 72, 72))
CX = W / 2
SCALE = {3: (1.0, 900.0), 4: (0.86, 820.0), 6: (0.76, 820.0), 40: (0.76, 820.0)}   # radius factor, centre y per stage


def _poly(sides, R, cy):
    a0 = -math.pi / 2 if sides % 2 else -math.pi / 2 + math.pi / sides
    return np.array([(CX + R * math.cos(a0 + TAU * k / sides), cy + R * math.sin(a0 + TAU * k / sides))
                     for k in range(sides)])


def _rock(seed, size=112):
    rng = np.random.default_rng(seed); s = skia.Surface(size, size); c = s.getCanvas(); c.clear(skia.Color(0, 0, 0, 0)); r = size / 2
    n = 9; ang = np.sort(rng.uniform(0, TAU, n)); rad = r * rng.uniform(0.72, 0.92, n)
    pts = [(r + rad[i] * math.cos(ang[i]), r + 0.86 * rad[i] * math.sin(ang[i]) + 4) for i in range(n)]
    sh = skia.GradientShader.MakeRadial((r * 0.7, r * 0.6), r * 1.4, [rgb((222, 220, 216)), rgb((158, 156, 152)), rgb((88, 86, 84))], [0, 0.5, 1])
    c.drawPath(polyline(pts, True), fill_paint((150, 150, 150), shader=sh))
    for i in range(0, n, 3):                                       # facet lines
        c.drawLine(r + rng.uniform(-6, 6), r + rng.uniform(-6, 6), *pts[i], stroke_paint((110, 108, 104), 2, 140))
    c.drawPath(polyline(pts, True), stroke_paint((70, 68, 66), 2.5, 200))
    return s.makeImageSnapshot()


def _paper(size=112):
    s = skia.Surface(size, size); c = s.getCanvas(); c.clear(skia.Color(0, 0, 0, 0))
    x0, y0, x1, y1, fo = 22, 10, 90, 102, 18
    body = polyline([(x0, y0), (x1 - fo, y0), (x1, y0 + fo), (x1, y1), (x0, y1)], True)
    c.drawPath(body, fill_paint((0, 0, 0), 90, blur=4))
    c.drawPath(body, fill_paint((250, 252, 255), shader=skia.GradientShader.MakeLinear([(x0, y0), (x1, y1)], [rgb((255, 255, 255)), rgb((214, 226, 240))])))
    c.drawPath(polyline([(x1 - fo, y0), (x1 - fo, y0 + fo), (x1, y0 + fo)], True), fill_paint((190, 202, 218)))
    for k in range(5): c.drawLine(x0 + 10, y0 + 32 + k * 12, x1 - (10 if k < 4 else 30), y0 + 32 + k * 12, stroke_paint((140, 150, 168), 3))
    c.drawPath(body, stroke_paint((150, 170, 196), 2))
    return s.makeImageSnapshot()


def _scissors(size=112):
    s = skia.Surface(size, size); c = s.getCanvas(); c.clear(skia.Color(0, 0, 0, 0)); m = size / 2
    for sg in (-1, 1):
        c.save(); c.translate(m, m + 6); c.rotate(sg * 24)
        c.drawPath(polyline([(-5, 0), (5, 0), (2, -50), (-1, -52)], True), fill_paint((210, 214, 222), shader=skia.GradientShader.MakeLinear([(-5, 0), (5, 0)], [rgb((240, 242, 248)), rgb((140, 146, 158))])))
        c.drawLine(0, 2, 0, 18, stroke_paint((210, 40, 40), 7))
        c.drawCircle(0, 32, 13, stroke_paint((214, 38, 44), 7)); c.drawCircle(0, 32, 13, stroke_paint((255, 120, 120), 2, 160))
        c.restore()
    c.drawCircle(m, m + 6, 4.5, fill_paint((90, 90, 100)))
    return s.makeImageSnapshot()


def rps_arena(path, seed=1, text=True, dry=False, n_each=35, r=20.0, stage="triangle", R0=520.0, shrink=0.62, shrink_secs=20.0,
              speed=140.0, chase=440.0, flee=420.0, l1="ROCK PAPER SCISSORS", l2=None, max_secs=34.0, hold=3.0):
    rng = np.random.default_rng(seed)
    if stage not in STAGES: stage = list(STAGES)[seed % len(STAGES)]
    sides = STAGES[stage]; l2 = l2 or f"STAGE: {stage.upper()}"; R0 *= SCALE[sides][0]; CY = SCALE[sides][1]
    n = 3 * n_each; typ = np.repeat(np.arange(3), n_each)
    corners = _poly(3, R0 * 0.55, CY)
    order = [0, 1, 2]                                   # rock top, paper bottom-left, scissors bottom-right (as the inspo)
    P = np.zeros((n, 2))
    for k in range(3):
        cxy = corners[[0, 2, 1][k]]; idx = np.where(typ == order[k])[0]
        a = rng.uniform(0, TAU, n_each); rr = np.sqrt(rng.uniform(0, 1, n_each)) * 120
        P[idx] = cxy + np.c_[rr * np.cos(a), rr * np.sin(a)]
    Vv = rng.normal(0, 40, (n, 2)); immune = np.zeros(n); popt = np.full(n, -9.0)
    rock_img = [_rock(seed * 10 + j) for j in range(4)]; rock_of = rng.integers(0, 4, n)
    imgs = (None, _paper(), _scissors())
    A = Audio(); V = Writer(path, dry); fr = Frame(); sub = 2; dt = 1 / (FPS * sub)
    last_snd = [-1.0, -1.0, -1.0]; end_t = None; f = 0; winner = None
    Rmin = math.sqrt(n * math.pi * r * r / 0.86 / (0.5 * sides * math.sin(TAU / sides)))
    while True:
        t = f / FPS
        R = max(Rmin, R0 * (1 - (1 - shrink) * min(1.0, t / shrink_secs)))
        poly = _poly(sides, R, CY)
        if end_t is None:
            for _ in range(sub):
                ts = t + _ * dt
                D = P[:, None, :] - P[None, :, :]; dist = np.hypot(D[..., 0], D[..., 1]) + np.eye(n) * 1e9
                prey = (typ[None, :] == (typ[:, None] + 2) % 3); pred = (typ[None, :] == (typ[:, None] + 1) % 3)
                dp = np.where(prey, dist, 1e9); dq = np.where(pred, dist, 1e9)
                ip = dp.argmin(1); iq = dq.argmin(1); hp = dp[np.arange(n), ip] < 1e8; hq = dq[np.arange(n), iq] < 300
                acc = rng.normal(0, 60, (n, 2))
                to = P[ip] - P; to /= np.linalg.norm(to, axis=1, keepdims=True) + 1e-6
                aw = P - P[iq]; aw /= np.linalg.norm(aw, axis=1, keepdims=True) + 1e-6
                acc += to * chase * (1 + 0.06 * ts) * hp[:, None] + aw * flee * max(0.3, 1 - 0.035 * ts) * hq[:, None] * (1 - dq[np.arange(n), iq, None] / 300).clip(0, 1)
                Vv += acc * dt; Vv *= 0.995
                vmax = speed * (1 + 0.04 * ts); sp_ = np.linalg.norm(Vv, axis=1, keepdims=True)
                Vv = np.where(sp_ > vmax, Vv / sp_ * vmax, Vv)
                P += Vv * dt
                # overlaps: push apart (no stacking), convert on contact
                ov = (dist < 2 * r)
                ii, jj = np.where(np.triu(ov, 1))
                if len(ii):
                    d = P[ii] - P[jj]; dl = np.hypot(d[:, 0], d[:, 1]) + 1e-6; push = ((2 * r - dl) / 2)[:, None] * d / dl[:, None]
                    np.add.at(P, ii, push * 0.8); np.add.at(P, jj, -push * 0.8)
                    dif = typ[ii] != typ[jj]
                    for a_, b_ in zip(ii[dif], jj[dif]):
                        ta, tb = typ[a_], typ[b_]
                        if ta == tb: continue
                        w, l_ = (a_, b_) if tb == (ta + 2) % 3 else (b_, a_)
                        if ts < immune[l_] or ts < immune[w]: continue
                        typ[l_] = typ[w]; immune[l_] = ts + 0.25; popt[l_] = ts
                        k = typ[w]
                        if ts - last_snd[k] > 0.06:
                            if k == 0: A.tone(ts, 95, 0.40, 0.25, "thud")
                            elif k == 1: A.tone(ts, 900, 0.22, 0.16, "whoosh")
                            else: A.tone(ts, 2400, 0.20, 0.06, "clack"); A.tone(ts + 0.05, 2900, 0.14, 0.05, "clack")
                            last_snd[k] = ts
                # walls (convex polygon): keep r inside every edge
                for e in range(sides):
                    a_, b_ = poly[e], poly[(e + 1) % sides]; ed = b_ - a_; nrm = np.array([ed[1], -ed[0]]) / np.hypot(*ed)
                    if np.dot(nrm, np.array([CX, CY]) - a_) < 0: nrm = -nrm
                    sd = (P - a_) @ nrm; m = sd < r
                    if m.any():
                        P[m] += (r - sd[m])[:, None] * nrm; vn = Vv[m] @ nrm
                        Vv[m] -= np.minimum(vn, 0)[:, None] * nrm * 1.6
            cnt = np.bincount(typ, minlength=3)
            if (cnt > 0).sum() == 1:
                end_t = t; winner = int(cnt.argmax())
                A.tone(t, 0, 0.3, 1.2, "crash"); A.chord(t + 0.1, 60 + 2 * winner, 0.26)
            elif t > max_secs:
                end_t = t; winner = int(cnt.argmax()); A.chord(t + 0.1, 60, 0.26)
        cnt = np.bincount(typ, minlength=3)
        if dry: V.write(None)
        else:
            c = fr.c; fr.clear((8, 9, 13), (5, 6, 9))
            pp = polyline([tuple(q) for q in poly], True)
            c.drawPath(pp, fill_paint((14, 17, 26)))
            c.drawPath(pp, stroke_paint((60, 170, 235), 16, 70, blur=10)); c.drawPath(pp, stroke_paint((70, 185, 240), 6))
            order_ = np.argsort(P[:, 1])
            for i in order_:
                u = t - popt[i]; s_ = 1 + (0.35 * (1 - u / 0.22) if 0 <= u < 0.22 else 0)
                img = rock_img[rock_of[i]] if typ[i] == 0 else imgs[typ[i]]
                draw_sprite(c, img, P[i, 0], P[i, 1], r * 1.32 * s_)
            if end_t is not None:
                u = t - end_t; a = min(1.0, max(0.0, (u - 0.4) / 0.5))
                if a > 0:
                    c.drawPath(pp, fill_paint((40, 42, 48), int(200 * a)))
                    img = rock_img[0] if winner == 0 else imgs[winner]
                    sc = 2.6 * (0.6 + 0.4 * min(1, a * 1.3))
                    draw_sprite(c, img, CX, CY - 40, 60 * sc, fill_paint((255, 255, 255), int(255 * a)))
                    draw_text(c, "WINS!", CX, CY + 160, 120, (110, 235, 120), stroke=12, a=int(255 * a))
            if text:
                title(c, l1, l2, 190, 76)
                y = 1250; x0, x1 = 70, 1010; acc_ = x0
                for k in range(3):
                    w_ = (x1 - x0) * cnt[k] / n
                    if w_ > 0: c.drawRect(skia.Rect(acc_, y, acc_ + w_, y + 26), fill_paint(BAR[k])); acc_ += w_
                for k, xc in enumerate((250, 540, 830)):
                    img = rock_img[0] if k == 0 else imgs[k]
                    draw_sprite(c, img, xc - 70, 1328, 34)
                    draw_text(c, f"{cnt[k]}", xc + 2, 1350, 66, WHITE, stroke=0, align="left")
                low = [k for k in range(3) if 0 < cnt[k] <= 3]
                if end_t is not None: msg, col = f"{NAMES[winner]} WINS!", (110, 235, 120)
                elif low and cnt.sum() - cnt[low[0]] > 0 and (cnt > 0).sum() > 1:
                    k = low[0]; msg, col = f"ONLY {cnt[k]} {NAMES[k]} LEFT!", (255, 80, 80)
                else: msg, col = ("WALLS CLOSING" if R > Rmin + 1 else "NO MORE ROOM!"), YELLOW
                draw_text(c, msg, W / 2, 1430, 54, col, stroke=6)
            V.write(fr)
        f += 1
        if end_t is not None and t - end_t > hold: break
    return V.close(A)


def fit_rps_arena(start=1, lo=20, hi=36, **kw):
    for s in range(start, start + 25):
        d = rps_arena(None, s, dry=True, **kw)
        if lo <= d <= hi: return s, d
    return start, d


TEMPLATES = {"rps_arena": {"fn": rps_arena, "fit": fit_rps_arena, "inspo": "in-20261125-ht2t", "engine": "engine2",
                           "desc": "105 rocks/papers/scissors chase what they beat and flee what beats them; touch converts; the arena walls close in; live bar + counts; winner icon + WINS!",
                           "knobs": ["n_each", "r", "stage (triangle/square/hexagon/circle)", "R0", "shrink", "shrink_secs", "speed", "chase", "flee", "l1", "l2"],
                           "title": "Rock Paper Scissors… but the walls are closing 😳 who wins? #shorts #satisfying"}}
