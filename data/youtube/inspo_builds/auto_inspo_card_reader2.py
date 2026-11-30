from auto_bounce2 import *
"""Inspo in-20261125-psvg (Bounce Theory): inside an ATM card reader. v2, rebuilt 2026-11-29 from the real reel.

Shots (timed like the reel): (1) close on the dark ATM front: a hand slides a navy card into the slot, blue LED, beep.
(2) the front panel slides away and the camera pans into the machine: brass spoked gears, black timing belts, steel
rollers, a stepper motor, wiring, red/blue LEDs; the rollers pull the card in (motor whir + belt ticks). (3) the card hits
the stop, the green OLED says CARD DETECTED (double beep). (4) push in on the contact head: eight gold spring fingers
lower onto the chip (solenoid hum), touch, chatter, blue arcs + sparks. (5) tilt up: the board's traces light up and
data races to the processor (steady data tone). (6) pull out: CARD VERIFIED SUCCESSFULLY + chime (or CARD DECLINED).
Callout labels name the parts; a step pill explains each stage. Quiet machine hum under everything, no music.

card_reader2(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 22 s).
"""
from auto_inspo_mech import (_Cam, _plate, _screw, _gear, _roller, _belt, _spring, _wire, _motor, _pcb, _oled, _led, _glow, _bolt,
                             _Sparks, _flow, _label, _step, _vignette, _payoff, _ease, _eout, _lerp, BRASS, STEEL, OLED, GOLD)
from auto_inspo_sfx import _put, _hum, _beep, _servo, _motor as _motor_snd, _ratchet, _clunk, _chatter, _zap, _datatone, _chime, _click, _whoosh, _bell
import functools

CARD_COLS = [(24, 42, 96), (16, 18, 26), (120, 24, 52), (8, 96, 92), (82, 36, 150), (150, 92, 16)]
CARD_NAMES = ["DEBIT", "PLATINUM", "CASH CARD", "STUDENT", "GOLD", "TRAVEL"]
TRACK_Y = 905.0; L_CARD, D_CARD, SKEW = 420.0, 150.0, 70.0; CW, CH = 440, 277
X_OUT, X_IN, X_STOP = -330.0, 70.0, 560.0
STEPS = ["1. ROLLERS PULL THE CARD IN", "2. A SENSOR FINDS THE CHIP", "3. GOLD PINS TOUCH THE CHIP", "4. CHIP SIGNS A ONE-TIME CODE", "5. THE BANK CHECKS IT"]


@functools.lru_cache(maxsize=12)
def _card_img(col, name, digits):
    s = skia.Surface(CW, CH); c = s.getCanvas(); c.clear(skia.Color(0, 0, 0, 0)); r = skia.Rect(0, 0, CW, CH)
    c.drawRoundRect(r, 22, 22, fill_paint(col, shader=skia.GradientShader.MakeLinear([(0, 0), (CW, CH)], [rgb(mix(col, (255, 255, 255), 0.22)), rgb(col), rgb(mix(col, (0, 0, 0), 0.35))])))
    c.save(); c.clipRRect(skia.RRect.MakeRectXY(r, 22, 22), True)
    for k in range(14):
        p = skia.Path(); p.moveTo(-20, 40 + k * 18)
        for x in range(0, CW + 40, 40): p.lineTo(x, 40 + k * 18 + 14 * math.sin(x / 70 + k * 0.5))
        c.drawPath(p, stroke_paint(mix(col, (140, 190, 255), 0.5), 1.2, 60))
    c.restore()
    cx, cy, w, h = 52, 92, 76, 60
    c.drawRoundRect(skia.Rect(cx, cy, cx + w, cy + h), 10, 10, fill_paint(GOLD, shader=skia.GradientShader.MakeLinear([(cx, cy), (cx + w, cy + h)], [rgb((255, 232, 150)), rgb((214, 162, 52)), rgb((248, 206, 104))])))
    for yy in (cy + h / 3, cy + 2 * h / 3): c.drawLine(cx, yy, cx + w * 0.38, yy, stroke_paint((150, 104, 30), 1.6)); c.drawLine(cx + w * 0.62, yy, cx + w, yy, stroke_paint((150, 104, 30), 1.6))
    c.drawRoundRect(skia.Rect(cx + w * 0.38, cy + h * 0.2, cx + w * 0.62, cy + h * 0.8), 5, 5, stroke_paint((150, 104, 30), 1.6))
    c.drawLine(cx + w / 2, cy, cx + w / 2, cy + h * 0.2, stroke_paint((150, 104, 30), 1.6)); c.drawLine(cx + w / 2, cy + h * 0.8, cx + w / 2, cy + h, stroke_paint((150, 104, 30), 1.6))
    w_ = E.text_w(name, 28); draw_text(c, name, CW - 24 - w_, 50, 28, (240, 240, 250), stroke=0, shadow=False, align="left")
    draw_text(c, "4921  " + digits[:4] + "  " + digits[4:8] + "  " + digits[8:], 36, 214, 32, (225, 228, 240), stroke=0, shadow=False, align="left")
    draw_text(c, "VALID 09/31", 36, 252, 20, (200, 205, 220), stroke=0, shadow=False, align="left")
    c.drawRoundRect(r, 22, 22, stroke_paint(mix(col, (255, 255, 255), 0.45), 2, 170))
    return s.makeImageSnapshot()


def _card_matrix(x):
    """Local card pixels (0..CW, 0..CH) -> world: lying flat, far edge up, near edge down + skewed left."""
    m = skia.Matrix(); m.setPolyToPoly([skia.Point(0, 0), skia.Point(CW, 0), skia.Point(CW, CH), skia.Point(0, CH)],
                                        [skia.Point(x + SKEW, TRACK_Y - D_CARD / 2), skia.Point(x + SKEW + L_CARD, TRACK_Y - D_CARD / 2),
                                         skia.Point(x + L_CARD, TRACK_Y + D_CARD / 2), skia.Point(x, TRACK_Y + D_CARD / 2)])
    return m


def _draw_card(c, x, img):
    m = _card_matrix(x)
    edge = [m.mapXY(0, CH), m.mapXY(CW, CH)]
    c.drawPath(polyline([(edge[0].x(), edge[0].y()), (edge[1].x(), edge[1].y()), (edge[1].x(), edge[1].y() + 7), (edge[0].x(), edge[0].y() + 7)], True), fill_paint((10, 12, 20)))
    c.save(); c.concat(m); c.drawImage(img, 0, 0, skia.SamplingOptions(skia.FilterMode.kLinear)); c.restore()
    p = m.mapXY(52 + 38, 92 + 30); return p.x(), p.y()


def _hand(c, x, y, a=255):
    skin, line = (226, 176, 142), (150, 100, 76)
    sh = skia.GradientShader.MakeLinear([(x - 300, y - 80), (x, y + 100)], [rgb(mix(skin, (255, 255, 255), 0.15), a), rgb(skin, a), rgb(mix(skin, (0, 0, 0), 0.25), a)])
    c.drawRoundRect(skia.Rect(x - 330, y - 40, x - 40, y + 120), 80, 80, fill_paint(skin, a, shader=sh))
    for k in range(3):
        c.drawRoundRect(skia.Rect(x - 120 + k * 8, y + 30 + k * 26, x + 20 - k * 22, y + 62 + k * 26), 16, 16, fill_paint(skin, a, shader=sh))
        c.drawRoundRect(skia.Rect(x - 120 + k * 8, y + 30 + k * 26, x + 20 - k * 22, y + 62 + k * 26), 16, 16, stroke_paint(line, 1.5, int(a * 0.6)))
    c.drawRoundRect(skia.Rect(x - 90, y - 52, x + 30, y - 10), 22, 22, fill_paint(skin, a, shader=sh))
    c.drawRoundRect(skia.Rect(x - 90, y - 52, x + 30, y - 10), 22, 22, stroke_paint(line, 1.5, int(a * 0.6)))
    c.drawRoundRect(skia.Rect(x - 6, y - 46, x + 24, y - 18), 9, 9, fill_paint((246, 212, 196), a))


def _head(c, x, y_up, drop, chip_y, pcb_seed):
    """Contact head: board + steel bracket + 8 gold leaf-spring fingers. drop 0..1 lowers the tips onto chip_y."""
    _pcb(c, skia.Rect(x - 150, y_up - 210, x + 210, y_up - 70), pcb_seed)
    br = skia.Rect(x - 110, y_up - 90, x + 110, y_up - 40)
    _plate(c, br, STEEL, 6, screws=False)
    for sx in (br.left() + 14, br.right() - 14): _screw(c, sx, br.centerY(), 7)
    tip_y = _lerp(y_up + 10, chip_y - 8, drop)
    for k in range(8):
        fx = x - 84 + k * 24; mid = (fx + 10, (y_up - 40 + tip_y) / 2)
        p = skia.Path(); p.moveTo(fx, y_up - 44); p.quadTo(mid[0] + 14, mid[1], fx + 4 - 16 * drop, tip_y)
        c.drawPath(p, stroke_paint((120, 84, 24), 9)); c.drawPath(p, stroke_paint(GOLD, 6.5)); c.drawPath(p, stroke_paint((255, 240, 190), 2, 160))
        c.drawCircle(fx + 4 - 16 * drop, tip_y, 5.5, fill_paint((255, 226, 140)))
    return [(x - 80 + k * 24 - 16 * drop, tip_y) for k in range(8)]


def card_reader2(path, seed=1, text=True, dry=False, card=None, name=None, outcome="approved", speed=170.0, labels=True, steps=True,
                 l1="HOW AN ATM READS YOUR CARD", l2="INSIDE THE MACHINE"):
    rng = np.random.default_rng(seed)
    col = tuple(card) if card else CARD_COLS[int(rng.integers(len(CARD_COLS)))]
    name = name or CARD_NAMES[int(rng.integers(len(CARD_NAMES)))]; digits = "".join(str(int(d)) for d in rng.integers(0, 10, 12))
    ok = outcome != "declined"
    T_PUSH, T_BEEP = 1.9, 2.0; T_GRAB = 2.4; T_STOP = T_GRAB + (X_STOP - X_IN) / speed; T_DET = T_STOP + 0.25
    T_LOWER = T_DET + 1.9; T_TOUCH = T_LOWER + 2.3; T_ARC = T_TOUCH + 1.5; T_DATA = T_ARC + 1.8; T_RES = T_DATA + 2.6; total = T_RES + 3.2
    HEAD_X, HEAD_Y = 720.0, 770.0
    cam = _Cam([(0.0, 330, 905, 1.55), (T_GRAB, 330, 905, 1.55), (T_GRAB + 1.6, 560, 880, 1.0), (T_STOP, 640, 880, 1.04),
                (T_DET + 0.6, 680, 720, 1.25), (T_LOWER, 690, 860, 1.6), (T_TOUCH, 690, 935, 2.3), (T_ARC + 0.8, 700, 915, 2.15),
                (T_DATA + 0.4, 720, 640, 1.6), (T_RES - 0.2, 720, 620, 1.55), (T_RES + 0.6, 640, 780, 1.05), (total, 630, 800, 1.0)])
    img = _card_img(col, name, digits)
    A = Audio(); V = Writer(path, dry); fr = Frame(); sp = _Sparks(rng)
    _put(A, 0, _hum(total, 220.0), 0.10)
    _put(A, 1.2, _whoosh(0.7, 500.0, 1200.0, 0.6, 1), 0.10)
    _put(A, T_BEEP, _beep(2000.0, 0.12), 0.22)
    _put(A, T_GRAB, _servo(T_STOP - T_GRAB + 0.1, 380.0, 520.0), 0.30); _put(A, T_GRAB, _motor_snd(T_STOP - T_GRAB + 0.15, 110.0, 0.4), 0.22)
    _put(A, T_GRAB + 0.1, _ratchet(T_STOP - T_GRAB - 0.1, 22.0, 2600.0), 0.10)
    _put(A, T_STOP, _clunk(150.0), 0.45)
    _put(A, T_DET, _beep(2000.0, 0.14, False), 0.26); _put(A, T_DET + 0.18, _beep(4000.0, 0.22, False), 0.16)
    _put(A, T_LOWER, _motor_snd(T_TOUCH - T_LOWER, 840.0 / 4, 0.1), 0.18); _put(A, T_LOWER, _servo(T_TOUCH - T_LOWER, 300.0, 340.0, 30.0), 0.12)
    _put(A, T_TOUCH, _clunk(260.0, 0.3), 0.35); _put(A, T_TOUCH + 0.05, _chatter(1.3, 18.0, 2900.0), 0.30)
    _put(A, T_ARC - 0.2, _zap(1.4), 0.32)
    _put(A, T_DATA, _datatone(T_RES - T_DATA - 0.3, 4000.0), 0.10)
    tt = T_DATA
    while tt < T_RES - 0.4: _put(A, tt, _click(float(rng.choice([2400.0, 3000.0, 3600.0])), 0.03), 0.10); tt += rng.uniform(0.09, 0.2)
    if ok: _chime(A, T_RES + 0.05, 79, 0.30, (0, 7, 12, 19), 0.08, 2.4)
    else:
        for k in range(2): _put(A, T_RES + k * 0.3, _beep(330.0, 0.25, False), 0.35)
    vig = _vignette(); bgsh = skia.GradientShader.MakeLinear([(0, 0), (0, H)], [rgb((20, 21, 25)), rgb((9, 9, 11))])
    nf = int(total * FPS)
    for f in range(nf):
        t = f / FPS
        if t < T_PUSH: cx_ = X_OUT + (X_IN - X_OUT) * _eout((t - 0.2) / (T_PUSH - 0.2))
        elif t < T_GRAB: cx_ = X_IN
        elif t < T_STOP: cx_ = X_IN + speed * (t - T_GRAB)
        else: cx_ = X_STOP
        moving = T_GRAB <= t < T_STOP
        if dry: V.write(None); continue
        c = fr.c; c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=bgsh))
        shake = 1.6 if T_TOUCH <= t < T_ARC + 1.0 else 0.0
        z = cam.push(c, t, shake, rng)
        # ---- interior
        c.drawRect(skia.Rect(-300, 380, 1400, 1500), fill_paint((16, 17, 20)))
        _plate(c, skia.Rect(240, 470, 1060, 1340), (70, 73, 80), 14, holes=6, seed=3)
        _pcb(c, skia.Rect(60, 520, 200, 1160), 11)
        _wire(c, [(130, 600), (260, 560), (330, 640)], (200, 40, 40)); _wire(c, [(140, 640), (270, 700), (300, 760)], (240, 200, 40))
        _wire(c, [(150, 1100), (300, 1180), (420, 1210)], (30, 30, 34), 5)
        _led(c, 196, 880, (60, 120, 255), on=(int(t * 3) % 2 == 0) or t > T_GRAB, r=7)
        _led(c, 560, 1190, (255, 40, 40), on=True, r=6)
        gang = 0.0 if t < T_GRAB else min(t, T_STOP) - T_GRAB
        a1 = gang * 2.2; a2 = -a1 * 95 / 55
        _belt(c, (550, 716), 22, (330, 790), 22, -gang * 120); _belt(c, (550, 716), 22, (600, 800), 20, -gang * 120)
        _motor(c, 360, 1210, 170, 130, -gang * 9)
        _belt(c, (462, 1210), 18, (430, 640), 26, gang * 140)
        _gear(c, 430, 640, 95, 36, a1); _gear(c, 550, 716, 55, 20, a2, spokes=0)
        _gear(c, 680, 600, 48, 18, -a2 * 55 / 48 * 0.9 + 0.3, (190, 192, 200), spokes=4)
        _spring(c, 270, 1040, 420, 1040, 9, 9); _spring(c, 700, 1290, 900, 1290, 10, 8)
        for rx in (330, 600): _roller(c, rx, TRACK_Y + 96, 30, gang * 9, STEEL, (36, 36, 40))
        # track rails
        c.drawRect(skia.Rect(200, TRACK_Y + D_CARD / 2 + 8, 1060, TRACK_Y + D_CARD / 2 + 26), fill_paint((120, 124, 132)))
        c.drawRect(skia.Rect(200 + SKEW, TRACK_Y - D_CARD / 2 - 24, 1060, TRACK_Y - D_CARD / 2 - 10), fill_paint((90, 94, 102)))
        c.drawRect(skia.Rect(X_STOP + L_CARD + 4, TRACK_Y - 60, X_STOP + L_CARD + 30, TRACK_Y + 70), fill_paint((170, 40, 40)))
        chip = _draw_card(c, cx_, img)
        for rx in (330, 600): _roller(c, rx + 30, TRACK_Y - 104, 30, -gang * 9, STEEL, (36, 36, 40))
        # head + screen
        drop = 0.0 if t < T_LOWER else _ease((t - T_LOWER) / (T_TOUCH - T_LOWER))
        chip_y = chip[1] if t >= T_STOP else TRACK_Y
        tips = _head(c, HEAD_X, HEAD_Y - 10, drop, chip_y, 21)
        traces = [[(HEAD_X - 60, HEAD_Y - 100), (HEAD_X - 60, HEAD_Y - 150), (HEAD_X + 40, HEAD_Y - 150), (HEAD_X + 40, HEAD_Y - 190)],
                  [(HEAD_X + 20, HEAD_Y - 100), (HEAD_X + 120, HEAD_Y - 120), (HEAD_X + 150, HEAD_Y - 200)],
                  [(HEAD_X - 120, HEAD_Y - 120), (HEAD_X - 140, HEAD_Y - 200), (HEAD_X - 40, HEAD_Y - 200)]]
        live = T_DATA - 0.6 <= t < T_RES + 0.8
        c.drawRect(skia.Rect(HEAD_X - 40, HEAD_Y - 205, HEAD_X + 40, HEAD_Y - 165), fill_paint((20, 20, 24)))
        if live:
            for k, tr in enumerate(traces):
                c.drawPath(polyline(tr), stroke_paint((90, 255, 200), 7, 70, blur=5)); c.drawPath(polyline(tr), stroke_paint((170, 255, 220), 2.5))
                _flow(c, tr, t, 1.1, 3, (110, 255, 200), 18, k * 0.21)
            _glow(c, HEAD_X, HEAD_Y - 185, 90, (90, 255, 200), 120 + 60 * math.sin(t * 12))
        scr = skia.Rect(570, 430, 870, 530)
        good = OLED; bad = (255, 70, 70)
        if t < T_DET: lines, sc = (["INSERT", "CARD"] if int(t * 2) % 2 == 0 or t > T_GRAB else ["", ""]), good
        elif t < T_DATA: lines, sc = ["CARD", "DETECTED"], good
        elif t < T_RES: lines, sc = ["READING", "CHIP" + "." * (1 + int(t * 3) % 3)], good
        else: lines, sc = (["CARD VERIFIED", "SUCCESSFULLY"] if ok else ["CARD", "DECLINED"]), (good if ok else bad)
        _ccx, _ccy, _cz = cam.at(t)
        if H / 2 - 60 + (scr.bottom() + 18 - _ccy) * _cz > 400: _oled(c, scr, lines, sc, 1.0 if t < T_RES else 1.6)   # hidden while it would sit under the title
        _led(c, HEAD_X + 230, 640, (60, 255, 120) if (t >= T_DET and (ok or t < T_RES)) else (255, 50, 50), on=t >= T_DET, r=9)
        # contact arcs + sparks
        if T_TOUCH <= t < T_ARC + 1.4:
            if f % 2 == 0: sp.emit(rng.choice([p[0] for p in tips]), chip_y - 4, 4, 380, t, (180, 220, 255) if t > T_ARC else (255, 220, 140), 200)
            if t >= T_ARC - 0.2:
                for _ in range(2):
                    p0 = tips[int(rng.integers(8))]; c.save(); _bolt(c, (p0[0], p0[1] - 30), (p0[0] + rng.uniform(-14, 14), chip_y), rng, (160, 210, 255), 2.2, 6); c.restore()
                _glow(c, HEAD_X - 10, chip_y, 160, (150, 200, 255), 110 + 80 * rng.random())
        sp.draw(c, t, 0.45, 700)
        # front fascia (slides away left)
        fx = -_eout((t - T_GRAB) / 1.4) * 900 if t >= T_GRAB else 0.0
        if fx > -880:
            c.save(); c.translate(fx, 0)
            fasc = skia.Rect(-400, 380, 520, 1500)
            c.drawRect(fasc, fill_paint((52, 54, 60), shader=skia.GradientShader.MakeLinear([(-400, 0), (520, 0)], [rgb((40, 42, 47)), rgb((74, 77, 84)), rgb((46, 48, 54))])))
            bez = skia.Rect(70, 700, 440, 1110); c.drawRoundRect(bez.makeOffset(0, 10), 40, 40, fill_paint((0, 0, 0), 140, blur=14))
            c.drawRoundRect(bez, 40, 40, fill_paint((34, 35, 40))); c.drawRoundRect(bez, 40, 40, stroke_paint((96, 98, 106), 3))
            c.drawRoundRect(skia.Rect(110, 740, 400, 790), 10, 10, fill_paint((12, 12, 14))); c.drawRect(skia.Rect(140, 762, 370, 768), fill_paint((210, 210, 220), 120))
            c.drawRoundRect(skia.Rect(90, TRACK_Y - 18, 460, TRACK_Y + 18), 9, 9, fill_paint((6, 6, 8)))
            _led(c, 425, TRACK_Y, (60, 120, 255), on=int(t * 3) % 2 == 0, r=6)
            c.drawRect(skia.Rect(500, 380, 520, 1500), fill_paint((20, 20, 24)))
            c.restore()
            if t < T_PUSH + 0.1:                                        # card outside + hand, drawn over the fascia
                c.save(); c.clipRect(skia.Rect(-400, 0, 90 + fx, H)); _draw_card(c, cx_, img); c.restore()
            if t < T_GRAB:
                ha = int(255 * max(0.0, 1 - max(0.0, t - T_PUSH) / 0.4))
                if ha > 0: _hand(c, min(cx_, X_IN) + 40, TRACK_Y + 30, ha)
        c.restore()
        # ---- screen-space overlays
        c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=vig))
        if text:
            c.drawRect(skia.Rect(0, 0, W, 380), fill_paint((0, 0, 0), 0, shader=skia.GradientShader.MakeLinear([(0, 0), (0, 380)], [rgb((0, 0, 0), 245), rgb((0, 0, 0), 235), rgb((0, 0, 0), 0)], [0, 0.6, 1])))
            title(c, l1, l2, 170, 70)
            def S(x, y):
                cx, cy, zz = cam.at(t); return W / 2 + (x - cx) * zz, H / 2 - 60 + (y - cy) * zz
            if labels:
                for (wx, wy, tx, ty, s, t0, t1) in ((430, 640, 300, 470, "GEAR TRAIN", T_GRAB + 1.6, T_STOP - 0.3), (600, TRACK_Y - 104, 760, 1180, "ROLLERS", T_GRAB + 1.6, T_STOP),
                                                    (360, 1210, 300, 1330, "STEPPER MOTOR", T_GRAB + 2.0, T_STOP),
                                                    (HEAD_X - 40, HEAD_Y - 40, 300, 560, "CONTACT PINS", T_LOWER, T_TOUCH + 0.3), (chip[0], chip[1], 760, 1250, "EMV CHIP", T_LOWER + 0.4, T_TOUCH + 0.3),
                                                    (HEAD_X, HEAD_Y - 185, 300, 520, "SECURE PROCESSOR", T_DATA, T_RES - 0.2)):
                    if t0 <= t < t1:
                        a = int(255 * min(1, (t - t0) / 0.25, (t1 - t) / 0.25)); px, py = S(wx, wy)
                        if 0 < px < W and 330 < py < 1460: _label(c, px, py, tx, ty, s, a)
            if steps and t >= T_GRAB:
                k = 0 if t < T_DET else 1 if t < T_LOWER else 2 if t < T_ARC else 3 if t < T_DATA + 1.0 else 4
                lab = STEPS[k] if t < T_RES else ("APPROVED IN SECONDS" if ok else "NO MATCH = DECLINED")
                _step(c, lab, 255, col=YELLOW if t >= T_RES else WHITE)
        V.write(fr)
    return V.close(A)


def fit_card_reader2(start=1, lo=18, hi=36, **kw):
    return start, card_reader2(None, start, dry=True, **kw)


TEMPLATES = {"card_reader2": {"fn": card_reader2, "fit": fit_card_reader2, "inspo": "in-20261125-psvg", "engine": "engine2",
                              "desc": "ATM card reader v2 (from the real reel): card in, front panel slides away, gears/belts/rollers pull it in, CARD DETECTED, push-in on 8 gold contact pins, arcs, traces light up, CARD VERIFIED.",
                              "knobs": ["card (RGB)", "name", "outcome (approved/declined)", "speed", "labels", "steps", "l1", "l2"],
                              "title": "What really happens inside an ATM when you insert your card 💳 #shorts #satisfying"}}
