from auto_bounce2 import *
"""How-it-works series 5/6 (in-20261129-hiw6, ATM card-reader style): HOW A CAR ENGINE WORKS (4 strokes).

Cutaway cylinder: block walls, piston with rings, connecting rod, crankshaft with counterweight (real slider-crank
geometry), two valves pushed open by cam lobes turning at half crank speed, spark plug, intake and exhaust ports. Gas dots
show each stroke: INTAKE (blue fuel-air flows in), COMPRESSION (both valves shut, the dots squeeze), POWER (spark, orange
flame shoves the piston down), EXHAUST (grey smoke pushed out). One slow labelled cycle, a faster one, then it revs up
while the camera pulls back. Payoff: VROOM! - suck, squeeze, bang, blow.
Sound: intake swish, spark snap, combustion pop, exhaust puff each cycle; in the rev-up the pops merge into an engine note.

hiw_engine(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 21 s).
"""
from auto_inspo_mech import _Cam, _plate, _screw, _glow, _bolt, _label, _step, _vignette, _payoff, _ease, _eout, _lerp, STEEL, BRASS
from auto_inspo_sfx import _put, _pop, _click, _hiss, _whoosh, _zap, _motor as _motor_snd, _chime, _clunk, _hum

CX = 540.0; CRANK = (540.0, 1220.0); R_C = 132.0; L_ROD = 420.0; HEAD_Y = 640.0; BORE = 300.0
BLOCKS = {"steel": (120, 126, 138), "red": (160, 50, 50), "blue": (60, 90, 160), "black": (60, 62, 70)}


def _piston_y(th):
    return CRANK[1] - (R_C * math.cos(th) + math.sqrt(L_ROD ** 2 - (R_C * math.sin(th)) ** 2))


def _lift(th, a0, a1):
    a = math.degrees(th) % 720
    if a0 <= a <= a1: return math.sin(math.pi * (a - a0) / (a1 - a0))
    return 0.0


def hiw_engine(path, seed=1, text=True, dry=False, block=None, slow_cycle=8.0, labels=True, steps=True,
               l1="HOW A CAR ENGINE WORKS", l2="4 STROKES, 1 BANG"):
    rng = np.random.default_rng(seed)
    bcol = BLOCKS.get(block or list(BLOCKS)[seed % len(BLOCKS)], BLOCKS["steel"])
    T0 = 2.6; T1 = T0 + slow_cycle; T2 = T1 + 3.2; T3 = T2 + 4.2; total = T3 + 3.2
    nf = int(total * FPS); TH = np.zeros(nf); rate = 0.0
    for i in range(1, nf):
        t = i / FPS
        if t < T0: rate = 0.0
        elif t < T1: rate = 4 * math.pi / slow_cycle
        elif t < T2: rate = 4 * math.pi / 1.6
        elif t < T3: rate = 4 * math.pi / _lerp(1.6, 0.18, _ease((t - T2) / (T3 - T2 - 0.6)))
        else: rate = 4 * math.pi / 0.18
        TH[i] = TH[i - 1] + rate / FPS
    sparks = [i / FPS for i in range(1, nf) if int((math.degrees(TH[i]) - 360) // 720) > int((math.degrees(TH[i - 1]) - 360) // 720)]
    cam = _Cam([(0, 540, 900, 0.95), (T0 - 0.3, 540, 860, 1.05), (T0 + 2.0, 540, 780, 1.25), (T1 - 0.5, 540, 820, 1.2), (T2, 540, 900, 1.0), (T3, 540, 920, 0.88), (total, 540, 920, 0.9)])
    A = Audio(); V = Writer(path, dry); fr = Frame()
    _put(A, 0, _hum(total, 55.0), 0.03)
    for k, ts in enumerate(sparks):
        slow = ts < T1 + 0.1; fast = ts > T2
        v = 0.55 if slow else (0.45 if not fast else 0.32)
        _put(A, ts, _click(5200.0, 0.03), 0.2 if not fast else 0.08)
        if slow: _put(A, ts, _zap(0.12, k), 0.18)
        _put(A, ts + 0.01, _pop(160.0 + (40 if fast else 0), 0.25, k % 4), v)
        per = (720.0 / math.degrees(4 * math.pi / slow_cycle)) if slow else 0.5
        if ts < T2: _put(A, ts + 0.25 * (slow_cycle if slow else 1.6) / 2, _hiss(0.4 if slow else 0.2, 1800.0, k % 5), 0.18)
        if slow: _put(A, ts - slow_cycle / 2 + 0.05, _whoosh(1.6, 300.0, 900.0, 0.6, 2), 0.16)
    _put(A, T2, _motor_snd(total - T2, 60.0, 0.6), 0.10)
    _chime(A, T3 + 0.1, 72, 0.16, (0, 7, 12), 0.07, 1.6)
    vig = _vignette(); bgsh = skia.GradientShader.MakeLinear([(0, 0), (0, H)], [rgb((24, 26, 32)), rgb((8, 9, 12))])
    gas = rng.uniform(0, 1, (46, 2))
    for f in range(nf):
        t = f / FPS; th = TH[f]
        if dry: V.write(None); continue
        a = math.degrees(th) % 720; stroke = int(a // 180)            # 0 intake, 1 compression, 2 power, 3 exhaust
        py = _piston_y(th); li = _lift(th, 0, 200); le = _lift(th, 520, 720)
        c = fr.c; c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=bgsh))
        z = cam.push(c, t, 2.0 if (stroke == 2 and a % 180 < 30 and t > T0) else 0.0, rng)
        c.drawRect(skia.Rect(-400, 380, 1500, 1520), fill_paint((26, 28, 34)))
        # crankcase + block walls (cut, hatched)
        blk = [skia.Rect(CX - BORE / 2 - 120, HEAD_Y - 10, CX - BORE / 2, 1060), skia.Rect(CX + BORE / 2, HEAD_Y - 10, CX + BORE / 2 + 120, 1060)]
        for r in blk:
            c.drawRect(r, fill_paint(bcol, shader=skia.GradientShader.MakeLinear([(r.left(), 0), (r.right(), 0)], [rgb(mix(bcol, (255, 255, 255), 0.2)), rgb(bcol), rgb(mix(bcol, (0, 0, 0), 0.35))])))
            c.save(); c.clipRect(r)
            for k in range(-20, 40): c.drawLine(r.left() + k * 16, r.bottom(), r.left() + k * 16 + 400, r.bottom() - 400, stroke_paint(mix(bcol, (0, 0, 0), 0.35), 1.2, 90))
            c.restore()
        c.drawRoundRect(skia.Rect(CX - 330, 1040, CX + 330, 1440), 60, 60, fill_paint(mix(bcol, (0, 0, 0), 0.45)))
        # bore + gas
        c.drawRect(skia.Rect(CX - BORE / 2, HEAD_Y, CX + BORE / 2, 1060), fill_paint((20, 21, 25)))
        ch = skia.Rect(CX - BORE / 2, HEAD_Y, CX + BORE / 2, py)
        if t >= T0:
            if stroke == 0: gcol, n, ga = (110, 180, 255), int(46 * min(1, (a % 180) / 150)), 170
            elif stroke == 1: gcol, n, ga = mix((110, 180, 255), (200, 230, 255), (a % 180) / 180), 46, 200
            elif stroke == 2: gcol, n, ga = mix((255, 200, 80), (120, 120, 126), (a % 180) / 180), 46, 220
            else: gcol, n, ga = (140, 140, 146), int(46 * (1 - (a % 180) / 180)), 170
            if stroke == 2 and a % 180 < 70:
                k_ = 1 - (a % 180) / 70
                c.drawRect(ch, fill_paint((255, 150, 40), int(220 * k_), shader=skia.GradientShader.MakeRadial((CX, HEAD_Y + 20), 260, [rgb((255, 250, 210), int(255 * k_)), rgb((255, 120, 20), int(200 * k_)), rgb((180, 30, 0), 0)])))
            for i in range(n):
                gx = CX - BORE / 2 + 16 + gas[i, 0] * (BORE - 32) + 6 * math.sin(t * 7 + i); gy = HEAD_Y + 12 + gas[i, 1] * max(10, py - HEAD_Y - 24)
                c.drawCircle(gx, gy, 6, fill_paint(gcol, ga))
        # piston + rod + crank
        cp = (CRANK[0] + R_C * math.sin(th), CRANK[1] - R_C * math.cos(th))
        c.drawLine(CX, py + 70, *cp, stroke_paint((60, 62, 70), 46)); c.drawLine(CX, py + 70, *cp, stroke_paint(STEEL, 36)); c.drawLine(CX, py + 70, *cp, stroke_paint((240, 242, 246), 6, 120))
        pr = skia.Rect(CX - BORE / 2 + 6, py, CX + BORE / 2 - 6, py + 130)
        c.drawRect(pr, fill_paint(STEEL, shader=skia.GradientShader.MakeLinear([(pr.left(), 0), (pr.right(), 0)], [rgb((120, 124, 134)), rgb((236, 238, 242)), rgb((150, 154, 164)), rgb((96, 100, 110))])))
        for k in range(3): c.drawLine(pr.left(), py + 16 + k * 14, pr.right(), py + 16 + k * 14, stroke_paint((70, 72, 80), 4, cap=False))
        c.drawCircle(CX, py + 70, 22, fill_paint((200, 204, 212))); c.drawCircle(CX, py + 70, 22, stroke_paint((80, 82, 90), 3))
        c.save(); c.translate(*CRANK); c.rotate(math.degrees(th))
        c.drawPath(polyline([(-150, 40), (150, 40), (100, 160), (-100, 160)], True), fill_paint(mix(STEEL, (0, 0, 0), 0.25)))
        c.drawRoundRect(skia.Rect(-46, -R_C - 30, 46, 50), 40, 40, fill_paint(STEEL)); c.restore()
        c.drawCircle(*CRANK, 40, fill_paint((70, 72, 80))); c.drawCircle(*cp, 26, fill_paint((220, 222, 228))); c.drawCircle(*cp, 26, stroke_paint((90, 92, 100), 3))
        # head, ports, valves, cams, plug
        head = skia.Rect(CX - BORE / 2 - 120, 470, CX + BORE / 2 + 120, HEAD_Y)
        c.drawRect(head, fill_paint(mix(bcol, (255, 255, 255), 0.1)))
        c.drawPath(polyline([(CX - 150, HEAD_Y), (CX - 90, 560), (CX - 270, 420), (CX - 330, 470), (CX - 150, 600)], True), fill_paint((16, 18, 22)))   # intake port
        c.drawPath(polyline([(CX + 150, HEAD_Y), (CX + 90, 560), (CX + 270, 420), (CX + 330, 470), (CX + 150, 600)], True), fill_paint((16, 18, 22)))   # exhaust port
        if t >= T0 and stroke == 0 and li > 0.05:
            for k in range(8):
                u = (t * 1.5 + k / 8) % 1.0; c.drawCircle(_lerp(CX - 300, CX - 110, u), _lerp(440, HEAD_Y + 10, u), 7, fill_paint((110, 180, 255), int(200 * li)))
        if t >= T0 and stroke == 3 and le > 0.05:
            for k in range(8):
                u = (t * 1.5 + k / 8) % 1.0; c.drawCircle(_lerp(CX + 110, CX + 300, u), _lerp(HEAD_Y + 10, 440, u), 9, fill_paint((150, 150, 156), int(200 * le)))
        for (vx, lift_, vc) in ((CX - 95, li, (140, 200, 255)), (CX + 95, le, (200, 160, 140))):
            vy = HEAD_Y - 8 + 46 * lift_
            c.drawLine(vx, 420, vx, vy, stroke_paint(STEEL, 12)); c.drawRoundRect(skia.Rect(vx - 48, vy - 10, vx + 48, vy + 6), 6, 6, fill_paint(STEEL))
            sa = th / 2 + (math.pi if vx < CX else math.pi * 1.5)
            c.drawCircle(vx, 380, 34, fill_paint((150, 154, 162)))
            c.save(); c.translate(vx, 380); c.rotate(math.degrees(sa)); c.drawOval(skia.Rect(-34, -34, 34, 58), fill_paint((180, 184, 192))); c.restore()
            c.drawCircle(vx, 380, 10, fill_paint((60, 62, 70)))
        c.drawRect(skia.Rect(CX - 18, 470, CX + 18, HEAD_Y + 6), fill_paint((230, 230, 236))); c.drawRect(skia.Rect(CX - 26, 430, CX + 26, 480), fill_paint((40, 40, 46)))
        if t >= T0 and stroke == 2 and a % 180 < 25:
            _bolt(c, (CX - 10, HEAD_Y + 4), (CX + 12, HEAD_Y + 4), rng, (180, 220, 255), 3, 4); _glow(c, CX, HEAD_Y + 6, 110, (200, 230, 255), 200)
        c.restore()
        c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=vig))
        if text:
            c.drawRect(skia.Rect(0, 0, W, 330), fill_paint((0, 0, 0), 0, shader=skia.GradientShader.MakeLinear([(0, 0), (0, 330)], [rgb((0, 0, 0), 210), rgb((0, 0, 0), 0)])))
            title(c, l1, l2, 170, 70)
            def S(x, y):
                cx, cy, zz = cam.at(t); return W / 2 + (x - cx) * zz, H / 2 - 60 + (y - cy) * zz
            if labels:
                for (wx, wy, tx, ty, s_, t0, t1) in ((CX - 95, HEAD_Y - 20, 260, 470, "INTAKE VALVE", 0.2, T0 + 1.6), (CX + 95, HEAD_Y - 20, 820, 470, "EXHAUST VALVE", 0.5, T0 + 1.8),
                                                     (CX, 470, 540, 400, "SPARK PLUG", 0.9, T0 + 2.4), (CX - 100, py + 60, 230, 1120, "PISTON", 1.3, T0 + 2.6), (CRANK[0], CRANK[1], 840, 1300, "CRANKSHAFT", 1.7, T0 + 3.0)):
                    if t0 <= t < t1:
                        aa = int(255 * min(1, (t - t0) / 0.25, (t1 - t) / 0.25)); px_, py_ = S(wx, wy)
                        if 0 < px_ < W and 330 < py_ < 1460: _label(c, px_, py_, tx, ty, s_, aa)
            names = ["1. INTAKE: FUEL + AIR IN", "2. COMPRESSION: SQUEEZE", "3. POWER: SPARK, BANG!", "4. EXHAUST: SMOKE OUT"]
            cols = [(140, 200, 255), WHITE, (255, 190, 80), (190, 190, 196)]
            if steps:
                if t < T0: _step(c, "4 STROKES TURN FUEL INTO MOTION", 255)
                elif t < T2: _step(c, names[stroke], 255, col=cols[stroke])
                elif t < T3: _step(c, "SUCK, SQUEEZE, BANG, BLOW", 255)
            if T2 <= t < T3: draw_text(c, f"{int(_lerp(800, 6500, _ease((t - T2) / (T3 - T2))))} RPM", 860, 400, 40, YELLOW, stroke=0, shadow=False)
            if t >= T3: _payoff(c, "VROOM!", "suck, squeeze, bang, blow", int(255 * _ease((t - T3) / 0.3)), 1150, (255, 170, 60))
        V.write(fr)
    return V.close(A)


def fit_hiw_engine(start=1, lo=18, hi=36, **kw):
    return start, hiw_engine(None, start, dry=True, **kw)


TEMPLATES = {"hiw_engine": {"fn": hiw_engine, "fit": fit_hiw_engine, "inspo": "in-20261129-hiw6", "engine": "engine2",
                            "desc": "How a car engine works: cylinder cutaway with piston, rod, crank, cam-driven valves and spark plug; intake/compression/power/exhaust shown with gas dots, then revs up; VROOM!",
                            "knobs": ["block (steel/red/blue/black)", "slow_cycle", "labels", "steps", "l1", "l2"],
                            "title": "How a car engine actually works in 4 strokes 🔥 #shorts #satisfying"}}
