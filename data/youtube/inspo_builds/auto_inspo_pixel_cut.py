from auto_bounce2 import *
"""Inspo in-20261205-rc6c (Bounce Theory): 'CAN YOU GUESS THE ANIMAL?' - knife cuts reveal a pixel picture.

A thick block sits on a warm wooden table. It starts as ONE big pixel (the average colour of a hidden picture). A long
knife slides across it again and again; every cut splits a row or column of pixels, and each new pixel takes the
average colour of the picture under it: 1 cut 2 pixels, 6 cuts 16 pixels ... 126 cuts 4,096 pixels. The cuts speed up,
the animal appears, then the answer pops: 'FLAMINGO!'. Knife swish + chop on every cut, rising pitch, reveal chime.

Hidden pictures are drawn here with simple shapes (a small library of animals), so no image assets are needed.

pixel_cut(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 23 s).
"""

PC_ANIMALS = ["flamingo", "panda", "fox", "penguin", "toucan"]


def _pc_paint(col, a=255):
    p = skia.Paint(AntiAlias=True); p.setColor(skia.Color(int(col[0]), int(col[1]), int(col[2]), a)); return p


def _pc_poly(c, pts, col):
    p = skia.Path(); p.addPoly([skia.Point(*q) for q in pts], True); c.drawPath(p, _pc_paint(col))


def _pc_picture(name, S=512):
    """Draw the hidden animal (generic, simple shapes) and return an S x S x 3 float array."""
    surf = skia.Surface(S, S); c = surf.getCanvas(); k = S / 512.0; c.scale(k, k)
    P = _pc_paint
    if name == "flamingo":
        c.clear(skia.Color(118, 108, 104))
        neck = skia.Path(); neck.moveTo(420, 560); neck.cubicTo(470, 380, 300, 330, 330, 210); neck.cubicTo(345, 150, 300, 120, 255, 135)
        st = P((238, 138, 128)); st.setStyle(skia.Paint.kStroke_Style); st.setStrokeWidth(118); st.setStrokeCap(skia.Paint.kRound_Cap)
        c.drawPath(neck, st)
        st2 = P((250, 170, 158)); st2.setStyle(skia.Paint.kStroke_Style); st2.setStrokeWidth(40); st2.setStrokeCap(skia.Paint.kRound_Cap)
        c.save(); c.translate(-22, -8); c.drawPath(neck, st2); c.restore()
        c.drawCircle(262, 170, 82, P((240, 142, 132)))
        beak = [(205, 150), (150, 175), (100, 235), (92, 300), (120, 318), (150, 262), (210, 215)]
        _pc_poly(c, beak, (236, 226, 222))
        _pc_poly(c, [(130, 205), (100, 235), (92, 300), (120, 318), (150, 262), (160, 240)], (30, 28, 30))
        c.drawCircle(262, 150, 16, P((250, 220, 60))); c.drawCircle(262, 150, 7, P((20, 20, 20)))
    elif name == "panda":
        c.clear(skia.Color(98, 160, 88))
        for x in (120, 392): c.drawCircle(x, 120, 72, P((25, 25, 28)))
        c.drawOval(skia.Rect(70, 90, 442, 470), P((246, 246, 242)))
        for sgn in (-1, 1):
            c.save(); c.translate(256 + sgn * 88, 255); c.rotate(sgn * 30); c.drawOval(skia.Rect(-52, -72, 52, 72), P((25, 25, 28))); c.restore()
            c.drawCircle(256 + sgn * 84, 245, 18, P((250, 250, 250))); c.drawCircle(256 + sgn * 84, 247, 9, P((10, 10, 10)))
        c.drawOval(skia.Rect(222, 330, 290, 372), P((25, 25, 28)))
        m = P((25, 25, 28)); m.setStyle(skia.Paint.kStroke_Style); m.setStrokeWidth(9)
        c.drawLine(256, 370, 256, 400, m); c.drawArc(skia.Rect(216, 370, 256, 420), 0, 180, False, m); c.drawArc(skia.Rect(256, 370, 296, 420), 0, 180, False, m)
    elif name == "fox":
        c.clear(skia.Color(64, 118, 140))
        _pc_poly(c, [(80, 60), (200, 170), (110, 250)], (226, 112, 40)); _pc_poly(c, [(432, 60), (312, 170), (402, 250)], (226, 112, 40))
        _pc_poly(c, [(102, 100), (170, 170), (120, 214)], (40, 30, 30)); _pc_poly(c, [(410, 100), (342, 170), (392, 214)], (40, 30, 30))
        _pc_poly(c, [(70, 220), (256, 140), (442, 220), (380, 380), (256, 470), (132, 380)], (232, 118, 44))
        _pc_poly(c, [(70, 260), (190, 330), (256, 470), (132, 400)], (248, 244, 238)); _pc_poly(c, [(442, 260), (322, 330), (256, 470), (380, 400)], (248, 244, 238))
        for sgn in (-1, 1): c.drawOval(skia.Rect(256 + sgn * 80 - 18, 250, 256 + sgn * 80 + 18, 290), P((30, 24, 20)))
        c.drawOval(skia.Rect(230, 430, 282, 470), P((30, 24, 20)))
    elif name == "penguin":
        c.clear(skia.Color(150, 200, 232))
        c.drawOval(skia.Rect(120, 70, 392, 540), P((32, 34, 44)))
        c.drawOval(skia.Rect(170, 180, 342, 540), P((246, 246, 244)))
        c.drawOval(skia.Rect(185, 120, 327, 230), P((246, 246, 244)))
        for sgn in (-1, 1): c.drawCircle(256 + sgn * 36, 170, 15, P((20, 20, 24))); c.drawCircle(256 + sgn * 36 + 4, 165, 5, P((255, 255, 255)))
        _pc_poly(c, [(226, 196), (286, 196), (256, 240)], (246, 150, 40))
        c.drawOval(skia.Rect(80, 250, 150, 430), P((32, 34, 44))); c.drawOval(skia.Rect(362, 250, 432, 430), P((32, 34, 44)))
    else:  # toucan
        c.clear(skia.Color(64, 124, 72))
        c.drawOval(skia.Rect(250, 140, 470, 560), P((26, 26, 30)))
        c.drawOval(skia.Rect(270, 170, 400, 330), P((250, 240, 210)))
        beak = skia.Path(); beak.moveTo(300, 160); beak.cubicTo(200, 120, 90, 150, 40, 230); beak.cubicTo(110, 250, 220, 260, 300, 250); beak.close()
        c.drawPath(beak, P((250, 160, 30)))
        tip = skia.Path(); tip.moveTo(110, 160); tip.cubicTo(80, 175, 55, 200, 40, 230); tip.cubicTo(70, 236, 95, 240, 120, 243); tip.close()
        c.drawPath(tip, P((220, 50, 40)))
        c.drawCircle(330, 190, 26, P((80, 170, 230))); c.drawCircle(330, 190, 11, P((15, 15, 15)))
    arr = surf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[:, :, :3].astype(np.float64)
    return arr


def _pc_order(n):
    """Midpoint-first order of the n-1 inner lines 1..n-1 of a uniform n-band split."""
    out = []; q = [(0, n)]
    while q:
        q.sort(key=lambda ab: -(ab[1] - ab[0])); lo, hi = q.pop(0)
        if hi - lo < 2: continue
        m = (lo + hi) // 2; out.append(m); q += [(lo, m), (m, hi)]
    return out


def _pc_homog(src, dst):
    A_ = []; b = []
    for (x, y), (u, v) in zip(src, dst):
        A_.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.append(u)
        A_.append([0, 0, 0, x, y, 1, -v * x, -v * y]); b.append(v)
    h = np.linalg.solve(np.array(A_, float), np.array(b, float))
    return skia.Matrix.MakeAll(h[0], h[1], h[2], h[3], h[4], h[5], h[6], h[7], 1.0)


def pixel_cut(path, seed=1, text=True, dry=False, animal=None, cols=None, rows=None, cut_secs=19.0, accel=0.5, hold=3.2,
              l1="CAN YOU GUESS", l2="THE ANIMAL?", reveal=None):
    rng = np.random.default_rng(seed)
    animal = animal or PC_ANIMALS[(seed - 1) % len(PC_ANIMALS)]
    cols = cols or int(rng.choice([48, 56, 64, 64])); rows = rows or max(24, int(cols * rng.uniform(0.9, 1.0)))
    reveal = reveal or (animal.upper() + "!")
    pic = _pc_picture(animal); S = pic.shape[0]
    sat = np.zeros((S + 1, S + 1, 3)); sat[1:, 1:] = pic.cumsum(0).cumsum(1)
    ox, oy = _pc_order(cols), _pc_order(rows)
    seq = []; ix = iy = 0
    while ix < len(ox) or iy < len(oy):
        if iy >= len(oy) or (ix < len(ox) and (ix + 1) / cols <= (iy + 1) / rows): seq.append(("x", ox[ix])); ix += 1
        else: seq.append(("y", oy[iy])); iy += 1
    K = len(seq); t0 = 0.9
    tc = [t0 + cut_secs * ((k + 1) / K) ** accel for k in range(K)]   # slow first cuts, fast later
    t_rev = tc[-1] + 0.5; total = t_rev + hold
    if PREV: total = min(total, PREV)
    A = Audio(); V = Writer(path, dry); fr = Frame(); nf = int(total * FPS)
    A.tone(0, E.midi(45), 0.05, total, "pad"); A.tone(0, E.midi(52), 0.035, total, "pad")
    last = -1
    for k, t in enumerate(tc):
        if t - last < 0.045: continue
        u = k / K; A.tone(t - 0.05, 0, 0.10 * (1 - 0.5 * u), 0.12, "whoosh"); A.tone(t, 500 + 1900 * u, 0.16, 0.05, "clack"); last = t
    A.tone(t_rev, 0, 0.3, 0.2, "pop"); A.chord(t_rev, 72, 0.28)
    for q, n in enumerate([0, 4, 7, 12, 16]): A.note(t_rev + 0.1 + q * 0.08, 72 + n, 0.16, 0.7, "chime")
    TS = 900; ar = np.arange(TS)
    TL, TR, BR, BL = (196, 560), (884, 560), (940, 1210), (140, 1210); DEP = 160
    Mtop = _pc_homog([(0, 0), (TS, 0), (TS, TS), (0, TS)], [TL, TR, BR, BL])
    Mfront = _pc_homog([(0, 0), (TS, 0), (TS, 60), (0, 60)], [BL, BR, (BR[0] - 6, BR[1] + DEP), (BL[0] + 6, BL[1] + DEP)])
    # wood table texture
    wood = None
    if not dry:
        yy, xx = np.mgrid[0:H - 640, 0:W].astype(np.float32)
        g_ = (np.sin(yy * 0.11 + 2.5 * np.sin(xx * 0.004) + 1.5 * np.sin(xx * 0.0013 + yy * 0.01)) * 0.5 + 0.5) ** 2
        n_ = rng.random((H - 640, W)).astype(np.float32)
        base = np.array([196, 104, 62], np.float32); dark = np.array([150, 70, 40], np.float32)
        img = base[None, None] * (1 - 0.13 * g_[..., None]) + (dark - base)[None, None] * 0.15 * n_[..., None]
        img *= (0.75 + 0.25 * (yy / (H - 640)))[..., None]
        rgba = np.dstack([np.clip(img, 0, 255).astype(np.uint8), np.full((H - 640, W), 255, np.uint8)])
        wood = skia.Image.fromarray(np.ascontiguousarray(rgba), colorType=skia.kRGBA_8888_ColorType)

    def grid_state(n):
        xs = sorted([0, cols] + [ln for a, ln in seq[:n] if a == "x"]); ys = sorted([0, rows] + [ln for a, ln in seq[:n] if a == "y"])
        return np.array(xs) / cols, np.array(ys) / rows

    def texture(n):
        fx, fy = grid_state(n)
        px = np.round(fx * S).astype(int); py = np.round(fy * S).astype(int)
        s_ = sat
        A_ = s_[py[1:, None], px[None, 1:]] - s_[py[:-1, None], px[None, 1:]] - s_[py[1:, None], px[None, :-1]] + s_[py[:-1, None], px[None, :-1]]
        area = ((py[1:] - py[:-1])[:, None] * (px[1:] - px[:-1])[None, :]).clip(1)
        means = A_ / area[..., None]
        jit = 1 + 0.035 * np.sin(np.arange(len(fy) - 1)[:, None] * 12.9898 + np.arange(len(fx) - 1)[None, :] * 78.233)
        means = means * jit[..., None]
        bx = np.round(fx * TS).astype(int); by = np.round(fy * TS).astype(int)
        cx = np.clip(np.searchsorted(bx, ar, side="right") - 1, 0, len(bx) - 2); cy = np.clip(np.searchsorted(by, ar, side="right") - 1, 0, len(by) - 2)
        tex = means[cy[:, None], cx[None, :]]
        wx = (bx[1:] - bx[:-1])[cx]; wy = (by[1:] - by[:-1])[cy]
        ex0, ex1 = ar - bx[cx], bx[cx + 1] - ar; ey0, ey1 = ar - by[cy], by[cy + 1] - ar
        gx = np.clip(wx * 0.05, 0.7, 5.0); gy = np.clip(wy * 0.05, 0.7, 5.0)
        shx = np.where(ex0 < gx * 3, 1.10, 1.0) * np.where(ex1 < gx * 3, 0.86, 1.0)
        shy = np.where(ey0 < gy * 3, 1.12, 1.0) * np.where(ey1 < gy * 3, 0.84, 1.0)
        gapx = (ex0 < gx * 0.5) | (ex1 < gx * 0.5); gapy = (ey0 < gy * 0.5) | (ey1 < gy * 0.5)
        tex = tex * (shy[:, None] * shx[None, :])[..., None]
        gap = gapy[:, None] | gapx[None, :]
        tex[gap] *= 0.35
        front = means[-1][cx] * 0.55; front = np.repeat(front[None], 60, 0); front[:, gapx] *= 0.4
        return tex, front

    def to_img(arr):
        a = np.clip(arr, 0, 255).astype(np.uint8)
        return skia.Image.fromarray(np.ascontiguousarray(np.dstack([a, np.full(a.shape[:2], 255, np.uint8)])), colorType=skia.kRGBA_8888_ColorType)
    cache = {}
    for f in range(nf):
        t = f / FPS
        n = sum(1 for x in tc if x <= t)
        if dry: V.write(None); continue
        c = fr.c
        fr.clear((236, 222, 208), (214, 194, 176))
        c.drawImage(wood, 0, 640)
        c.drawRect(skia.Rect(0, 560, W, 720), fill_paint((236, 222, 208), 140, blur=40))
        if n not in cache:
            cache.clear(); tex, front = texture(n); cache[n] = (to_img(tex), to_img(front))
        it, ifr = cache[n]
        # shadow
        sh = skia.Path(); sh.addPoly([skia.Point(BL[0] - 10, BL[1] + DEP), skia.Point(BR[0] + 60, BR[1] + DEP), skia.Point(BR[0] + 120, BR[1] + DEP + 50), skia.Point(BL[0] + 30, BL[1] + DEP + 60)], True)
        c.drawPath(sh, fill_paint((60, 25, 10), 150, blur=26))
        samp = skia.SamplingOptions(skia.FilterMode.kLinear)
        c.save(); c.concat(Mfront); c.drawImage(ifr, 0, 0, samp); c.restore()
        c.save(); c.concat(Mtop); c.drawImage(it, 0, 0, samp)
        # knife: slides along the newest cut line
        if n < K:
            nxt = tc[n]; prv = tc[n - 1] if n > 0 else 0.0; dur = min(0.45, (nxt - prv) * 0.9); k_ = 1 - (nxt - t) / dur
            if 0 <= k_ <= 1:
                ax, ln = seq[n]; pos = (ln / (cols if ax == "x" else rows)) * TS
                slide = TS * 1.25 - k_ * TS * 1.5
                c.save()
                if ax == "y": c.translate(slide - TS * 0.35, pos); c.rotate(0)
                else: c.translate(pos, slide - TS * 0.35); c.rotate(90)
                blade = skia.Path(); blade.moveTo(-40, -9); blade.lineTo(TS * 0.95, -9); blade.lineTo(TS * 1.0, 0); blade.lineTo(TS * 0.95, 9); blade.lineTo(-40, 9); blade.close()
                c.drawPath(blade, fill_paint((40, 30, 20), 90, blur=6))
                c.drawPath(blade, fill_paint((205, 208, 214), shader=skia.GradientShader.MakeLinear([(0, -9), (0, 9)], [rgb((250, 252, 255)), rgb((150, 155, 165))])))
                c.drawRect(skia.Rect(-260, -15, -40, 15), fill_paint((70, 48, 34))); c.drawRect(skia.Rect(-60, -18, -36, 18), fill_paint((170, 170, 176)))
                c.restore()
        if n > 0 and t - tc[n - 1] < 0.12:
            ax, ln = seq[n - 1]; pos = (ln / (cols if ax == "x" else rows)) * TS; a_ = int(220 * (1 - (t - tc[n - 1]) / 0.12))
            if ax == "x": c.drawLine(pos, 0, pos, TS, stroke_paint((255, 255, 255), 4, a_))
            else: c.drawLine(0, pos, TS, pos, stroke_paint((255, 255, 255), 4, a_))
        c.restore()
        if text:
            if t < t_rev:
                draw_text(c, l1, W / 2, 196, 76, WHITE, stroke=10); draw_text(c, l2, W / 2, 284, 76, WHITE, stroke=10)
            else:
                k = min(1.0, (t - t_rev) / 0.18); s_ = 1 + 0.35 * (1 - k)
                c.save(); c.translate(W / 2, 250); c.scale(s_, s_); draw_text(c, reveal, 0, 0, 104, (255, 214, 40), stroke=12); c.restore()
            if t < t_rev:
                fx, fy = grid_state(n); npx = (len(fx) - 1) * (len(fy) - 1)
                if n: draw_text(c, f"{n} CUT" + ("S" if n > 1 else ""), W / 2, 1400, 34, WHITE, stroke=6)
                draw_text(c, f"{npx:,} PIXEL" + ("S" if npx > 1 else ""), W / 2, 1446, 46, WHITE, stroke=7)
        V.write(fr)
    return V.close(A)


TEMPLATES = {"pixel_cut": {"fn": pixel_cut, "fit": None, "inspo": "in-20261205-rc6c", "engine": "engine2",
                           "desc": "Block on a wooden table starts as 1 pixel; a knife slices it again and again, each new pixel = average colour of a hidden animal picture (1 cut 2 pixels ... 126 cuts 4,096 pixels), cuts speed up, answer pops (FLAMINGO!). Animal library: flamingo, panda, fox, penguin, toucan. Swish+chop each cut, reveal chime.",
                           "knobs": ["animal", "cols", "rows", "cut_secs", "hold", "l1", "l2", "reveal"],
                           "title": "Can you guess the animal before the last cut? 🔪 #shorts #satisfying"}}
