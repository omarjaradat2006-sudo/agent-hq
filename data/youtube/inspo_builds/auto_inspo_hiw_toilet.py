from auto_bounce2 import *
"""How-it-works series 2/6 (in-20261129-hiw6, ATM card-reader style): WHAT HAPPENS WHEN YOU FLUSH.

Cutaway of a toilet cistern + bowl: porcelain walls, blue water, the handle and lever arm, the chain, the rubber flapper on
the flush valve, the overflow tube, and the fill valve with its float cup. Labels name the parts, then the handle is
pressed: the lever lifts the flapper, water rushes out (level, flapper and float follow a small flow model: outflow
speed ~ sqrt(height)), the bowl swirls and the siphon gulps, the float drops and opens the fill valve (hiss), the flapper
falls shut, the tank refills, the float rises and shuts the valve at the fill line: READY AGAIN.
Sound: handle clunk, flapper thunk, rushing swirl, siphon gulp, fill hiss rising in pitch as the tank fills, valve click, drip.

hiw_toilet(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 20 s).
"""
from auto_inspo_mech import _Cam, _plate, _glow, _label, _step, _vignette, _payoff, _ease, _eout, _lerp, _flow, STEEL, BRASS
from auto_inspo_sfx import _put, _water, _hiss, _click, _clunk, _plastic, _thump, _whoosh, _chime, _boom

WATERS = {"blue": (70, 150, 235), "turquoise": (40, 200, 200), "clear": (140, 190, 230)}
TANK = skia.Rect(180, 560, 900, 1130); FULL_Y = 770.0; LOW_Y = 1080.0; SEAT_X = 520.0; FILL_X = 780.0


def _porcelain(c, r, col, rad=26, thick=26):
    c.drawRoundRect(r.makeOffset(6, 12), rad, rad, fill_paint((0, 0, 0), 130, blur=16))
    c.drawRoundRect(r, rad, rad, fill_paint(col, shader=skia.GradientShader.MakeLinear([(r.left(), 0), (r.right(), 0)], [rgb(mix(col, (0, 0, 0), 0.12)), rgb(mix(col, (255, 255, 255), 0.4)), rgb(col), rgb(mix(col, (0, 0, 0), 0.2))], [0, 0.3, 0.7, 1])))
    inner = r.makeInset(thick, thick)
    c.drawRoundRect(inner, rad * 0.6, rad * 0.6, fill_paint((196, 210, 222)))
    return inner


def hiw_toilet(path, seed=1, text=True, dry=False, water="blue", tank=(244, 244, 240), drain_k=7.5, fill_rate=34.0, labels=True, steps=True,
               l1="WHAT HAPPENS WHEN YOU FLUSH", l2="INSIDE THE TANK"):
    rng = np.random.default_rng(seed)
    wcol = WATERS.get(water, WATERS["blue"]) if isinstance(water, str) else tuple(water)
    tcol = tuple(tank)
    T_PRESS = 2.8
    # ---- flow model (runs in dry mode too, so timing matches)
    dt = 1 / FPS; level = FULL_Y; flap = 0.0; open_ = False; t = 0.0; L = []; T_SHUT = T_SEAL = T_GULP = None; float_y = FULL_Y
    while True:
        if t >= T_PRESS and t < T_PRESS + 0.35: flap = min(1.0, flap + dt / 0.3); open_ = True
        if open_:
            h = max(0.0, LOW_Y - level); level += drain_k * math.sqrt(h) * dt * 4.0
            if level > LOW_Y - 22 and t > T_PRESS + 1.0: open_ = False; T_SEAL = t
        elif flap > 0: flap = max(0.0, flap - dt / 0.35)
        float_y = max(level, FULL_Y)
        valve = float(np.clip((float_y - FULL_Y) / 60.0, 0, 1)) if (t > T_PRESS and T_SHUT is None) else 0.0
        if T_SEAL is not None and T_SHUT is None and valve < 0.05: valve = 0.0; level = FULL_Y; T_SHUT = t
        if valve > 0: level -= fill_rate * valve * dt * (0.4 if open_ else 1.0)
        if T_GULP is None and open_ and level > LOW_Y - 120: T_GULP = t
        L.append((t, level, flap, float_y, valve))
        t += dt
        if T_SHUT is not None and t > T_SHUT + 3.2: break
        if t > 40: T_SHUT = T_SHUT or t; break
    total = len(L) / FPS
    cam = _Cam([(0, 540, 960, 1.0), (T_PRESS - 0.4, 420, 800, 1.35), (T_PRESS + 0.6, 520, 1010, 1.45), (T_PRESS + 3.0, 540, 1080, 1.15),
                ((T_SEAL or T_PRESS + 4) + 0.5, 760, 900, 1.35), (T_SHUT - 0.6, 760, 820, 1.45), (T_SHUT + 0.6, 540, 960, 1.0), (total, 540, 960, 1.0)])
    A = Audio(); V = Writer(path, dry); fr = Frame()
    _put(A, T_PRESS, _clunk(180.0, 0.3), 0.45); _put(A, T_PRESS + 0.05, _click(1800.0, 0.05), 0.2); _put(A, T_PRESS + 0.25, _plastic(260.0, 0.15), 0.3)
    _put(A, T_PRESS + 0.3, _water(4.6, 700.0, seed, 0.8), 0.55); _put(A, T_PRESS + 0.3, _whoosh(2.5, 300.0, 1200.0, 0.8, 2), 0.20)
    if T_GULP: _put(A, T_GULP, _boom(70.0, 0.9), 0.4); _put(A, T_GULP + 0.1, _water(1.4, 380.0, seed + 1, 1.0), 0.45)
    if T_SEAL: _put(A, T_SEAL, _thump(130.0, 0.25), 0.45)
    t0 = T_PRESS + 0.9
    while t0 < T_SHUT - 0.2:                                           # fill hiss: pitch rises as the tank fills
        u = (t0 - T_PRESS) / max(1.0, T_SHUT - T_PRESS)
        _put(A, t0, _hiss(1.05, 2600.0 + 2600.0 * u, int(t0 * 10) % 7), 0.10); _put(A, t0, _water(1.05, 900.0 + 900.0 * u, int(t0 * 7) % 5, 0.0), 0.10); t0 += 0.9
    _put(A, T_SHUT, _click(2400.0, 0.05), 0.35); _put(A, T_SHUT + 0.6, _water(0.12, 1400.0, 3, 0.0), 0.15)
    _chime(A, T_SHUT + 0.6, 74, 0.22, (0, 4, 7, 12), 0.07, 2.0)
    vig = _vignette(); bgsh = skia.GradientShader.MakeLinear([(0, 0), (0, H)], [rgb((26, 30, 38)), rgb((10, 11, 14))])
    nf = len(L)
    for f in range(nf):
        t, level, flap, float_y, valve = L[f]
        if dry: V.write(None); continue
        c = fr.c; c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=bgsh))
        cam.push(c, t)
        c.drawRect(skia.Rect(-300, 380, 1400, 1520), fill_paint((34, 38, 46)))                          # bathroom wall
        for k in range(12): c.drawLine(-300, 380 + k * 100, 1400, 380 + k * 100, stroke_paint((44, 48, 58), 2, cap=False))
        inner = _porcelain(c, TANK, tcol)
        # water in tank
        wr = skia.Rect(inner.left(), level, inner.right(), inner.bottom())
        if wr.height() > 1:
            c.save(); c.clipRRect(skia.RRect.MakeRectXY(inner, 15, 15), True)
            c.drawRect(wr, fill_paint(wcol, 150, shader=skia.GradientShader.MakeLinear([(0, level), (0, inner.bottom())], [rgb(mix(wcol, (255, 255, 255), 0.35), 170), rgb(wcol, 200)])))
            pts = [(x, level + 4 * math.sin(x / 40 + t * 5) * (1 + 3 * flap)) for x in np.linspace(inner.left(), inner.right(), 40)]
            c.drawPath(polyline(pts), stroke_paint(mix(wcol, (255, 255, 255), 0.6), 4, 200))
            if flap > 0.2:                                                                               # swirl towards the valve
                for k in range(10):
                    u = (t * 1.5 + k / 10) % 1.0; x = _lerp(inner.left() + 30 + k * 40, SEAT_X, u); y = _lerp(level + 30, 1080, u ** 2)
                    c.drawCircle(x, y, 5, fill_paint((255, 255, 255), int(140 * (1 - u))))
            c.restore()
        # overflow tube + flush valve seat
        c.drawRect(skia.Rect(SEAT_X + 50, 700, SEAT_X + 82, 1104), fill_paint((236, 236, 232))); c.drawRect(skia.Rect(SEAT_X + 50, 700, SEAT_X + 82, 1104), stroke_paint((150, 150, 150), 2))
        c.drawRect(skia.Rect(SEAT_X - 60, 1090, SEAT_X + 90, 1104), fill_paint((200, 200, 196)))
        c.drawRect(skia.Rect(SEAT_X - 44, 1104, SEAT_X + 44, 1190), fill_paint((210, 214, 220)))                 # pipe to bowl
        # flapper (hinged at the left of the seat)
        c.save(); c.translate(SEAT_X - 60, 1090); c.rotate(-70 * flap)
        c.drawRoundRect(skia.Rect(0, -18, 122, 4), 9, 9, fill_paint((40, 40, 44))); c.drawCircle(110, -8, 8, fill_paint((70, 70, 76)))
        c.restore()
        hx = SEAT_X - 60 + 110 * math.cos(math.radians(-70 * flap)); hy = 1082 + 110 * math.sin(math.radians(-70 * flap))
        # handle + lever + chain
        press = _ease((t - T_PRESS) / 0.25) * (1 - _ease((t - T_PRESS - 0.8) / 0.4)) if t >= T_PRESS else 0.0
        la = math.radians(-14 * press)
        c.drawRoundRect(skia.Rect(90, 615, 190, 655), 16, 16, fill_paint(STEEL)); c.drawCircle(200, 635, 16, fill_paint((150, 154, 162)))
        lx2, ly2 = 200 + 300 * math.cos(la), 635 + 300 * math.sin(la)
        c.drawLine(200, 635, lx2, ly2, stroke_paint((170, 174, 182), 10)); c.drawLine(200, 635, lx2, ly2, stroke_paint((230, 232, 236), 3))
        n = 14
        for k in range(n + 1):
            u = k / n; cx_ = _lerp(lx2, hx, u); cy_ = _lerp(ly2, hy - 4, u) + (1 - flap) * 18 * math.sin(math.pi * u)
            c.drawOval(skia.Rect(cx_ - 5, cy_ - 8, cx_ + 5, cy_ + 8), stroke_paint((130, 134, 142), 2.5))
        # fill valve + float cup + refill tube
        c.drawRect(skia.Rect(FILL_X - 16, 650, FILL_X + 16, 1104), fill_paint((90, 96, 108)))
        c.drawRoundRect(skia.Rect(FILL_X - 46, 620, FILL_X + 46, 670), 12, 12, fill_paint((60, 64, 74)))
        fyc = min(float_y, LOW_Y - 40) - 10
        c.drawRoundRect(skia.Rect(FILL_X - 44, fyc, FILL_X + 44, fyc + 90), 14, 14, fill_paint((70, 74, 86))); c.drawRoundRect(skia.Rect(FILL_X - 44, fyc, FILL_X + 44, fyc + 90), 14, 14, stroke_paint((140, 146, 160), 2))
        c.drawLine(FILL_X + 30, 668, FILL_X + 30, fyc, stroke_paint((190, 190, 196), 4))
        p = skia.Path(); p.moveTo(FILL_X - 40, 640); p.quadTo(SEAT_X + 120, 600, SEAT_X + 66, 700); c.drawPath(p, stroke_paint((40, 40, 46), 7))
        if valve > 0.02:
            for k in range(14):
                u = (t * 2.2 + k / 14) % 1.0; x = FILL_X - 40 - 20 * u; y = 660 + (level - 660) * u ** 1.6
                c.drawCircle(x + 6 * math.sin(k), y, 4 + 3 * valve, fill_paint(mix(wcol, (255, 255, 255), 0.5), int(220 * valve)))
            _flow(c, [(FILL_X - 40, 640), (SEAT_X + 110, 615), (SEAT_X + 66, 700), (SEAT_X + 66, 1100)], t, 1.2, 3, mix(wcol, (255, 255, 255), 0.4), 18)
        c.drawLine(inner.left() + 10, FULL_Y, inner.right() - 10, FULL_Y, stroke_paint((255, 255, 255), 2, 90))
        # bowl
        bowl = skia.Path(); bowl.moveTo(250, 1190); bowl.lineTo(830, 1190); bowl.quadTo(800, 1440, 560, 1450); bowl.quadTo(330, 1440, 250, 1190); bowl.close()
        c.drawPath(bowl, fill_paint(tcol, shader=skia.GradientShader.MakeLinear([(250, 0), (830, 0)], [rgb(mix(tcol, (0, 0, 0), 0.15)), rgb((255, 255, 255)), rgb(mix(tcol, (0, 0, 0), 0.2))])))
        drain = 0.0 if t < T_PRESS + 0.5 else (_ease((t - T_PRESS - 0.5) / 2.0) * (1 - _ease((t - (T_SEAL or 0) - 0.3) / 3.0)) if T_SEAL else 0.0)
        bw = 1370 + 50 * drain
        c.save(); c.clipPath(bowl, doAntiAlias=True)
        c.drawRect(skia.Rect(250, bw, 830, 1460), fill_paint(wcol, 170))
        if drain > 0.05:
            for k in range(16):
                a = t * 9 + k * TAU / 16; r_ = 160 * (1 - (t * 0.8 + k / 16) % 1.0)
                c.drawLine(560 + r_ * math.cos(a), bw + 20 + 0.3 * r_ * math.sin(a), 560 + (r_ - 25) * math.cos(a + 0.4), bw + 20 + 0.3 * (r_ - 25) * math.sin(a + 0.4), stroke_paint((255, 255, 255), 4, 160))
        c.restore()
        c.drawPath(bowl, stroke_paint(mix(tcol, (0, 0, 0), 0.3), 3))
        c.restore()
        c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=vig))
        if text:
            c.drawRect(skia.Rect(0, 0, W, 330), fill_paint((0, 0, 0), 0, shader=skia.GradientShader.MakeLinear([(0, 0), (0, 330)], [rgb((0, 0, 0), 210), rgb((0, 0, 0), 0)])))
            title(c, l1, l2, 170, 66)
            def S(x, y):
                cx, cy, zz = cam.at(t); return W / 2 + (x - cx) * zz, H / 2 - 60 + (y - cy) * zz
            if labels:
                T_S = T_SEAL or T_PRESS + 4
                for (wx, wy, tx, ty, s_, t0, t1) in ((150, 635, 300, 460, "HANDLE", 0.3, T_PRESS + 0.2), (SEAT_X, 1080, 300, 1300, "FLAPPER", 0.8, T_PRESS + 1.5),
                                                     (FILL_X, float_y, 820, 460, "FLOAT", 1.3, T_PRESS), (SEAT_X + 66, 760, 560, 460, "OVERFLOW TUBE", 1.8, T_PRESS),
                                                     (FILL_X, 640, 800, 1300, "FILL VALVE", T_S + 0.4, T_S + 3.0)):
                    if t0 <= t < t1:
                        a = int(255 * min(1, (t - t0) / 0.25, (t1 - t) / 0.25)); px_, py_ = S(wx, wy)
                        if 0 < px_ < W and 330 < py_ < 1460: _label(c, px_, py_, tx, ty, s_, a)
            if steps and t >= T_PRESS:
                if t < T_PRESS + 1.2: lab = "1. THE HANDLE LIFTS THE FLAPPER"
                elif T_SEAL is None or t < T_SEAL: lab = "2. THE TANK EMPTIES INTO THE BOWL"
                elif t < T_SEAL + 2.5: lab = "3. THE FLOAT DROPS, THE VALVE OPENS"
                elif t < T_SHUT: lab = "4. THE FLOAT RISES WITH THE WATER"
                else: lab = None
                _step(c, lab, 255)
            if t >= T_SHUT + 0.2: _payoff(c, "READY AGAIN!", "the float shut the valve", int(255 * _ease((t - T_SHUT - 0.2) / 0.3)), 1150, (120, 220, 255))
        V.write(fr)
    return V.close(A)


def fit_hiw_toilet(start=1, lo=18, hi=36, **kw):
    return start, hiw_toilet(None, start, dry=True, **kw)


TEMPLATES = {"hiw_toilet": {"fn": hiw_toilet, "fit": fit_hiw_toilet, "inspo": "in-20261129-hiw6", "engine": "engine2",
                            "desc": "What happens when you flush: tank cutaway, labels, handle lifts the flapper, water rushes out (flow model), bowl swirls, float opens the fill valve, refill, valve shuts, READY AGAIN.",
                            "knobs": ["water (blue/turquoise/clear)", "tank (RGB)", "drain_k", "fill_rate", "labels", "steps", "l1", "l2"],
                            "title": "What actually happens inside the tank when you flush 🚽 #shorts #satisfying"}}
