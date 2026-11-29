from auto_bounce2 import *
"""How-it-works series 6/6 (in-20261129-hiw6, ATM card-reader style): HOW A VENDING MACHINE DROPS YOUR SNACK.

Side cutaway of a snack machine: four shelves of packs queued between steel spiral coils, a motor behind each coil, the
front glass, the delivery bin with its flap and an infrared drop-sensor beam, and the coin chute. Two coins rattle down
the chute (credit on the little display), B4 is keyed in (beeps), the B-row motor turns the spiral one full turn and the
coil screws every pack forward one pitch until the front pack tips over the edge and falls. Twist (seed or stuck=True):
the pack snags on the edge, the drop sensor sees nothing, so the machine spins again and it drops. ENJOY!
Sound: coin clinks + rattle, validator beep, key beeps, motor whir + coil creak, pack fall thump, sensor beep, chime.

hiw_vending(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 19-22 s).
"""
from auto_inspo_mech import _Cam, _glow, _led, _label, _step, _vignette, _payoff, _oled, _ease, _eout, _lerp, STEEL, OLED
from auto_inspo_sfx import _put, _metal, _beep, _servo, _motor as _motor_snd, _thump, _plastic, _click, _chime, _hum, _ratchet

ROWS = [560.0, 730.0, 900.0, 1070.0]; X_BACK, X_FRONT, PITCH = 230.0, 770.0, 108.0
SNACK_COLS = [(230, 60, 60), (255, 190, 40), (60, 140, 240), (60, 190, 110), (180, 80, 220), (255, 130, 40), (40, 200, 210)]
CABS = {"red": (150, 30, 36), "blue": (30, 60, 140), "black": (40, 42, 48), "green": (20, 110, 70)}


def _snack(c, x, ybot, col, w=74, h=120, ang=0.0, label=True):
    c.save(); c.translate(x, ybot - h / 2); c.rotate(ang)
    r = skia.Rect(-w / 2, -h / 2, w / 2, h / 2)
    c.drawRoundRect(r, 14, 14, fill_paint(col, shader=skia.GradientShader.MakeLinear([(-w / 2, 0), (w / 2, 0)], [rgb(mix(col, (0, 0, 0), 0.3)), rgb(mix(col, (255, 255, 255), 0.3)), rgb(col), rgb(mix(col, (0, 0, 0), 0.35))])))
    for yy in (-h / 2 + 8, h / 2 - 8): c.drawLine(-w / 2 + 4, yy, w / 2 - 4, yy, stroke_paint(mix(col, (0, 0, 0), 0.35), 4))
    if label: c.drawOval(skia.Rect(-w * 0.34, -h * 0.18, w * 0.34, h * 0.18), fill_paint((255, 255, 255), 210))
    c.restore()


def _coil(c, y, phase, front=True):
    """Side view of a steel helix along the shelf: a sine; the front half bright, the back half dim."""
    xs = np.linspace(X_BACK, X_FRONT, 260); ang = TAU * (xs - X_BACK) / PITCH - phase
    ys = y - 62 + 54 * np.sin(ang); fr_ = np.cos(ang) > 0
    for want, col, w in ((False, (90, 94, 104), 5), (True, (225, 228, 236), 6)):
        if want != front: continue
        seg = []
        for x_, y_, f_ in zip(xs, ys, fr_):
            if f_ == want: seg.append((x_, y_))
            elif len(seg) > 1: c.drawPath(polyline(seg), stroke_paint(col, w)); seg = []
            else: seg = []
        if len(seg) > 1: c.drawPath(polyline(seg), stroke_paint(col, w))


def hiw_vending(path, seed=1, text=True, dry=False, stuck=None, cab=None, row=1, col_=4, labels=True, steps=True,
                l1="HOW A VENDING MACHINE WORKS", l2="THE SPIRAL TRICK"):
    rng = np.random.default_rng(seed)
    stuck = bool(rng.random() < 0.5) if stuck is None else bool(stuck)
    ccol = CABS.get(cab or list(CABS)[seed % len(CABS)], CABS["red"])
    cols = [[SNACK_COLS[int(rng.integers(len(SNACK_COLS)))]] * 6 for _ in range(4)]
    T_COIN = 3.4; T_KEY = T_COIN + 3.0; T_SPIN = T_KEY + 2.2; SPIN = 5.0; T_SPIN2 = 1e9
    T_TIP = T_SPIN + SPIN * 0.5
    if stuck: T_SPIN2 = T_SPIN + SPIN + 2.2; T_TIP = T_SPIN2 + SPIN * 0.42
    T_LAND = T_TIP + 0.9; T_PAY = max(T_LAND, (T_SPIN2 + SPIN) if stuck else (T_SPIN + SPIN)) + 0.6; total = T_PAY + 4.0
    y_row = ROWS[row]; key = "ABCD"[row] + str(col_)
    def turns(t):
        u = _ease((t - T_SPIN) / SPIN) if t >= T_SPIN else 0.0
        if stuck and t >= T_SPIN2: u += _ease((t - T_SPIN2) / SPIN) * 0.35
        return u
    cam = _Cam([(0, 560, 930, 0.95), (T_COIN - 0.2, 760, 620, 1.35), (T_KEY, 720, 700, 1.15), (T_SPIN, 520, y_row - 20, 1.45),
                (T_TIP, 650, y_row + 80, 1.35), (T_LAND, 560, 1150, 1.15), (total, 560, 960, 0.95)])
    A = Audio(); V = Writer(path, dry); fr = Frame()
    _put(A, 0, _hum(total, 120.0), 0.04)
    for k in range(2):
        tc = T_COIN + 0.2 + k * 1.3
        for j in range(5): _put(A, tc + 0.12 * j + 0.02 * j * j, _metal(float(rng.uniform(2200, 3200)), 0.35), 0.18 * (1 - 0.12 * j))
        _put(A, tc + 0.9, _beep(1600.0, 0.1), 0.2)
    for k in range(2): _put(A, T_KEY + 0.3 + k * 0.6, _beep(1200.0 + 300 * k, 0.12), 0.3)
    _put(A, T_KEY + 1.4, _beep(2000.0, 0.2), 0.2)
    for ts, d in ((T_SPIN, SPIN),) + (((T_SPIN2, SPIN * 0.4),) if stuck else ()):
        _put(A, ts, _servo(d, 260.0, 300.0, 24.0), 0.34); _put(A, ts, _motor_snd(d, 80.0, 0.5), 0.18); _put(A, ts + 0.2, _ratchet(d - 0.3, 6.0, 900.0, 3), 0.10)
    if stuck: _put(A, T_SPIN + SPIN + 0.6, _beep(500.0, 0.25, False), 0.3); _put(A, T_SPIN + SPIN + 1.0, _beep(500.0, 0.25, False), 0.3)
    _put(A, T_TIP, _plastic(700.0, 0.12), 0.25); _put(A, T_LAND, _thump(140.0, 0.3), 0.6); _put(A, T_LAND + 0.18, _thump(170.0, 0.2), 0.25)
    _put(A, T_LAND - 0.25, _beep(3000.0, 0.08), 0.15)
    _chime(A, T_PAY, 76, 0.22, (0, 4, 7, 12), 0.07, 2.0)
    vig = _vignette(); bgsh = skia.GradientShader.MakeLinear([(0, 0), (0, H)], [rgb((28, 30, 38)), rgb((9, 10, 13))])
    nf = int(total * FPS)
    for f in range(nf):
        t = f / FPS
        if dry: V.write(None); continue
        ph = turns(t) * TAU
        c = fr.c; c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=bgsh))
        cam.push(c, t)
        c.drawRect(skia.Rect(-400, 380, 1500, 1520), fill_paint((30, 32, 40)))
        cabr = skia.Rect(110, 400, 990, 1450)
        c.drawRoundRect(cabr.makeOffset(6, 12), 24, 24, fill_paint((0, 0, 0), 150, blur=16)); c.drawRoundRect(cabr, 24, 24, fill_paint(ccol))
        inner = skia.Rect(150, 430, 800, 1190); c.drawRect(inner, fill_paint((22, 24, 30)))
        c.drawRect(skia.Rect(150, 430, 210, 1190), fill_paint((40, 42, 50)))
        for r_, y in enumerate(ROWS):
            c.drawRect(skia.Rect(160, y - 140, 228, y - 20), fill_paint((16, 16, 18))); c.drawCircle(214, y - 62, 14, fill_paint(STEEL))                       # motor
            c.drawRect(skia.Rect(X_BACK - 20, y, X_FRONT + 10, y + 12), fill_paint((150, 154, 164)))                                                           # tray
            _coil(c, y, ph if r_ == row else 0.0, front=False)
            adv = turns(t) if r_ == row else 0.0
            for k in range(5):
                x = X_BACK + PITCH * (k + 0.5) + adv * PITCH
                if r_ == row and k == 4:
                    if t >= T_TIP:
                        x = min(X_BACK + PITCH * 4.5 + turns(T_TIP) * PITCH, 790.0)
                        u = t - T_TIP; fall = min(u, T_LAND - T_TIP)
                        xx = x + 120 * fall; yy = y + 0.5 * 2400 * fall * fall; ang = 25 + min(1.0, fall / 0.5) * 70
                        if t >= T_LAND: xx, yy, ang = x + 120 * (T_LAND - T_TIP), 1380 - 40 * abs(math.sin((t - T_LAND) * 12)) * math.exp(-(t - T_LAND) * 6), 90
                        _snack(c, min(xx, 700), min(yy, 1380), cols[r_][k], ang=ang); continue
                    tilt = 0.0
                    if stuck and x > 790: x = 790.0                                  # snagged: hangs over the lip
                    if x > 760: tilt = 25 * min(1.0, (x - 760) / 30)
                    _snack(c, x, y, cols[r_][k], ang=tilt); continue
                if x < X_FRONT - 10: _snack(c, x, y, cols[r_][k])
            _coil(c, y, ph if r_ == row else 0.0, front=True)
            draw_text(c, "ABCD"[r_], 186, y - 158, 26, WHITE, stroke=0, shadow=False)
        # glass + bin + sensor
        c.drawRect(skia.Rect(800, 430, 824, 1190), fill_paint((180, 210, 240), 70)); c.drawLine(806, 440, 806, 1180, stroke_paint((255, 255, 255), 3, 80))
        c.drawRect(skia.Rect(150, 1210, 800, 1420), fill_paint((14, 14, 16))); c.drawRect(skia.Rect(150, 1210, 800, 1420), stroke_paint((90, 94, 104), 3))
        beam = T_LAND - 0.3 <= t < T_LAND - 0.05
        c.drawLine(160, 1230, 790, 1230, stroke_paint((255, 40, 40), 6 if beam else 2, 200 if beam else 90, blur=4 if beam else 0))
        flap = 0.0
        c.drawRect(skia.Rect(800, 1250, 830, 1410), fill_paint((60, 62, 70)))
        # coin chute (right panel)
        c.drawRect(skia.Rect(830, 430, 980, 1190), fill_paint(mix(ccol, (0, 0, 0), 0.25)))
        rails = [(860, 470), (950, 540), (860, 610), (950, 680), (870, 760)]
        c.drawPath(polyline(rails), stroke_paint((150, 154, 164), 5))
        for k in range(2):
            tc = T_COIN + 0.2 + k * 1.3
            if tc <= t < tc + 0.9:
                u = (t - tc) / 0.9 * (len(rails) - 1); j = min(int(u), len(rails) - 2); v = u - j
                cx_ = _lerp(rails[j][0], rails[j + 1][0], v); cy_ = _lerp(rails[j][1], rails[j + 1][1], v) - 18
                c.drawCircle(cx_, cy_, 16, fill_paint((230, 190, 80))); c.drawCircle(cx_, cy_, 16, stroke_paint((150, 110, 30), 2))
        _led(c, 915, 800, (60, 255, 120), on=t >= T_COIN + 1.1, r=8)
        c.restore()
        c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=vig))
        # little display (screen space)
        credit = 0.0 if t < T_COIN + 1.1 else (0.75 if t < T_COIN + 2.4 else 1.50)
        if t < T_KEY: lines = [f"CREDIT ${credit:.2f}", "SELECT ITEM"]
        elif t < T_KEY + 0.9: lines = [f"CREDIT ${credit:.2f}", key[0] + "_"]
        elif t < T_SPIN: lines = [f"CREDIT ${credit:.2f}", key]
        elif t < T_PAY: lines = ["VENDING", key] if not (stuck and T_SPIN + SPIN < t < T_SPIN2) else ["NO DROP SEEN", "RETRYING"]
        else: lines = ["THANK YOU", "ENJOY!"]
        _oled(c, skia.Rect(730, 380, 1040, 500), lines, OLED, 1.0, 40, bezel=False)
        if text:
            c.drawRect(skia.Rect(0, 0, W, 330), fill_paint((0, 0, 0), 0, shader=skia.GradientShader.MakeLinear([(0, 0), (0, 330)], [rgb((0, 0, 0), 210), rgb((0, 0, 0), 0)])))
            title(c, l1, l2, 170, 66)
            def S(x, y):
                cx, cy, zz = cam.at(t); return W / 2 + (x - cx) * zz, H / 2 - 60 + (y - cy) * zz
            if labels:
                for (wx, wy, tx, ty, s_, t0, t1) in ((450, ROWS[0] - 62, 300, 470, "SPIRAL COIL", 0.3, T_COIN), (200, ROWS[2] - 80, 300, 1300, "MOTOR", 0.8, T_COIN),
                                                     (480, 1300, 780, 1330, "DELIVERY BIN", 1.3, T_COIN), (900, 600, 760, 560, "COIN CHUTE", T_COIN, T_KEY),
                                                     (480, 1230, 300, 1330, "DROP SENSOR", T_LAND - 0.4, T_LAND + 1.0)):
                    if t0 <= t < t1:
                        a = int(255 * min(1, (t - t0) / 0.25, (t1 - t) / 0.25)); px_, py_ = S(wx, wy)
                        if 0 < px_ < W and 330 < py_ < 1460: _label(c, px_, py_, tx, ty, s_, a)
            if steps:
                if t < T_COIN: lab = "EVERY SNACK SITS IN A SPIRAL"
                elif t < T_KEY: lab = "1. COINS ARE CHECKED AND COUNTED"
                elif t < T_SPIN: lab = f"2. YOU PICK {key}"
                elif stuck and T_SPIN + SPIN * 0.8 < t < T_SPIN2: lab, = ("STUCK! THE SENSOR SAW NOTHING...",)
                elif t < T_PAY: lab = "3. ONE TURN SCREWS EVERY SNACK FORWARD"
                else: lab = None
                _step(c, lab, 255, col=(255, 120, 120) if (stuck and T_SPIN + SPIN * 0.8 < t < T_SPIN2) else WHITE)
            if t >= T_PAY: _payoff(c, "ENJOY!", "one turn = one snack" if not stuck else "the drop sensor makes it try again", int(255 * _ease((t - T_PAY) / 0.3)), 1150, (255, 200, 80))
        V.write(fr)
    return V.close(A)


def fit_hiw_vending(start=1, lo=18, hi=36, **kw):
    return start, hiw_vending(None, start, dry=True, **kw)


TEMPLATES = {"hiw_vending": {"fn": hiw_vending, "fit": fit_hiw_vending, "inspo": "in-20261129-hiw6", "engine": "engine2",
                             "desc": "How a vending machine works: side cutaway, coins down the chute, key B4, the spiral turns and screws the snacks forward, the front one drops (or snags, the drop sensor triggers a re-spin), ENJOY!",
                             "knobs": ["stuck (None=seed)", "cab (red/blue/black/green)", "row (0-3)", "col_", "labels", "steps", "l1", "l2"],
                             "title": "How a vending machine actually drops your snack 🍫 #shorts #satisfying"}}
