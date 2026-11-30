from auto_bounce2 import *
"""Inspos in-20261125-bxjs + in-20261125-7sny (Bounce Theory, same reel): '1 Cent, Doubled Every Day for a Month'.

Black/brown backdrop. Header: white "1 Cent, Doubled" + yellow "Every Day for a Month", then "DAY k / 30", the day's amount
in huge yellow ($1.28) and a small line "128 pennies". Under it a glass moneybox (3D, white edges, coin slot): copper
coins pour through the slot and pile up layer by layer (clinks). When the box is full the pile becomes 2, 4, 8 ... full
boxes stacked into a growing copper block, the camera pulls back and size references fade in (cat -> person -> car ->
house). A 7-column calendar under it fills day by day (current day yellow, last days fading olive). End: "ALL 30 DAYS"
and the glowing total.

Real numbers: a penny is 19.05 mm x 1.52 mm; ~2,048 loose pennies fill an 11.5 cm box, so day 30 (536,870,912 pennies)
is 262,144 boxes, a block about the size of a house.

double_month(path, seed=1, text=True, dry=False, item="penny"|"dollar", **knobs) -> seconds (about 25 s).
"""

ITEMS = {
    # unit cents, token kind, colour, singular/plural, container s/p, capacity, box side (m), token size (m), refs
    "penny": dict(cents=1, kind="coin", col=(196, 112, 70), one="penny", many="pennies", box="moneybox", boxes="moneyboxes",
                  cap=2048, bs=0.115, tok=0.019, l1="1 Cent, Doubled"),
    "dollar": dict(cents=100, kind="bill", col=(120, 168, 112), one="dollar bill", many="dollar bills", box="crate", boxes="crates",
                   cap=4096, bs=0.17, tok=0.045, l1="$1, Doubled"),
}
REFS = [("Cat", 0.30, 0.42, 0.0), ("Person", 1.75, 0.5, 0.55), ("Car", 1.5, 4.4, 1.3), ("House", 8.0, 9.0, 2.6)]   # name, height, width, block size (m) it appears at
KX, KY = 0.62, 0.36           # oblique projection: depth goes up and to the right
VIEW = (70.0, 470.0, 1010.0, 1060.0)


def _money(cents, short=False):
    d = cents / 100
    if d < 1: return f"{int(cents)}¢"
    if not short: return f"${d:,.2f}" if cents % 100 else f"${int(d):,}"
    if d < 10: return f"${d:.2f}"
    if d < 1000: return f"${int(d)}"
    for v, s in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if d >= v: x = d / v; return f"${x:.1f}{s}" if x < 10 else f"${int(x)}{s}"


def _coin_img(col, kind, seed):
    rng = np.random.default_rng(seed); s = skia.Surface(96, 64); c = s.getCanvas(); c.clear(skia.Color(0, 0, 0, 0))
    v = rng.uniform(0.85, 1.12); base = tuple(min(255, x * v) for x in col)
    if kind == "coin":
        c.drawOval(skia.Rect(6, 16, 90, 58), fill_paint(mix(base, (0, 0, 0), 0.55)))
        sh = skia.GradientShader.MakeRadial((36, 22), 60, [rgb(mix(base, (255, 230, 200), 0.45)), rgb(base), rgb(mix(base, (0, 0, 0), 0.35))], [0, 0.5, 1])
        c.drawOval(skia.Rect(6, 8, 90, 50), fill_paint(base, shader=sh))
        c.drawOval(skia.Rect(16, 14, 80, 44), stroke_paint(mix(base, (0, 0, 0), 0.25), 2, 120))
    else:
        p = polyline([(4, 30), (60, 8), (92, 26), (36, 50)], True)
        c.drawPath(p.makeTransform(skia.Matrix.Translate(0, 5)) if hasattr(p, "makeTransform") else p, fill_paint(mix(base, (0, 0, 0), 0.6)))
        c.drawPath(p, fill_paint(base, shader=skia.GradientShader.MakeLinear([(4, 30), (92, 26)], [rgb(mix(base, (255, 255, 255), 0.25)), rgb(base)])))
        c.drawOval(skia.Rect(36, 20, 60, 36), fill_paint(mix(base, (255, 255, 255), 0.35), 160))
        c.drawPath(p, stroke_paint(mix(base, (0, 0, 0), 0.4), 2))
    return s.makeImageSnapshot()


class _Cam:
    def __init__(self): self.s = None; self.ox = 0; self.oy = 0
    def P(self, x, y, z): return (self.ox + (x + KX * z) * self.s, self.oy - (y + KY * z) * self.s)

    def fit(self, x0, x1, y1, dt, max_s=None, snap=False):
        vx0, vy0, vx1, vy1 = VIEW
        s = min((vx1 - vx0) / (x1 - x0), (vy1 - vy0) / y1) * 0.9
        if max_s: s = min(s, max_s)
        ox = (vx0 + vx1) / 2 - s * (x0 + x1) / 2; oy = (vy0 + vy1) / 2 + s * y1 / 2
        if self.s is None or snap: self.s, self.ox, self.oy = s, ox, oy; return
        k = 1 - math.exp(-dt * 5)
        self.s = math.exp(math.log(self.s) + (math.log(s) - math.log(self.s)) * k)
        self.ox += (ox - self.ox) * k; self.oy += (oy - self.oy) * k


def _cuboid(c, cam, x0, y0, z0, a, b, d, col, unit=None, glass=False, alpha=255):
    P = cam.P
    fr = [P(x0, y0, z0), P(x0 + a, y0, z0), P(x0 + a, y0 + b, z0), P(x0, y0 + b, z0)]
    tp = [P(x0, y0 + b, z0), P(x0 + a, y0 + b, z0), P(x0 + a, y0 + b, z0 + d), P(x0, y0 + b, z0 + d)]
    sd = [P(x0 + a, y0, z0), P(x0 + a, y0, z0 + d), P(x0 + a, y0 + b, z0 + d), P(x0 + a, y0 + b, z0)]
    if glass:
        for q in (fr, tp, sd): c.drawPath(polyline(q, True), fill_paint((255, 255, 255), 14))
        for q in (fr, tp, sd): c.drawPath(polyline(q, True), stroke_paint((235, 235, 240), 2.2, 200))
        return
    c.drawPath(polyline(fr, True), fill_paint(col, alpha, shader=skia.GradientShader.MakeLinear([fr[3], fr[0]], [rgb(mix(col, (255, 255, 255), 0.08), alpha), rgb(mix(col, (0, 0, 0), 0.12), alpha)])))
    c.drawPath(polyline(tp, True), fill_paint(mix(col, (255, 235, 210), 0.22), alpha))
    c.drawPath(polyline(sd, True), fill_paint(mix(col, (0, 0, 0), 0.32), alpha))
    if unit and unit * cam.s > 6:
        ln = stroke_paint(mix(col, (0, 0, 0), 0.45), 1.4 if unit * cam.s < 18 else 2.2, int(150 * alpha / 255), cap=False)
        for i in range(1, int(round(a / unit))):
            c.drawLine(*P(x0 + i * unit, y0, z0), *P(x0 + i * unit, y0 + b, z0), ln); c.drawLine(*P(x0 + i * unit, y0 + b, z0), *P(x0 + i * unit, y0 + b, z0 + d), ln)
        for j in range(1, int(round(b / unit))):
            c.drawLine(*P(x0, y0 + j * unit, z0), *P(x0 + a, y0 + j * unit, z0), ln); c.drawLine(*P(x0 + a, y0 + j * unit, z0), *P(x0 + a, y0 + j * unit, z0 + d), ln)
        for k in range(1, int(round(d / unit))):
            c.drawLine(*P(x0, y0 + b, z0 + k * unit), *P(x0 + a, y0 + b, z0 + k * unit), ln); c.drawLine(*P(x0 + a, y0, z0 + k * unit), *P(x0 + a, y0 + b, z0 + k * unit), ln)
        if unit * cam.s > 22:                                         # coin-edge stripes on the front faces
            st = stroke_paint(mix(col, (0, 0, 0), 0.25), 1, 70, cap=False); n_ = int(b / unit * 7)
            for j in range(n_):
                yy = y0 + (j + 0.5) * b / n_; c.drawLine(*P(x0, yy, z0), *P(x0 + a, yy, z0), st)
    c.drawPath(polyline(fr, True), stroke_paint(mix(col, (255, 255, 255), 0.25), 1.5, int(170 * alpha / 255)))


def _ref(c, cam, name, h, w, x, a):
    if a <= 0: return
    P = cam.P; g = (150, 150, 160); al = int(255 * a)
    X0, Y0 = P(x, 0, 0); s = cam.s
    sh = skia.GradientShader.MakeLinear([(X0, Y0 - h * s), (X0, Y0)], [rgb((205, 205, 212), al), rgb((120, 120, 130), al)])
    p = fill_paint(g, al, shader=sh)
    if name == "Cat":
        c.drawOval(skia.Rect(X0 + w * 0.1 * s, Y0 - h * 0.62 * s, X0 + w * 0.78 * s, Y0), p)
        hx, hy, hr = X0 + w * 0.62 * s, Y0 - h * 0.74 * s, h * 0.2 * s
        c.drawCircle(hx, hy, hr, p)
        for sg in (-1, 1): c.drawPath(polyline([(hx + sg * hr * 0.9, hy - hr * 0.2), (hx + sg * hr * 0.75, hy - hr * 1.6), (hx + sg * hr * 0.15, hy - hr * 0.8)], True), p)
        tl = skia.Path(); tl.moveTo(X0 + w * 0.15 * s, Y0 - h * 0.1 * s); tl.quadTo(X0 - w * 0.25 * s, Y0 - h * 0.2 * s, X0 - w * 0.1 * s, Y0 - h * 0.55 * s)
        c.drawPath(tl, stroke_paint(g, max(2, h * 0.08 * s), al))
    elif name == "Person":
        cx = X0 + w * s / 2; hr = h * 0.075 * s
        c.drawCircle(cx, Y0 - h * s + hr, hr, p)
        c.drawRoundRect(skia.Rect(cx - w * 0.36 * s, Y0 - h * 0.82 * s, cx + w * 0.36 * s, Y0 - h * 0.45 * s), hr * 0.6, hr * 0.6, p)
        for sg in (-1, 1):
            c.drawRoundRect(skia.Rect(cx + sg * w * 0.05 * s - (w * 0.15 * s if sg < 0 else 0), Y0 - h * 0.47 * s, cx + sg * w * 0.05 * s + (w * 0.15 * s if sg > 0 else 0), Y0), hr * 0.3, hr * 0.3, p)
            c.drawRoundRect(skia.Rect(cx + sg * w * 0.38 * s - w * 0.07 * s, Y0 - h * 0.8 * s, cx + sg * w * 0.38 * s + w * 0.07 * s, Y0 - h * 0.48 * s), hr * 0.3, hr * 0.3, p)
    elif name == "Car":
        c.drawRoundRect(skia.Rect(X0, Y0 - h * 0.62 * s, X0 + w * s, Y0 - h * 0.18 * s), h * 0.12 * s, h * 0.12 * s, p)
        c.drawPath(polyline([(X0 + w * 0.22 * s, Y0 - h * 0.6 * s), (X0 + w * 0.32 * s, Y0 - h * s), (X0 + w * 0.68 * s, Y0 - h * s), (X0 + w * 0.8 * s, Y0 - h * 0.6 * s)], True), p)
        for wx in (0.22, 0.78): c.drawCircle(X0 + w * wx * s, Y0 - h * 0.17 * s, h * 0.17 * s, fill_paint((40, 40, 46), al))
    else:   # house, 2.5D with a side wall
        d = 6.0; hw = h * 0.62
        fr = [P(x, 0, 0), P(x + w, 0, 0), P(x + w, hw, 0), P(x, hw, 0)]
        sd = [P(x + w, 0, 0), P(x + w, 0, d), P(x + w, hw, d), P(x + w, hw, 0)]
        c.drawPath(polyline(sd, True), fill_paint((150, 152, 162), al)); c.drawPath(polyline(fr, True), fill_paint((196, 198, 206), al))
        gab = [P(x + w, hw, 0), P(x + w, hw, d), P(x + w, h, d / 2)]
        c.drawPath(polyline(gab, True), fill_paint((176, 178, 188), al))
        roof = [P(x - 0.3, hw, 0), P(x + w + 0.3, hw, 0), P(x + w + 0.3, h, d / 2), P(x - 0.3, h, d / 2)]
        c.drawPath(polyline(roof, True), fill_paint((110, 112, 122), al))
        for r_ in range(2):
            for k in range(4):
                wx = x + 0.9 + k * (w - 1.8) / 4 + 0.35; wy = 0.9 + r_ * 2.4 + (0.6 if r_ == 0 else 0.4)
                q = [P(wx, wy, 0), P(wx + 1.1, wy, 0), P(wx + 1.1, wy + 1.3, 0), P(wx, wy + 1.3, 0)]
                if r_ == 0 and k == 1: q = [P(wx, 0, 0), P(wx + 1.1, 0, 0), P(wx + 1.1, 2.2, 0), P(wx, 2.2, 0)]; col_ = (110, 72, 50)
                else: col_ = (40, 42, 50)
                c.drawPath(polyline(q, True), fill_paint(col_, al))
    tx, ty = P(x + w / 2, 0, 0)
    draw_text(c, name, tx, ty + 34, 28, WHITE, stroke=0, shadow=False, a=al)


def double_month(path, seed=1, text=True, dry=False, item="penny", days=30, day_secs=0.74, start=0.35, l1=None, l2="Every Day for a Month",
                 hold=2.8, bg=(20, 13, 8)):
    rng = np.random.default_rng(seed); it = ITEMS.get(item, ITEMS["penny"])
    l1 = l1 or it["l1"]; cap, bs, cents = it["cap"], it["bs"], it["cents"]
    full_day = int(round(math.log2(cap))) + 1                  # day whose amount fills exactly one box
    T_END = start + days * day_secs; total = T_END + 0.5 + hold
    # ---- coin pile targets (world metres, inside the box), in fill order
    tok = it["tok"]; g = max(3, int(bs / (tok * 1.15))); per = g * g; layers = math.ceil(cap / per); lh = bs * 0.9 / layers
    tg = []
    for L in range(layers):
        cells = [(i, j) for j in range(g - 1, -1, -1) for i in range(g)]
        for (i, j) in cells:
            x = (i + 0.5) / g * (bs - tok) + tok / 2 + rng.uniform(-0.25, 0.25) * tok
            z = (j + 0.5) / g * (bs - tok) + tok / 2 + rng.uniform(-0.25, 0.25) * tok
            tg.append((x, L * lh + rng.uniform(0, lh * 0.6), z))
    tg = tg[:cap]
    # day schedule
    drops = []   # (t_spawn, index)
    for k in range(1, min(days, full_day) + 1):
        n_prev = 0 if k == 1 else 2 ** (k - 2); n_now = 2 ** (k - 1)
        t0 = start + (k - 1) * day_secs + 0.02; span = min(day_secs * 0.7, 0.08 + 0.05 * (n_now - n_prev) ** 0.5)
        for q, idx in enumerate(range(n_prev, n_now)): drops.append((t0 + span * q / max(1, n_now - n_prev), idx))
    fall = 0.32
    imgs = [_coin_img(it["col"], it["kind"], seed * 7 + j) for j in range(6)]; img_of = rng.integers(0, 6, cap)
    A = Audio(); V = Writer(path, dry); fr = Frame(); cam = _Cam()
    # sounds
    last = -1
    for ts, idx in drops:
        tl = ts + fall
        if tl - last > 0.035: A.tone(tl, rng.uniform(2600, 3600), 0.07 if idx > 8 else 0.16, 0.12, "chime"); last = tl
    for k in range(1, days + 1):
        td = start + (k - 1) * day_secs
        A.tone(td, 1500, 0.10, 0.05, "tick")
        if k > full_day: A.tone(td + 0.12, 70, 0.35, 0.35, "thud"); A.note(td + 0.12, 60 + [0, 2, 4, 7, 9][k % 5] + 12 * ((k - full_day) // 6), 0.12, 0.5, "chime")
    A.chord(T_END + 0.5, 60, 0.26)
    pile = None; landed = 0; box_img = None; ref_state = [None, -9.0, None]
    nf = int(total * FPS)
    for f in range(nf):
        t = f / FPS
        if dry: V.write(None); continue
        day = min(days, max(1, int((t - start) / day_secs) + 1)); tday = t - start - (day - 1) * day_secs
        ended = t >= T_END + 0.5
        c = fr.c; fr.clear((0, 0, 0))
        c.drawCircle(W / 2, 800, 620, fill_paint(bg, 255, blur=200))
        # ---------- scene
        boxes_exp = day - full_day                                   # >0 -> 2**boxes_exp full boxes
        if boxes_exp <= 0:
            cam.fit(0, bs * (1 + KX), bs * (1 + KY) * 1.25, 1 / FPS, max_s=400 / bs, snap=True)
            if pile is None: pile = skia.Surface(W, H); pile.getCanvas().clear(skia.Color(0, 0, 0, 0))
            pc = pile.getCanvas()
            while landed < len(drops) and drops[landed][0] + fall <= t:
                idx = drops[landed][1]; x, y, z = tg[idx]; X, Y = cam.P(x, y, z); rr = tok * cam.s * 0.75
                pc.drawImageRect(imgs[img_of[idx]], skia.Rect(X - rr * 1.15, Y - rr * 0.78, X + rr * 1.15, Y + rr * 0.78), skia.SamplingOptions(skia.FilterMode.kLinear))
                landed += 1
            _cuboid(c, cam, 0, 0, 0, bs, bs, bs, (0, 0, 0), glass=True)        # back edges show through
            c.drawImage(pile.makeImageSnapshot(), 0, 0)
            for ts, idx in drops[landed:landed + 900]:
                u = (t - ts) / fall
                if u < 0: break
                x, y, z = tg[idx]; sx, sz = bs / 2 + rng.uniform(-0.006, 0.006) * 0, bs / 2
                yy = bs * 1.25 + (y - bs * 1.25) * u * u; xx = sx + (x - sx) * u; zz = sz + (z - sz) * u
                X, Y = cam.P(xx, yy, zz); rr = tok * cam.s * 0.75
                c.drawImageRect(imgs[img_of[idx]], skia.Rect(X - rr * 1.15, Y - rr * 0.78, X + rr * 1.15, Y + rr * 0.78), skia.SamplingOptions(skia.FilterMode.kLinear))
            _cuboid(c, cam, 0, 0, 0, bs, bs, bs, (0, 0, 0), glass=True)
            sl = [cam.P(bs * 0.3, bs, bs * 0.45), cam.P(bs * 0.7, bs, bs * 0.45), cam.P(bs * 0.7, bs, bs * 0.55), cam.P(bs * 0.3, bs, bs * 0.55)]
            c.drawPath(polyline(sl, True), fill_paint((10, 10, 12), 220)); c.drawPath(polyline(sl, True), stroke_paint((230, 230, 235), 1.5, 180))
            if day == full_day and tday > fall + 0.25 and box_img is None:
                box_img = (pile.makeImageSnapshot(), cam.s, cam.ox, cam.oy)
        else:
            e_new = boxes_exp; e_old = boxes_exp - 1
            def dims(e): ex = (e + 2) // 3; ez = (e + 1) // 3; ey = e // 3; return 2 ** ex, 2 ** ey, 2 ** ez
            a1, b1, d1 = dims(e_new); a0, b0, d0 = dims(e_old)
            u = min(1.0, tday / 0.32); u = 1 - (1 - u) ** 3
            a = (a0 + (a1 - a0) * u) * bs; b = (b0 + (b1 - b0) * u) * bs; d = (d0 + (d1 - d0) * u) * bs
            top = max(b1 * bs + KY * d1 * bs, 0.01)
            ref = None
            for nm, rh, rw, at in REFS:
                if max(a1, b1, d1) * bs >= at: ref = (nm, rh, rw)
            if ref and ref_state[0] != ref[0]: ref_state[:] = [ref[0], t, ref_state[0]]
            gap = 0.25 * max(ref[2], bs) if ref else 0
            x0 = -(ref[2] + gap) if ref else 0
            yy = max(top, ref[1] if ref else 0)
            cam.fit(x0 - (0.15 * ref[2] if ref else 0), a1 * bs + KX * d1 * bs, yy, 1 / FPS)
            if ref:
                fa = min(1.0, (t - ref_state[1]) / 0.4)
                if ref[0] == "House": _ref(c, cam, "Person", 1.75, 0.5, -gap * 0.6 - 0.5, 1.0)
                _ref(c, cam, ref[0], ref[1], ref[2], x0, fa)
            c.drawOval(skia.Rect(*cam.P(-0.05 * a, 0, 0), *cam.P(a * 1.1 + KX * d, 0, 0)).makeOffset(0, 6), fill_paint((0, 0, 0), 150, blur=18))
            if a1 * b1 * d1 <= 16 and box_img is not None:
                img, s0, ox0, oy0 = box_img; k = cam.s / s0
                units = sorted(((i, j, l) for i in range(a1) for j in range(b1) for l in range(d1)), key=lambda q: (-q[2], q[1], q[0]))
                for (i, j, l) in units:
                    isnew = i >= a0 or j >= b0 or l >= d0
                    dy = (1 - u) * 0.8 * bs if isnew else 0
                    X, Y = cam.P(i * bs, j * bs + dy, l * bs)
                    c.save(); c.translate(X, Y); c.scale(k, k); c.translate(-ox0, -oy0)
                    c.drawImage(img, 0, 0, skia.SamplingOptions(skia.FilterMode.kLinear), fill_paint((255, 255, 255), int(255 * (u if isnew else 1))))
                    c.restore()
                    cs = cam.s; cam_ = cam; ox_, oy_ = cam.ox, cam.oy
                    cam.ox, cam.oy = X, Y
                    _cuboid(c, cam, 0, 0, 0, bs, bs, bs, (0, 0, 0), glass=True); cam.ox, cam.oy = ox_, oy_
            else:
                _cuboid(c, cam, 0, 0, 0, a, b, d, it["col"], unit=bs)
        # ---------- text
        if text:
            title(c, l1, l2, 150, 70)
            amt = 2 ** (day - 1) * cents
            if ended:
                ua = min(1.0, (t - T_END - 0.5) / 0.3)
                tot = (2 ** days - 1) * cents
                draw_text(c, f"ALL {days} DAYS", W / 2, 300, 34, GREY, stroke=0, shadow=False)
                big = _money(tot)
                c.drawString(big, W / 2 - E.text_w(big, 96) / 2, 395, E._font(96), fill_paint(YELLOW, int(170 * ua), blur=22))
                draw_text(c, big, W / 2, 395, 96, YELLOW, stroke=0)
                nb = (2 ** days - 1) / cap
                draw_text(c, f"{2 ** days - 1:,} {it['many']} in {nb:,.0f} {it['boxes']}", W / 2, 440, 28, GREY, stroke=0, shadow=False)
            else:
                draw_text(c, f"DAY {day} / {days}", W / 2, 300, 34, GREY, stroke=0, shadow=False)
                pop = 1 + 0.12 * max(0.0, 1 - tday / 0.15)
                big = _money(amt)
                c.save(); c.translate(W / 2, 360); c.scale(pop, pop); c.translate(-W / 2, -360)
                if day == days: c.drawString(big, W / 2 - E.text_w(big, 96) / 2, 395, E._font(96), fill_paint(YELLOW, 150, blur=22))
                draw_text(c, big, W / 2, 395, 96, YELLOW, stroke=0); c.restore()
                n_ = 2 ** (day - 1); nb = n_ // cap
                sub = f"{n_:,} {it['one'] if n_ == 1 else it['many']}" + (f" = {nb:,} full {it['box'] if nb == 1 else it['boxes']}" if nb >= 1 else "")
                draw_text(c, sub, W / 2, 440, 28, GREY, stroke=0, shadow=False)
            # calendar
            cw, chh, gx, gy, cx0, cy0 = 128, 44, 9, 9, (W - (7 * 128 + 6 * 9)) / 2, 1140
            for k_, dn in enumerate("MTWTFSS"): draw_text(c, dn, cx0 + k_ * (cw + gx) + cw / 2, cy0 - 14, 20, GREY, stroke=0, shadow=False)
            shown = days if ended else day
            for dd in range(1, days + 1):
                col_, row = (dd - 1) % 7, (dd - 1) // 7
                r_ = skia.Rect(cx0 + col_ * (cw + gx), cy0 + row * (chh + gy), cx0 + col_ * (cw + gx) + cw, cy0 + row * (chh + gy) + chh)
                if dd > shown: c.drawRoundRect(r_, 8, 8, fill_paint((26, 26, 28))); bgc = None
                else:
                    age = shown - dd
                    if age == 0 and not ended: bgc = YELLOW; fg = (20, 16, 6)
                    elif age < 6: bgc = mix((90, 84, 30), (40, 38, 30), age / 6); fg = WHITE
                    else: bgc = (40, 40, 42); fg = WHITE
                    c.drawRoundRect(r_, 8, 8, fill_paint(bgc))
                    draw_text(c, _money(2 ** (dd - 1) * cents, True), r_.centerX() + 6, r_.centerY() + 10, 27, fg, stroke=0, shadow=False)
                draw_text(c, str(dd), r_.left() + 6, r_.top() + 15, 13, GREY if bgc != YELLOW else (60, 50, 10), stroke=0, shadow=False, align="left")
        V.write(fr)
    return V.close(A)


def fit_double_month(start=1, lo=18, hi=36, **kw):
    return start, double_month(None, start, dry=True, **kw)


TEMPLATES = {"double_month": {"fn": double_month, "fit": fit_double_month, "inspo": "in-20261125-bxjs / in-20261125-7sny", "engine": "engine2",
                              "desc": "1 cent (or $1) doubled every day for a month: coins pour into a glass box, full boxes double into a copper block, cat/person/car/house size references, live calendar, glowing total.",
                              "knobs": ["item (penny/dollar)", "days (20-30)", "day_secs", "hold", "l1", "l2", "bg"],
                              "title": "1 cent doubled every day for a month 🤯 #shorts #money"}}
