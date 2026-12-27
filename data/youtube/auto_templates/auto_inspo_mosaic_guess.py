from auto_bounce2 import *
import functools
"""Inspo in-20261213-dvbp (Bounce Theory): 'GUESS THE ANIMAL BEFORE 8,192' (built 2026-12-13 from the real reel).

Look (matched to the reel): soft grey studio background, a dark glossy slab seen from above at an angle, a big white
counter that doubles (2, 4, 8 ... 8,192). Every doubling a new batch of shaded balls drops onto the slab and bounces; the
balls are coloured like a hidden picture (an animal head on a blue backdrop) so it slowly resolves out of the mess. After
a tense hold at the last count the camera flattens, the balls melt into the clean picture and a "send this to someone"
line shows, then the slab clears and it loops.

Sound: a pop + rising chime per doubling, a rain of plastic ticks as the new balls land, a whoosh when the camera
flattens, a glassy bell + sparkle on the reveal, soft pad bed.

mosaic_guess(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 19-22 s).
Knobs: animal (None = by seed: cat, dog, panda, bear, fox, pig, frog, owl), top (levels, 13 = 8,192 balls), pace (hold per
doubling), elev, hue/bg, l1/l2 title, cta line.
"""
from auto_inspo_sfx import _put, _whoosh, _plastic, _pop, _bell, _sparkle, _chime, _thump

ANIMALS = ["cat", "dog", "panda", "bear", "fox", "pig", "frog", "owl"]
BLUE_BG = ((28, 40, 118), (14, 20, 70))


def _ease(u): u = min(1.0, max(0.0, u)); return u * u * (3 - 2 * u)


# ------------------------------------------------------------------ the hidden pictures (base canvas 1000x680)
def _el(c, x, y, rx, ry, col, a=255): c.drawOval(skia.Rect(x - rx, y - ry, x + rx, y + ry), fill_paint(col, a))
def _poly(c, pts, col, a=255): c.drawPath(polyline(pts, True), fill_paint(col, a))
def _ln(c, p, q, col, w): c.drawLine(p[0], p[1], q[0], q[1], stroke_paint(col, w))


def _eyes(c, y, dx, r, kind, col=(25, 20, 18)):
    for s in (-1, 1):
        x = 500 + s * dx
        if kind == "big":
            _el(c, x, y, r, r * 1.15, (200, 208, 70)); _el(c, x, y, r * 0.38, r * 1.0, (10, 10, 10)); _el(c, x - r * 0.25, y - r * 0.35, r * 0.2, r * 0.2, (255, 255, 255))
        else:
            _el(c, x, y, r, r, col); _el(c, x - r * 0.3, y - r * 0.3, r * 0.32, r * 0.32, (255, 255, 255))


def _picture(c, kind):
    g = skia.GradientShader.MakeLinear([(0, 0), (0, 680)], [rgb(BLUE_BG[0]), rgb(BLUE_BG[1])])
    c.drawRect(skia.Rect(0, 0, 1000, 680), skia.Paint(Shader=g))
    if kind == "cat":
        for s in (-1, 1):
            _poly(c, [(500 + s * 285, 330), (500 + s * 265, 70), (500 + s * 100, 190)], (186, 140, 90))
            _poly(c, [(500 + s * 245, 290), (500 + s * 238, 135), (500 + s * 140, 205)], (228, 140, 150))
        _el(c, 500, 390, 310, 270, (192, 146, 96))
        for k in range(3): _ln(c, (500 + (k - 1) * 70, 140), (500 + (k - 1) * 60, 235), (120, 78, 44), 26)
        for s in (-1, 1):
            for k in range(2): _ln(c, (500 + s * 300, 330 + k * 60), (500 + s * 215, 345 + k * 55), (120, 78, 44), 24)
        _el(c, 500, 490, 135, 90, (238, 224, 204))
        _eyes(c, 370, 115, 52, "big")
        _poly(c, [(466, 440), (534, 440), (500, 478)], (228, 128, 140))
        _ln(c, (500, 478), (500, 515), (90, 60, 50), 8); _ln(c, (500, 515), (462, 535), (90, 60, 50), 8); _ln(c, (500, 515), (538, 535), (90, 60, 50), 8)
        for s in (-1, 1):
            for k in range(3): _ln(c, (500 + s * 120, 480 + k * 18), (500 + s * 300, 450 + k * 44), (250, 250, 250), 5)
    elif kind == "dog":
        _el(c, 500, 380, 270, 255, (178, 122, 72))
        for s in (-1, 1):
            _el(c, 500 + s * 290, 400, 105, 220, (104, 66, 38)); _el(c, 500 + s * 285, 380, 80, 190, (126, 82, 48))
        _el(c, 500, 395, 90, 205, (240, 228, 208), 255)
        _el(c, 500, 480, 165, 120, (240, 228, 208))
        _eyes(c, 345, 112, 36, "dot")
        for s in (-1, 1): _ln(c, (500 + s * 150, 292), (500 + s * 80, 308), (90, 56, 30), 12)
        _el(c, 500, 440, 70, 48, (30, 26, 28)); _el(c, 480, 428, 16, 9, (255, 255, 255), 200)
        _ln(c, (500, 485), (500, 530), (80, 50, 40), 8)
        _poly(c, [(450, 530), (550, 530), (540, 600), (500, 625), (460, 600)], (236, 112, 130))
    elif kind == "panda":
        for s in (-1, 1): _el(c, 500 + s * 215, 160, 90, 90, (28, 28, 32))
        _el(c, 500, 380, 305, 265, (244, 244, 242))
        for s in (-1, 1):
            c.save(); c.translate(500 + s * 125, 350); c.rotate(-s * 22); _el(c, 0, 0, 78, 108, (28, 28, 32)); c.restore()
            _el(c, 500 + s * 120, 352, 26, 26, (245, 245, 245)); _el(c, 500 + s * 120, 356, 12, 12, (15, 15, 15))
        _el(c, 500, 465, 52, 36, (28, 28, 32))
        _ln(c, (500, 495), (500, 530), (28, 28, 32), 8); _ln(c, (500, 530), (455, 552), (28, 28, 32), 8); _ln(c, (500, 530), (545, 552), (28, 28, 32), 8)
    elif kind == "bear":
        for s in (-1, 1): _el(c, 500 + s * 225, 165, 88, 88, (120, 76, 46)); _el(c, 500 + s * 225, 172, 48, 48, (196, 150, 108))
        _el(c, 500, 385, 300, 265, (136, 90, 54))
        _el(c, 500, 485, 150, 108, (206, 164, 120))
        _eyes(c, 340, 125, 30, "dot")
        _el(c, 500, 450, 56, 38, (36, 28, 26)); _ln(c, (500, 485), (500, 525), (60, 40, 34), 8)
        _ln(c, (500, 525), (455, 545), (60, 40, 34), 8); _ln(c, (500, 525), (545, 545), (60, 40, 34), 8)
    elif kind == "fox":
        for s in (-1, 1):
            _poly(c, [(500 + s * 300, 320), (500 + s * 250, 40), (500 + s * 85, 200)], (230, 112, 34))
            _poly(c, [(500 + s * 250, 270), (500 + s * 238, 105), (500 + s * 140, 205)], (40, 30, 28))
        _el(c, 500, 370, 290, 245, (232, 120, 40))
        for s in (-1, 1): _poly(c, [(500 + s * 290, 380), (500 + s * 40, 470), (500 + s * 100, 610), (500 + s * 230, 560)], (250, 244, 236))
        _poly(c, [(500, 625), (390, 470), (610, 470)], (250, 244, 236))
        _eyes(c, 345, 118, 24, "dot")
        for s in (-1, 1): _ln(c, (500 + s * 170, 310), (500 + s * 85, 335), (60, 36, 24), 11)
        _el(c, 500, 565, 40, 28, (28, 24, 24))
    elif kind == "pig":
        for s in (-1, 1): _poly(c, [(500 + s * 290, 290), (500 + s * 230, 85), (500 + s * 100, 200)], (226, 130, 148))
        _el(c, 500, 385, 295, 265, (244, 166, 178))
        _eyes(c, 330, 125, 30, "dot")
        _el(c, 500, 460, 125, 95, (232, 128, 148));
        for s in (-1, 1): _el(c, 500 + s * 42, 460, 22, 34, (120, 52, 70))
    elif kind == "frog":
        _el(c, 500, 430, 340, 215, (92, 182, 70))
        for s in (-1, 1):
            _el(c, 500 + s * 170, 220, 110, 105, (104, 196, 80)); _el(c, 500 + s * 170, 225, 82, 80, (252, 252, 240)); _el(c, 500 + s * 170, 230, 36, 46, (14, 14, 14))
            _el(c, 500 + s * 160, 205, 12, 12, (255, 255, 255)); _el(c, 500 + s * 40, 385, 12, 9, (40, 100, 30))
        _el(c, 500, 480, 250, 90, (130, 214, 104), 255)
        c.drawPath(polyline([(260, 470), (400, 540), (600, 540), (740, 470)]), stroke_paint((40, 100, 40), 12))
        for s in (-1, 1): _el(c, 500 + s * 215, 520, 36, 22, (240, 120, 130), 220)
    elif kind == "owl":
        for s in (-1, 1): _poly(c, [(500 + s * 270, 200), (500 + s * 230, 45), (500 + s * 120, 130)], (110, 76, 44))
        _el(c, 500, 370, 285, 300, (140, 100, 62)); _el(c, 500, 480, 150, 160, (226, 198, 150))
        for k in range(4): c.drawArc(skia.Rect(430 + (k % 2) * 80, 460 + (k // 2) * 80, 500 + (k % 2) * 80, 520 + (k // 2) * 80), 20, 140, False, stroke_paint((140, 100, 62), 8))
        for s in (-1, 1):
            _el(c, 500 + s * 125, 300, 112, 112, (236, 212, 170)); _el(c, 500 + s * 125, 300, 70, 70, (244, 184, 40)); _el(c, 500 + s * 125, 300, 34, 34, (12, 12, 12)); _el(c, 500 + s * 140, 280, 10, 10, (255, 255, 255))
        _poly(c, [(465, 380), (535, 380), (500, 455)], (236, 130, 40))


@functools.lru_cache(maxsize=16)
def _pic_cells(kind, cols, rows):
    s = skia.Surface(cols, rows); c = s.getCanvas(); c.scale(cols / 1000.0, rows / 680.0); _picture(c, kind)
    return np.array(s.makeImageSnapshot().toarray())[:, :, [2, 1, 0]]


@functools.lru_cache(maxsize=4)
def _pic_img(kind):
    s = skia.Surface(1000, 680); c = s.getCanvas(); _picture(c, kind); return s.makeImageSnapshot()


def _order(top):
    """Hierarchical cell order: first 2 balls split the slab in x, first 4 in x and y, first 8 again ... returns cols, rows, cx, cy."""
    cb, rb = (top + 1) // 2, top // 2; cols, rows = 1 << cb, 1 << rb; N = 1 << top
    i = np.arange(N); x = np.zeros(N, int); y = np.zeros(N, int)
    for j in range(cb): x |= ((i >> (2 * j)) & 1) << (cb - 1 - j)
    for j in range(rb): y |= ((i >> (2 * j + 1)) & 1) << (rb - 1 - j)
    return cols, rows, (x + cols // 4) % cols, (y + rows // 4) % rows


def _q(v, n=7): return (np.round(np.asarray(v, float) / 255 * (n - 1)) * 255 / (n - 1)).astype(int)


def mosaic_guess(path, seed=1, text=True, dry=False, animal=None, top=13, pace=1.25, Pw=1000.0, Ph=680.0, elev=58.0,
                 l1="GUESS THE ANIMAL", l2=None, cta="Send this to someone who deserves it.", bg=((176, 176, 184), (64, 64, 72))):
    rng = np.random.default_rng(seed)
    kind = animal or ANIMALS[seed % len(ANIMALS)]
    top = int(min(13, max(8, float(top)))); N = 1 << top   # float(): the menu can hand "12" over as text
    if l2 is None: l2 = f"BEFORE {N:,}"
    cols, rows, cxi, cyi = _order(top)
    img = _pic_cells(kind, cols, rows)
    col_i = img[cyi, cxi].astype(float)
    col_i *= (1 + rng.uniform(-0.07, 0.07, (N, 1))); col_i = np.clip(col_i, 0, 255)
    cq = _q(col_i)                                  # quantised colours (few distinct -> fast batches)
    gx = (cxi + 0.5) / cols * Pw - Pw / 2; gy = (cyi + 0.5) / rows * Ph - Ph / 2
    lev = np.maximum(1, np.floor(np.log2(np.maximum(np.arange(N), 1))).astype(int) + 1)
    lev[1] = 1
    holds = [1.25, 1.05, 1.0, 0.95, 0.9] + [0.82] * 20
    starts = {}; t = 0.0
    for k in range(1, top + 1): starts[k] = t; t += holds[k - 1] * pace
    t_end = t + 1.2 * pace                        # tense hold on the last count
    t_flat = 1.0; t_cta = 2.6; t_reset = 0.7
    total = t_end + t_flat + t_cta + t_reset
    ta = np.array([starts[l] for l in lev]) + rng.uniform(0.0, 0.40, N) * (lev > 1) - 0.18 * (lev == 1)
    rmax = 50.0
    rk = {k: min(rmax, 0.40 * math.sqrt(Pw * Ph / (1 << k))) for k in range(0, top + 1)}; rk[0] = rk[1]
    A = Audio(); V = Writer(path, dry); fr = Frame()
    A.tone(0, E.midi(45), 0.13, total, "pad"); A.tone(0, E.midi(52), 0.08, total, "pad")
    scale_ = [0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24, 26, 28]
    for k in range(1, top + 1):
        ts = starts[k]; nn = 1 << (k - 1)
        _put(A, ts, _pop(150 + 12 * k, 0.22, seed=k), 0.5)
        A.note(ts, 60 + scale_[k - 1], 0.16, 0.7, "chime")
        for j in range(int(min(18, 3 + nn // 3 if k > 1 else 2))):
            tt_ = ts + 0.28 + rng.uniform(0, 0.55)
            _put(A, tt_, _plastic(900 + rng.uniform(0, 700) + 25 * k, 0.1), 0.10 + 0.05 * rng.random())
    tr = t_end
    _put(A, tr - 0.1, _whoosh(0.9, 400, 3000, 0.4, seed=3), 0.5)
    _put(A, tr + t_flat * 0.8, _bell(1046.5, 2.6, 1.0), 0.30); _put(A, tr + t_flat * 0.8, _sparkle(1.2, 2600, seed=2), 0.35)
    _chime(A, tr + t_flat * 0.8, root=72, v=0.22)
    _put(A, tr + t_flat * 0.8, _thump(80, 0.3), 0.5)
    sin_e0 = math.sin(math.radians(elev)); cos_e0 = math.cos(math.radians(elev))
    for f in range(int(total * FPS)):
        t = f / FPS
        if dry: V.write(None); continue
        # camera flatten + reveal
        u = _ease((t - t_end) / t_flat) if t >= t_end else 0.0
        back = _ease((t - (total - t_reset)) / t_reset)
        u = u * (1 - back)
        e = math.radians(elev + (90 - elev) * u); se, ce = math.sin(e), math.cos(e)
        cx, cy = W / 2, 1090 - 70 * u
        fr.clear(bg[0], bg[1]); c = fr.c
        # ground reflection hint
        pf = ce / cos_e0 if cos_e0 else 0
        def P(x, y, z=0.0):
            s = 1 + y * 0.00048 * pf
            return cx + x * s, cy + y * se * s - z * ce * s, s
        hw, hh = Pw / 2 * 1.04, Ph / 2 * 1.07; th = 34.0 * ce
        q = [P(-hw, -hh), P(hw, -hh), P(hw, hh), P(-hw, hh)]
        c.drawOval(skia.Rect(cx - hw * 1.1, q[3][1] - 20, cx + hw * 1.1, q[3][1] + th + 70), fill_paint((0, 0, 0), 70, blur=26))
        if th > 1:
            c.drawPath(polyline([q[3][:2], q[2][:2], (q[2][0], q[2][1] + th), (q[3][0], q[3][1] + th)], True),
                       fill_paint((70, 72, 82), shader=skia.GradientShader.MakeLinear([(0, q[3][1]), (0, q[3][1] + th)], [rgb((150, 152, 164)), rgb((46, 48, 56))])))
        c.drawPath(polyline([p[:2] for p in q], True), fill_paint((20, 22, 30), shader=skia.GradientShader.MakeLinear(
            [(0, q[0][1]), (0, q[3][1])], [rgb((38, 40, 52)), rgb((14, 15, 20))])))
        c.drawPath(polyline([p[:2] for p in q], True), stroke_paint((120, 124, 140), 3, 160))
        c.drawPath(polyline([q[0][:2], (q[0][0] + (q[1][0] - q[0][0]) * 0.45, q[0][1]), (q[3][0] + (q[2][0] - q[3][0]) * 0.2, q[3][1]), q[3][:2]], True),
                   fill_paint((255, 255, 255), 16))
        # level / counter
        k = 1
        while k < top and t >= starts[k + 1]: k += 1
        kr = k
        kp = k - 1 if k > 1 else 1
        rr = rk[kp] + (rk[k] - rk[kp]) * _ease((t - starts[k]) / 0.35)
        n_vis = 1 << k
        vis = np.where(lev <= k)[0]
        age = t - ta[vis]; ok = age > 0; vis, age = vis[ok], age[ok]
        # bounce height: falls from 520 px with g, then damped bounces
        g_ = 5200.0; t0 = math.sqrt(2 * 520 / g_)
        z = np.zeros(len(vis)); at = age.copy()
        fall = at < t0; z[fall] = 520 - 0.5 * g_ * at[fall] ** 2
        rem = at - t0; hmax = 520.0 * 0.20; bt = t0 * 0.45
        for _b in range(4):
            m = (~fall) & (rem >= 0) & (rem < 2 * bt); zz = hmax * (1 - ((rem - bt) / bt) ** 2); z = np.where(m, zz, z)
            rem = rem - 2 * bt; hmax *= 0.35; bt *= 0.6
        z = np.maximum(z, 0)
        bx, by, bs = P(gx[vis], gy[vis], z + rr)
        base_y = P(gx[vis], gy[vis], 0.0)
        rs = rr * bs * (1 - 0.0 * u)
        # balls fade as the clean picture comes in
        ball_a = (1 - _ease((u - 0.35) / 0.65)) * (1 - back) if back > 0 else 1 - _ease((u - 0.35) / 0.65)
        if ball_a > 0.01:
            order = np.argsort(gy[vis])
            if rr >= 9.0:
                sh = fill_paint((0, 0, 0), int(60 * ball_a))
                for j in order:
                    zz = z[j]; sr = rs[j] * (1 + zz / 700)
                    c.drawOval(skia.Rect(base_y[0][j] - sr, base_y[1][j] - sr * 0.45 * se, base_y[0][j] + sr, base_y[1][j] + sr * 0.45 * se), sh)
                pa = skia.Paint(Alphaf=ball_a)
                for j in order:
                    col = tuple(int(v) for v in cq[vis[j]]); draw_sprite(c, sphere(col), bx[j], by[j], rs[j], pa)
            else:
                # small balls: batches of round-cap points per quantised colour (fast), then a gloss dot pass
                keys = cq[vis][:, 0] * 65536 + cq[vis][:, 1] * 256 + cq[vis][:, 2]
                ord2 = np.argsort(keys, kind="stable"); ks = keys[ord2]
                cuts = np.flatnonzero(np.diff(ks)) + 1; groups = np.split(ord2, cuts)
                for gidx in groups:
                    if len(gidx) == 0: continue
                    col = cq[vis[gidx[0]]]
                    p = skia.Paint(AntiAlias=True, Color=rgb(tuple(col), 255 * ball_a), Style=skia.Paint.kStroke_Style, StrokeWidth=float(rs[gidx[0]] * 2))
                    p.setStrokeCap(skia.Paint.kRound_Cap)
                    c.drawPoints(skia.Canvas.kPoints_PointMode, [skia.Point(float(bx[j]), float(by[j])) for j in gidx], p)
                gp = skia.Paint(AntiAlias=True, Color=rgb((255, 255, 255), 105 * ball_a), Style=skia.Paint.kStroke_Style, StrokeWidth=float(max(1.2, rr * 0.55 * bs[0])))
                gp.setStrokeCap(skia.Paint.kRound_Cap)
                off = rr * 0.35
                c.drawPoints(skia.Canvas.kPoints_PointMode, [skia.Point(float(bx[j] - off), float(by[j] - off)) for j in range(len(vis))], gp)
        if u > 0.35 and back < 1:
            a = _ease((u - 0.35) / 0.65) if back == 0 else 1 - back
            tl = P(-Pw / 2, -Ph / 2); br = P(Pw / 2, Ph / 2)
            c.drawImageRect(_pic_img(kind), skia.Rect(tl[0], tl[1], br[0], br[1]), skia.SamplingOptions(skia.FilterMode.kLinear), skia.Paint(Alphaf=a))
        # text
        if text:
            ta_ = 1 - _ease(u * 3)
            tb = _ease((u - 0.75) / 0.25) * (1 - back)
            if ta_ > 0.02:
                text_ = draw_text
                draw_text(c, l1, W / 2, 190, 74, WHITE, a=int(255 * ta_)); draw_text(c, l2, W / 2, 190 + 84, 74, YELLOW, a=int(255 * ta_))
                pop = 1 + 0.22 * math.exp(-(t - starts[k]) * 9)
                c.save(); c.translate(W / 2, 560); c.scale(pop, pop); c.translate(-W / 2, -560)
                draw_text(c, f"{n_vis:,}" if back < 0.5 else "2", W / 2, 600, 190, WHITE, a=int(255 * ta_)); c.restore()
            if tb > 0.02:
                words = cta.split(" "); half = (len(words) + 1) // 2
                draw_text(c, " ".join(words[:half]), W / 2, 330, 80, WHITE, a=int(255 * tb)); draw_text(c, " ".join(words[half:]), W / 2, 330 + 96, 80, WHITE, a=int(255 * tb))
        V.write(fr)
    return V.close(A)
