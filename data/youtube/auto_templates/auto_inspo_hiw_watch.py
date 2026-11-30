from auto_bounce2 import *
"""How-it-works series 4/6 (in-20261129-hiw6, ATM card-reader style): HOW A MECHANICAL WATCH TICKS.

Open watch movement on a grained plate with red jewels: the crown winds the mainspring (spiral visibly tightens, ratchet
clicks), the gear train carries the energy down to the escape wheel, the pallet fork with its two red pallet stones lets
the escape wheel out ONE tooth per swing of the balance wheel (hairspring breathing). First in slow motion with the camera
pushed into the escapement, then it ramps to real speed (4 swings, 8 ticks a second) while a small dial's seconds hand
ticks. Payoff: 28,800 TICKS AN HOUR.
Sound: ratchet clicks while winding, then a crisp tick / tock on every beat (slow, then a fast ticking buzz).

hiw_watch(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 21 s).
"""
from auto_inspo_mech import _Cam, _gear, _screw, _glow, _label, _step, _vignette, _payoff, _ease, _eout, _lerp, BRASS, STEEL
from auto_inspo_sfx import _put, _tick, _ratchet, _click, _chime, _hum

PLATES = {"gold": (196, 160, 96), "silver": (176, 180, 190), "rose": (206, 150, 130)}
RUBY = (200, 30, 60)
BAR = (330.0, 700.0, 150.0); CENTER = (585.0, 600.0, 100.0); THIRD = (760.0, 760.0, 80.0); FOURTH = (620.0, 900.0, 74.0)
ESC = (430.0, 1060.0, 64.0); FORK = (560.0, 1140.0); BAL = (760.0, 1270.0, 125.0)


def _perlage(c, r, col, seed=0):
    rng = np.random.default_rng(seed); c.drawRect(r, fill_paint(col, shader=skia.GradientShader.MakeLinear([(r.left(), r.top()), (r.right(), r.bottom())], [rgb(mix(col, (255, 255, 255), 0.25)), rgb(col), rgb(mix(col, (0, 0, 0), 0.25))])))
    for y in np.arange(r.top(), r.bottom(), 46):
        for x in np.arange(r.left() + (23 if int((y - r.top()) / 46) % 2 else 0), r.right(), 46):
            c.drawCircle(x, y, 30, stroke_paint(mix(col, (255, 255, 255), 0.35), 1.2, 60)); c.drawCircle(x, y, 18, stroke_paint(mix(col, (0, 0, 0), 0.2), 1.0, 40))


def _jewel(c, x, y, r=11):
    c.drawCircle(x, y, r + 5, fill_paint((230, 230, 236))); c.drawCircle(x, y, r, fill_paint(RUBY, shader=skia.GradientShader.MakeRadial((x - r * 0.3, y - r * 0.3), r * 1.4, [rgb((255, 140, 160)), rgb(RUBY), rgb((90, 10, 30))])))


def _escape_wheel(c, x, y, r, ang, col=STEEL):
    p = skia.Path(); n = 15
    for k in range(n):
        a0 = ang + TAU * k / n; a1 = a0 + TAU / n * 0.55; a2 = a0 + TAU / n
        pts = [(x + r * 0.78 * math.cos(a0), y + r * 0.78 * math.sin(a0)), (x + r * math.cos(a1), y + r * math.sin(a1)), (x + r * 0.95 * math.cos(a1 + 0.06), y + r * 0.95 * math.sin(a1 + 0.06)), (x + r * 0.78 * math.cos(a2), y + r * 0.78 * math.sin(a2))]
        for j, q in enumerate(pts): (p.moveTo if (k == 0 and j == 0) else p.lineTo)(*q)
    p.close()
    c.save(); c.translate(4, 7); c.drawPath(p, fill_paint((0, 0, 0), 110, blur=6)); c.restore()
    c.drawPath(p, fill_paint(col, shader=skia.GradientShader.MakeRadial((x - r * 0.3, y - r * 0.3), r * 1.4, [rgb((245, 246, 250)), rgb(col), rgb(mix(col, (0, 0, 0), 0.4))])))
    for k in range(4):
        a = ang + k * TAU / 4; c.drawLine(x, y, x + r * 0.7 * math.cos(a), y + r * 0.7 * math.sin(a), stroke_paint(mix(col, (0, 0, 0), 0.25), 6))
    _jewel(c, x, y, 8)


def _balance(c, x, y, r, ang, breathe):
    pts = [(x + (6 + 2.4 * a * (1 + 0.12 * breathe)) * math.cos(a + ang * 0.6), y + (6 + 2.4 * a * (1 + 0.12 * breathe)) * math.sin(a + ang * 0.6)) for a in np.linspace(0, 8 * math.pi, 220)]
    c.drawPath(polyline(pts), stroke_paint((60, 90, 200), 2.2))
    c.save(); c.translate(x, y); c.rotate(math.degrees(ang))
    c.drawCircle(4, 8, r, stroke_paint((0, 0, 0), 18, 100, blur=6))
    c.drawCircle(0, 0, r, stroke_paint(BRASS, 16)); c.drawCircle(0, 0, r, stroke_paint((255, 240, 200), 3, 160))
    for k in range(3):
        a = k * TAU / 3; c.drawLine(0, 0, r * math.cos(a), r * math.sin(a), stroke_paint(BRASS, 9))
    for k in range(8):
        a = k * TAU / 8 + 0.2; _screw(c, (r + 2) * math.cos(a), (r + 2) * math.sin(a), 6)
    c.restore(); _jewel(c, x, y, 9)


def hiw_watch(path, seed=1, text=True, dry=False, plate=None, wind_secs=3.0, slow_secs=8.0, labels=True, steps=True,
              l1="HOW A MECHANICAL WATCH TICKS", l2="NO BATTERY, JUST A SPRING"):
    rng = np.random.default_rng(seed)
    pcol = PLATES.get(plate or list(PLATES)[seed % len(PLATES)], PLATES["gold"])
    T_W = 0.4; T_RUN = T_W + wind_secs + 2.4; T_FAST = T_RUN + slow_secs; T_PAY = T_FAST + 4.6; total = T_PAY + 3.2
    # phase of the balance (slow 0.5 Hz, ramps to 4 Hz)
    nf = int(total * FPS); ph = np.zeros(nf); f_ = 0.0; beats = []
    for i in range(1, nf):
        t = i / FPS
        f_ = 0.0 if t < T_RUN else (0.5 if t < T_FAST else 0.5 + 3.5 * _ease((t - T_FAST) / 1.6))
        ph[i] = ph[i - 1] + TAU * f_ / FPS
        if int(ph[i] / math.pi) > int(ph[i - 1] / math.pi): beats.append(t)
    amp = 1.25
    cam = _Cam([(0, 560, 900, 0.95), (T_W + 0.3, 760, 760, 1.15), (T_W + wind_secs, 520, 760, 1.0), (T_RUN - 0.4, 520, 900, 1.0),
                (T_RUN + 1.5, 520, 1110, 1.7), (T_FAST - 0.5, 560, 1130, 1.7), (T_FAST + 2.0, 560, 950, 0.98), (total, 560, 940, 0.95)])
    A = Audio(); V = Writer(path, dry); fr = Frame()
    _put(A, 0, _hum(total, 60.0), 0.02)
    _put(A, T_W + 0.2, _ratchet(wind_secs - 0.3, 14.0, 2600.0, 2, 0.6), 0.32)
    for k, tb in enumerate(beats):
        fast = tb > T_FAST + 0.4
        _put(A, tb, _tick(4200.0 if k % 2 == 0 else 3600.0, 0.05, k % 2 == 1), 0.38 if not fast else 0.30)
    _chime(A, T_PAY, 81, 0.20, (0, 4, 7, 12), 0.06, 1.8)
    vig = _vignette(); bgsh = skia.GradientShader.MakeLinear([(0, 0), (0, H)], [rgb((24, 24, 28)), rgb((8, 8, 10))])
    plate_img = None
    for f in range(nf):
        t = f / FPS
        if dry: V.write(None); continue
        th = amp * math.sin(ph[f]) * (1.0 if t >= T_RUN else 0.0); nb = int(ph[f] / math.pi)
        within = (ph[f] % math.pi) / math.pi
        esc_adv = nb + _ease(min(1.0, within / 0.18))                    # quick step then hold
        esc = -esc_adv * TAU / 30
        sg = 1 if nb % 2 == 0 else -1
        fork = 0.18 * (-sg + 2 * sg * _ease(min(1.0, within / 0.18))) if t >= T_RUN else 0.18
        wind = _ease((t - T_W) / wind_secs) if t >= T_W else 0.0
        c = fr.c; c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=bgsh))
        cam.push(c, t)
        if plate_img is None:
            s = skia.Surface(1500, 1300); sc = s.getCanvas(); sc.translate(150, 300)
            sc.drawCircle(560, 940, 640, fill_paint((40, 40, 44))); sc.save(); pth = skia.Path(); pth.addCircle(560, 940, 610); sc.clipPath(pth, doAntiAlias=True)
            _perlage(sc, skia.Rect(-100, 300, 1200, 1600), pcol, seed); sc.restore(); sc.drawCircle(560, 940, 610, stroke_paint(mix(pcol, (255, 255, 255), 0.4), 6))
            plate_img = s.makeImageSnapshot()
        c.drawImage(plate_img, -150, -300)
        # crown + winding
        c.drawRoundRect(skia.Rect(1120, 640, 1200, 760), 18, 18, fill_paint(STEEL));
        for k in range(8): c.drawLine(1130 + k * 9 + (t * 40 * (1 if t < T_W + wind_secs else 0)) % 9, 640, 1130 + k * 9 + (t * 40 * (1 if t < T_W + wind_secs else 0)) % 9, 760, stroke_paint((120, 124, 132), 2))
        c.drawRect(skia.Rect(1060, 690, 1120, 710), fill_paint(STEEL))
        # barrel with mainspring
        bx, by, br = BAR
        _gear(c, bx, by, br, 60, wind * 2.0 + esc * 0.002, BRASS, spokes=0)
        c.drawCircle(bx, by, br * 0.78, fill_paint((40, 36, 30)))
        turns = 6 + 6 * wind
        pts = [(bx + (14 + (br * 0.72 - 14) * a / (turns * TAU)) * math.cos(a + wind * 5), by + (14 + (br * 0.72 - 14) * a / (turns * TAU)) * math.sin(a + wind * 5)) for a in np.linspace(0, turns * TAU, 500)]
        c.drawPath(polyline(pts), stroke_paint((190, 196, 210), 2.4)); _jewel(c, bx, by, 10)
        # train (steps with the escape wheel)
        _gear(c, *CENTER, 64, -esc * 0.04 + wind * 0.4, BRASS, 4); _jewel(c, CENTER[0], CENTER[1])
        _gear(c, *THIRD, 50, esc * 0.2 - wind * 1.5, BRASS, 4); _jewel(c, THIRD[0], THIRD[1])
        _gear(c, *FOURTH, 48, -esc * 0.9, BRASS, 5); _jewel(c, FOURTH[0], FOURTH[1])
        _escape_wheel(c, *ESC, esc)
        # pallet fork
        fx, fy = FORK
        c.save(); c.translate(fx, fy); c.rotate(math.degrees(fork if t >= T_RUN else 0.0))
        c.drawPath(polyline([(-140, -40), (-20, -14), (180, 84), (196, 104), (176, 112), (-24, 14), (-150, -22)], True), fill_paint(STEEL, shader=skia.GradientShader.MakeLinear([(-150, -40), (190, 110)], [rgb((240, 242, 246)), rgb(STEEL), rgb((100, 104, 114))])))
        c.drawRoundRect(skia.Rect(-150, -50, -122, -18), 4, 4, fill_paint(RUBY)); c.drawRoundRect(skia.Rect(-92, -4, -64, 28), 4, 4, fill_paint(RUBY))
        c.restore(); _jewel(c, fx, fy, 8)
        # balance
        _balance(c, *BAL, th, math.sin(ph[f]))
        # little dial (seconds) top right
        dx, dy = 960.0, 1040.0; sec = len([b for b in beats if b <= t]) / 8.0 if t >= T_FAST else len([b for b in beats if b <= t]) / 8.0
        c.drawCircle(dx, dy, 96, fill_paint((246, 244, 236))); c.drawCircle(dx, dy, 96, stroke_paint((60, 60, 64), 5))
        for k in range(12): a = k * TAU / 12; c.drawLine(dx + 78 * math.cos(a), dy + 78 * math.sin(a), dx + 90 * math.cos(a), dy + 90 * math.sin(a), stroke_paint((40, 40, 44), 3))
        sa = -math.pi / 2 + TAU * (sec % 60) / 60
        c.drawLine(dx, dy, dx + 80 * math.cos(sa), dy + 80 * math.sin(sa), stroke_paint((200, 30, 40), 3)); c.drawCircle(dx, dy, 6, fill_paint((40, 40, 44)))
        c.restore()
        c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=vig))
        if text:
            c.drawRect(skia.Rect(0, 0, W, 380), fill_paint((0, 0, 0), 0, shader=skia.GradientShader.MakeLinear([(0, 0), (0, 380)], [rgb((0, 0, 0), 245), rgb((0, 0, 0), 235), rgb((0, 0, 0), 0)], [0, 0.6, 1])))
            title(c, l1, l2, 170, 64)
            def S(x, y):
                cx, cy, zz = cam.at(t); return W / 2 + (x - cx) * zz, H / 2 - 60 + (y - cy) * zz
            if labels:
                for (wx, wy, tx, ty, s_, t0, t1) in ((BAR[0], BAR[1], 300, 440, "MAINSPRING", T_W + 0.3, T_RUN - 0.6), (CENTER[0], CENTER[1], 760, 440, "GEAR TRAIN", T_W + wind_secs, T_RUN),
                                                     (ESC[0], ESC[1], 300, 1300, "ESCAPE WHEEL", T_RUN + 1.4, T_RUN + 5.0), (FORK[0] + 40, FORK[1] + 20, 820, 560, "PALLET FORK", T_RUN + 2.0, T_RUN + 5.5),
                                                     (BAL[0], BAL[1], 760, 1340, "BALANCE WHEEL", T_FAST + 1.6, T_PAY)):
                    if t0 <= t < t1:
                        a = int(255 * min(1, (t - t0) / 0.25, (t1 - t) / 0.25)); px_, py_ = S(wx, wy)
                        if 0 < px_ < W and 330 < py_ < 1460: _label(c, px_, py_, tx, ty, s_, a)
            if steps:
                if t < T_W + wind_secs: lab = "1. WINDING COILS THE MAINSPRING"
                elif t < T_RUN: lab = "2. GEARS CARRY ITS PUSH DOWN"
                elif t < T_RUN + slow_secs * 0.5: lab = "3. THE FORK LETS OUT 1 TOOTH PER SWING"
                elif t < T_FAST: lab = "SLOW MOTION: TICK... TOCK..."
                elif t < T_PAY: lab = "4. REAL SPEED: 4 SWINGS A SECOND"
                else: lab = None
                _step(c, lab, 255)
            if T_RUN <= t < T_FAST: draw_text(c, "SLOW-MO ×8", 900, 380, 34, YELLOW, stroke=0, shadow=False)
            if t >= T_PAY: _payoff(c, "28,800 TICKS AN HOUR", "8 every second, from one spring", int(255 * _ease((t - T_PAY) / 0.3)), 1150, (255, 210, 110))
        V.write(fr)
    return V.close(A)


def fit_hiw_watch(start=1, lo=18, hi=36, **kw):
    return start, hiw_watch(None, start, dry=True, **kw)


TEMPLATES = {"hiw_watch": {"fn": hiw_watch, "fit": fit_hiw_watch, "inspo": "in-20261129-hiw6", "engine": "engine2",
                           "desc": "How a mechanical watch ticks: winding coils the mainspring, gear train, escape wheel + pallet fork release one tooth per balance swing (slow-mo, then real 4 Hz), seconds dial, 28,800 TICKS AN HOUR.",
                           "knobs": ["plate (gold/silver/rose)", "wind_secs", "slow_secs", "labels", "steps", "l1", "l2"],
                           "title": "How a watch ticks with no battery ⌚ #shorts #satisfying"}}
