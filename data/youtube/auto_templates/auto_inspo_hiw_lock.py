from auto_bounce2 import *
"""How-it-works series 1/6 (in-20261129-hiw6, ATM card-reader style): HOW A KEY OPENS A LOCK.

Cutaway of a pin-tumbler lock: hatched brass housing, the plug with its keyway, five pin stacks (steel spring, steel
driver pin, brass key pin) and the shear line. Labels name the parts while the camera pushes in. A WRONG key goes in
first (optional): its cuts lift the pins to the wrong heights, red marks show pins still crossing the shear line, the plug
jams (rattle) and the key comes out. The RIGHT key slides in, every pin rides its cut (a click each time a pin drops off a
ridge), all five gaps line up on the glowing shear line, the plug turns, the cam pulls the bolt back: UNLOCKED.
Sound: key scrape, pin clicks that follow the real cuts, spring pings, jam rattle, plug turn click, bolt clunk, chime.

hiw_lock(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 21 s).
"""
from auto_inspo_mech import _Cam, _plate, _screw, _spring, _glow, _label, _step, _vignette, _payoff, _ease, _eout, _lerp, STEEL, BRASS
from auto_inspo_sfx import _put, _slide, _click, _spring as _spring_snd, _clunk, _metal, _chatter, _chime, _whoosh, _hum

PX = [330.0, 430.0, 530.0, 630.0, 730.0]; SHEAR = 880.0; TOPH = 650.0; BLADE = 938.0; REST = 996.0; STEPD = 12.0
X_FULL = 800.0                                                       # key tip x when fully in
KEY_COLS = {"steel": (196, 200, 208), "brass": (214, 176, 96), "nickel": (220, 222, 226)}


def _profile(u, cuts):
    """Key top y at distance u behind the tip (u<0: no key there). cuts = depths 0-4 for pins 0..4."""
    if u < 0: return None
    y = BLADE + max(0.0, 46 - u * 1.4)                               # sloped tip
    for k, d in enumerate(cuts):
        uk = (X_FULL - PX[k]); dd = STEPD * d - max(0.0, abs(u - uk) - 9) * 1.05
        if dd > 0: y = max(y, BLADE + dd)
    return y


def _pins(tip_x, cuts):
    out = []
    for px in PX:
        y = _profile(tip_x - px, cuts); out.append(REST if y is None else min(REST, y))
    return out


def _hatch(c, r, col, a=60):
    c.save(); c.clipRect(r)
    for k in range(-40, 60):
        x0 = r.left() + k * 18; c.drawLine(x0, r.bottom(), x0 + r.height(), r.top(), stroke_paint(col, 1.4, a, cap=False))
    c.restore()


def _key(c, tip_x, cuts, col, wrong=False):
    xs = np.linspace(tip_x - 640, tip_x, 220); top = [(x, _profile(tip_x - x, cuts) or BLADE) for x in xs]
    pts = top + [(tip_x, 1012.0), (tip_x - 640, 1012.0)]
    sh = skia.GradientShader.MakeLinear([(0, BLADE), (0, 1012)], [rgb(mix(col, (255, 255, 255), 0.45)), rgb(col), rgb(mix(col, (0, 0, 0), 0.35))])
    c.drawPath(polyline(pts, True), fill_paint(col, shader=sh)); c.drawPath(polyline(pts, True), stroke_paint(mix(col, (0, 0, 0), 0.45), 2))
    c.drawLine(tip_x - 620, 975, tip_x - 40, 975, stroke_paint(mix(col, (0, 0, 0), 0.3), 4, 160))       # groove
    bx = tip_x - 640                                                                                    # bow
    c.drawRoundRect(skia.Rect(bx - 210, 870, bx + 10, 1080), 70, 70, fill_paint(col, shader=sh))
    c.drawCircle(bx - 130, 975, 34, fill_paint((14, 15, 18))); c.drawRoundRect(skia.Rect(bx - 210, 870, bx + 10, 1080), 70, 70, stroke_paint(mix(col, (0, 0, 0), 0.45), 2))
    if wrong: draw_text(c, "?", bx - 60, 1000, 60, (255, 90, 90), stroke=0, shadow=False)


def hiw_lock(path, seed=1, text=True, dry=False, wrong_first=True, insert_secs=4.2, key="steel", labels=True, steps=True,
             l1="HOW A KEY OPENS A LOCK", l2="INSIDE A PIN TUMBLER"):
    rng = np.random.default_rng(seed)
    cuts = [int(v) for v in rng.integers(0, 5, 5)]
    bad = [int((v + rng.integers(1, 4)) % 5) for v in cuts]
    kp_len = [BLADE + STEPD * d - SHEAR for d in cuts]                 # key pin lengths that make the right key line up
    col = KEY_COLS.get(key, KEY_COLS["steel"])
    T_INTRO = 3.2 if wrong_first else 4.2
    ins = insert_secs if wrong_first else max(insert_secs, 6.8)
    seq = []                                                         # (t0, t1, from_x, to_x, cuts, wrong)
    t = T_INTRO
    if wrong_first:
        seq.append((t, t + ins * 0.8, 100.0, X_FULL, bad, True)); t += ins * 0.8
        T_JAM = t; t += 1.6; seq.append((T_JAM, t, X_FULL, X_FULL, bad, True))
        seq.append((t, t + 1.3, X_FULL, 100.0, bad, True)); t += 1.5
    else: T_JAM = None
    T_IN = t; seq.append((t, t + ins, 100.0, X_FULL, cuts, False)); t += ins
    T_ALIGN = t; T_TURN = t + 2.0; T_OPEN = T_TURN + 2.0; total = T_OPEN + 3.2
    cam = _Cam([(0, 560, 900, 1.0), (T_INTRO - 0.6, 540, 830, 1.35), (T_IN + 1.0, 560, 860, 1.25), (T_ALIGN, 530, 840, 1.5),
                (T_TURN, 600, 950, 1.05), (total, 600, 960, 1.0)])
    A = Audio(); V = Writer(path, dry); fr = Frame()
    _put(A, 0, _hum(total, 110.0), 0.03)
    # sounds from the real pin motion
    prev = None; vel = [0.0] * 5; last_click = -1
    for f in range(int(total * FPS)):
        tt = f / FPS; tip, cs = None, cuts
        for (t0, t1, a, b, cz, w) in seq:
            if t0 <= tt < t1: tip = _lerp(a, b, _ease((tt - t0) / (t1 - t0))); cs = cz
        if tip is None: continue
        ys = _pins(tip, cs)
        if prev is not None:
            for k in range(5):
                v = ys[k] - prev[k]
                if vel[k] < -0.4 and v >= 0 and tt - last_click > 0.035:            # pin was rising, now drops: click
                    _put(A, tt, _click(float(rng.uniform(2600, 3600)), 0.04), 0.22); last_click = tt
                    if rng.random() < 0.3: _put(A, tt, _spring_snd(float(rng.uniform(900, 1300)), 0.25), 0.05)
                vel[k] = v
        prev = ys
    for (t0, t1, a, b, cz, w) in seq:
        if a != b: _put(A, t0, _slide(t1 - t0, 3400.0 if a < b else 2800.0, 3), 0.10)
    if T_JAM is not None:
        tt = T_JAM + 0.1
        while tt < T_JAM + 1.4: _put(A, tt, _metal(float(rng.uniform(900, 1300)), 0.15), 0.12); tt += rng.uniform(0.08, 0.16)
    _put(A, T_ALIGN, _metal(1760.0, 0.8), 0.14); _put(A, T_TURN, _click(2200.0, 0.05), 0.3); _put(A, T_TURN + 0.2, _whoosh(0.8, 300.0, 700.0, 0.6, 1), 0.10)
    _put(A, T_TURN + 1.3, _clunk(120.0, 0.4), 0.45); _chime(A, T_OPEN, 76, 0.26, (0, 4, 7, 12), 0.07, 2.2)
    vig = _vignette(); bgsh = skia.GradientShader.MakeLinear([(0, 0), (0, H)], [rgb((22, 24, 30)), rgb((8, 9, 12))])
    house = skia.Rect(170, TOPH - 20, 930, 1060); plug = skia.Rect(170, SHEAR, 880, 1050)
    nf = int(total * FPS)
    for f in range(nf):
        t = f / FPS
        tip, cs, wrong = None, cuts, False
        for (t0, t1, a, b, cz, w) in seq:
            if t0 <= t < t1: tip = _lerp(a, b, _ease((t - t0) / max(1e-6, t1 - t0))); cs = cz; wrong = w
        if tip is None and t >= T_ALIGN: tip, cs = X_FULL, cuts
        if dry: V.write(None); continue
        c = fr.c; c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=bgsh))
        jam = 3.0 * math.sin(t * 60) if (T_JAM is not None and T_JAM <= t < T_JAM + 1.5) else 0.0
        cam.push(c, t)
        # door + bolt (right)
        c.drawRect(skia.Rect(-400, 400, 1500, 1500), fill_paint((28, 30, 36)))
        _plate(c, skia.Rect(140, 600, 980, 1340), (60, 62, 70), 18, holes=0, seed=2)
        turn = _ease((t - T_TURN) / 1.3) if t >= T_TURN else 0.0
        bolt_x = 940 - 170 * turn
        c.drawRect(skia.Rect(1010, 1120, 1150, 1290), fill_paint((90, 92, 100))); c.drawRect(skia.Rect(1030, 1150, 1150, 1260), fill_paint((14, 14, 16)))   # strike plate
        c.drawRoundRect(skia.Rect(bolt_x - 120, 1165, bolt_x + 200, 1245), 14, 14, fill_paint(STEEL, shader=skia.GradientShader.MakeLinear([(0, 1165), (0, 1245)], [rgb((235, 238, 242)), rgb(STEEL), rgb((90, 94, 104))])))
        cxm, cym = 560.0, 1205.0; ang = -turn * math.pi / 2
        c.drawCircle(cxm, cym, 52, fill_paint((70, 72, 80))); c.drawCircle(cxm, cym, 52, stroke_paint((150, 154, 162), 3))
        c.save(); c.translate(cxm, cym); c.rotate(math.degrees(ang)); c.drawRoundRect(skia.Rect(-12, -12, 120, 12), 10, 10, fill_paint(BRASS)); c.restore()
        # housing + plug
        c.save(); c.translate(jam, 0)
        c.drawRoundRect(house, 22, 22, fill_paint(BRASS, shader=skia.GradientShader.MakeLinear([(0, house.top()), (0, house.bottom())], [rgb((236, 196, 110)), rgb(BRASS), rgb((150, 110, 40))])))
        _hatch(c, house, (120, 86, 30), 55)
        c.drawRect(plug, fill_paint((226, 190, 112), shader=skia.GradientShader.MakeLinear([(0, plug.top()), (0, plug.bottom())], [rgb((246, 214, 140)), rgb((214, 172, 92))])))
        _hatch(c, plug, (150, 112, 50), 40)
        c.drawRect(skia.Rect(170, 928, 880, 1018), fill_paint((18, 18, 22)))                                      # keyway
        for px in PX: c.drawRect(skia.Rect(px - 19, TOPH, px + 19, 930), fill_paint((24, 24, 28)))               # pin chambers
        aligned = t >= T_ALIGN
        shc = (60, 255, 140) if aligned else (255, 255, 255)
        c.drawLine(150, SHEAR, 900, SHEAR, stroke_paint(shc, 8 if aligned else 3, 90 if aligned else 120, blur=6 if aligned else 0))
        c.drawLine(150, SHEAR, 900, SHEAR, stroke_paint(shc, 2.5, 230))
        ys = _pins(tip, cs) if tip is not None else [REST] * 5
        for k, px in enumerate(PX):
            kb = ys[k]; ktop = kb - kp_len[k]; dtop = ktop - 62
            _spring(c, px, TOPH + 4, px, dtop, 7, 13, (200, 204, 212), 2.6)
            c.drawRoundRect(skia.Rect(px - 15, dtop, px + 15, ktop), 6, 6, fill_paint(STEEL, shader=skia.GradientShader.MakeLinear([(px - 15, 0), (px + 15, 0)], [rgb((120, 124, 132)), rgb((240, 242, 246)), rgb((110, 114, 122))])))
            pp = skia.Path(); pp.moveTo(px - 15, ktop); pp.lineTo(px + 15, ktop); pp.lineTo(px + 15, kb - 12); pp.lineTo(px, kb); pp.lineTo(px - 15, kb - 12); pp.close()
            c.drawPath(pp, fill_paint(BRASS, shader=skia.GradientShader.MakeLinear([(px - 15, 0), (px + 15, 0)], [rgb((150, 110, 40)), rgb((255, 220, 140)), rgb((150, 110, 40))])))
            gap_ok = abs(ktop - SHEAR) < 2.5
            if tip is not None and not gap_ok and abs(tip - X_FULL) < 1.0:
                c.drawCircle(px, SHEAR, 20, stroke_paint((255, 70, 70), 4, 200))
            if aligned: _glow(c, px, SHEAR, 60, (60, 255, 140), 150)
        if tip is not None: _key(c, tip, cs, col, wrong)
        c.restore()
        c.restore()
        c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=vig))
        if t >= T_ALIGN - 0.3:                                       # front-view inset of the plug turning (screen space)
            a = int(255 * _ease((t - T_ALIGN + 0.3) / 0.4)); ix, iy = 900.0, 470.0
            c.drawCircle(ix, iy, 100, fill_paint((14, 14, 18), a)); c.drawCircle(ix, iy, 100, stroke_paint(BRASS, 8, a))
            c.drawCircle(ix, iy, 64, fill_paint((226, 190, 112), a))
            c.save(); c.translate(ix, iy); c.rotate(math.degrees(-turn * math.pi / 2))
            c.drawRoundRect(skia.Rect(-9, -44, 9, 44), 6, 6, fill_paint((40, 40, 46), a)); c.restore()
            draw_text(c, "FRONT VIEW", ix, iy + 136, 24, WHITE, stroke=0, shadow=False, a=a)
        if text:
            c.drawRect(skia.Rect(0, 0, W, 330), fill_paint((0, 0, 0), 0, shader=skia.GradientShader.MakeLinear([(0, 0), (0, 330)], [rgb((0, 0, 0), 210), rgb((0, 0, 0), 0)])))
            title(c, l1, l2, 170, 70)
            def S(x, y):
                cx, cy, zz = cam.at(t); return W / 2 + (x - cx) * zz, H / 2 - 60 + (y - cy) * zz
            if labels:
                for (wx, wy, tx, ty, s_, t0, t1) in ((PX[0], 700, 300, 450, "SPRING", 0.4, T_INTRO), (PX[1], 820, 560, 450, "DRIVER PIN", 0.9, T_INTRO + 0.3),
                                                     (PX[2], 930, 800, 1270, "KEY PIN", 1.4, T_INTRO + 0.6), (220, SHEAR, 300, 1270, "SHEAR LINE", 1.9, T_INTRO + 0.9),
                                                     (560, 1205, 300, 1330, "CAM", T_TURN, T_OPEN), (940 - 170 * turn + 120, 1205, 800, 1330, "BOLT", T_TURN + 0.2, T_OPEN + 0.6)):
                    if t0 <= t < t1:
                        a = int(255 * min(1, (t - t0) / 0.25, (t1 - t) / 0.25)); px_, py_ = S(wx, wy)
                        if 0 < px_ < W and 330 < py_ < 1460: _label(c, px_, py_, tx, ty, s_, a)
            if steps:
                if t < T_INTRO: lab, colr = "SPRINGS PUSH 5 PIN STACKS DOWN", WHITE
                elif T_JAM is not None and t < T_IN: lab, colr = ("WRONG KEY: PINS STILL BLOCK IT" if t >= T_JAM else "A WRONG KEY..."), (255, 110, 110)
                elif t < T_ALIGN: lab, colr = "EACH CUT LIFTS ONE PIN", WHITE
                elif t < T_TURN: lab, colr = "EVERY GAP HITS THE SHEAR LINE", (120, 255, 170)
                elif t < T_OPEN: lab, colr = "THE PLUG TURNS, THE BOLT SLIDES BACK", WHITE
                else: lab, colr = None, WHITE
                _step(c, lab, 255, col=colr)
            if t >= T_OPEN: _payoff(c, "UNLOCKED!", "5 pins, 1 right key", int(255 * _ease((t - T_OPEN) / 0.3)), 1150, (120, 255, 170))
        V.write(fr)
    return V.close(A)


def fit_hiw_lock(start=1, lo=18, hi=36, **kw):
    return start, hiw_lock(None, start, dry=True, **kw)


TEMPLATES = {"hiw_lock": {"fn": hiw_lock, "fit": fit_hiw_lock, "inspo": "in-20261129-hiw6", "engine": "engine2",
                          "desc": "How a key opens a lock: pin-tumbler cutaway, labels, wrong key jams, right key lifts every pin to the shear line, plug turns, bolt slides back, UNLOCKED.",
                          "knobs": ["wrong_first", "insert_secs", "key (steel/brass/nickel)", "labels", "steps", "l1", "l2"],
                          "title": "How a key actually opens a lock 🔑 #shorts #satisfying"}}
