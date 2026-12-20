from auto_bounce2 import *
"""Inspo in-20261219-v45w (Bounce Theory): 'What Is the Biggest Shape That Can Turn a Corner?' (the moving sofa problem).

Dark starry space, a glowing purple L-shaped hallway (width 1 unit). Five shapes try the corner one after another while a big
area counter shows 1, 2, 1.5708, 2.2074, 2.2195: a 1x1 square (slides round), a 2x1 rectangle (jams, red flash + buzz), a
half-disc (turns), Hammersley's sofa (hole for the corner, turns) and a Gerver-style sofa (touches the walls the whole way,
biggest). Success = chime + ripple + check; finale = shockwave rings + particles. Motion is real: each shape is pushed into
the corner and rotated while touching both outer walls (the sofa path comes from a numeric optimisation).

moving_sofa(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 24 s).
knobs: u (hallway width px), hue (shifts the neon palette), speed (time multiplier), l1/l2/hi (header), order (shape list).
"""
_GER_POLY = [[-1.6299999952316284,0.15000000596046448],[-1.590000033378601,0.3100000023841858],[-1.559999942779541,0.38999998569488525],[-1.5099999904632568,0.49000000953674316],[-1.4450000524520874,0.5899999737739563],[-1.215000033378601,0.824999988079071],[-0.9750000238418579,0.9399999976158142],[-0.8399999737739563,0.9800000190734863],[-0.7300000190734863,0.9950000047683716],[0.7549999952316284,0.9950000047683716],[0.9649999737739563,0.949999988079071],[1.090000033378601,0.8949999809265137],[1.2549999952316284,0.7850000262260437],[1.4049999713897705,0.6399999856948853],[1.5,0.4950000047683716],[1.5700000524520874,0.3499999940395355],[1.6100000143051147,0.18000000715255737],[1.625,0.0],[0.6449999809265137,0.004999999888241291],[0.6299999952316284,0.019999999552965164],[0.625,0.08500000089406967],[0.5799999833106995,0.2549999952316284],[0.5299999713897705,0.35499998927116394],[0.5199999809265137,0.35499998927116394],[0.46000000834465027,0.4399999976158142],[0.44999998807907104,0.4399999976158142],[0.41999998688697815,0.4749999940395355],[0.41499999165534973,0.4699999988079071],[0.4050000011920929,0.49000000953674316],[0.39500001072883606,0.48500001430511475],[0.3700000047683716,0.5149999856948853],[0.36000001430511475,0.5099999904632568],[0.3499999940395355,0.5299999713897705],[0.3449999988079071,0.5249999761581421],[0.29499998688697815,0.5649999976158142],[0.2800000011920929,0.5649999976158142],[0.2150000035762787,0.6050000190734863],[0.20000000298023224,0.6000000238418579],[0.1899999976158142,0.6150000095367432],[0.18000000715255737,0.6100000143051147],[0.12999999523162842,0.6299999952316284],[0.0949999988079071,0.625],[0.08500000089406967,0.6349999904632568],[0.07500000298023224,0.625],[0.06499999761581421,0.6349999904632568],[0.054999999701976776,0.625],[0.04500000178813934,0.6349999904632568],[0.0,0.6349999904632568],[-0.009999999776482582,0.625],[-0.019999999552965164,0.6349999904632568],[-0.029999999329447746,0.625],[-0.03999999910593033,0.6349999904632568],[-0.05000000074505806,0.625],[-0.06499999761581421,0.6349999904632568],[-0.07500000298023224,0.6200000047683716],[-0.08500000089406967,0.6299999952316284],[-0.0949999988079071,0.6200000047683716],[-0.10999999940395355,0.6299999952316284],[-0.11999999731779099,0.6150000095367432],[-0.12999999523162842,0.625],[-0.14499999582767487,0.6100000143051147],[-0.1550000011920929,0.6200000047683716],[-0.16500000655651093,0.6100000143051147],[-0.17499999701976776,0.6150000095367432],[-0.20999999344348907,0.5950000286102295],[-0.2199999988079071,0.6000000238418579],[-0.23000000417232513,0.5849999785423279],[-0.23999999463558197,0.5950000286102295],[-0.25,0.5799999833106995],[-0.25999999046325684,0.5849999785423279],[-0.27000001072883606,0.5699999928474426],[-0.2800000011920929,0.574999988079071],[-0.3100000023841858,0.550000011920929],[-0.3199999928474426,0.5550000071525574],[-0.3449999988079071,0.5299999713897705],[-0.35499998927116394,0.5350000262260437],[-0.36500000953674316,0.5149999856948853],[-0.375,0.5199999809265137],[-0.38499999046325684,0.5049999952316284],[-0.38999998569488525,0.5099999904632568],[-0.4000000059604645,0.49000000953674316],[-0.4099999964237213,0.4950000047683716],[-0.4950000047683716,0.4099999964237213],[-0.5899999737739563,0.25999999046325684],[-0.6150000095367432,0.20000000298023224],[-0.6399999856948853,0.09000000357627869],[-0.6449999809265137,0.004999999888241291],[-0.6549999713897705,0.0],[-1.6299999952316284,0.0]]
_GER_PATH = [[-0.635,0.005],[-0.632,-0.008],[-0.63,-0.02],[-0.627,-0.032],[-0.625,-0.044],[-0.623,-0.056],[-0.622,-0.067],[-0.621,-0.078],[-0.62,-0.089],[-0.619,-0.1],[-0.618,-0.111],[-0.617,-0.123],[-0.616,-0.134],[-0.614,-0.144],[-0.612,-0.154],[-0.611,-0.165],[-0.609,-0.176],[-0.606,-0.186],[-0.603,-0.196],[-0.6,-0.207],[-0.596,-0.217],[-0.592,-0.228],[-0.588,-0.238],[-0.583,-0.249],[-0.578,-0.259],[-0.573,-0.27],[-0.567,-0.28],[-0.562,-0.29],[-0.557,-0.301],[-0.552,-0.312],[-0.547,-0.323],[-0.541,-0.334],[-0.537,-0.344],[-0.531,-0.354],[-0.526,-0.364],[-0.52,-0.373],[-0.514,-0.383],[-0.508,-0.391],[-0.502,-0.399],[-0.495,-0.406],[-0.488,-0.413],[-0.48,-0.42],[-0.473,-0.427],[-0.466,-0.433],[-0.458,-0.44],[-0.45,-0.446],[-0.442,-0.454],[-0.434,-0.462],[-0.425,-0.47],[-0.417,-0.478],[-0.409,-0.486],[-0.4,-0.495],[-0.391,-0.503],[-0.383,-0.51],[-0.374,-0.517],[-0.365,-0.524],[-0.356,-0.53],[-0.347,-0.536],[-0.339,-0.542],[-0.33,-0.547],[-0.321,-0.553],[-0.312,-0.558],[-0.302,-0.564],[-0.293,-0.568],[-0.284,-0.574],[-0.275,-0.579],[-0.265,-0.585],[-0.255,-0.589],[-0.245,-0.593],[-0.234,-0.598],[-0.224,-0.601],[-0.213,-0.605],[-0.202,-0.608],[-0.191,-0.612],[-0.18,-0.615],[-0.169,-0.617],[-0.157,-0.62],[-0.147,-0.623],[-0.136,-0.626],[-0.125,-0.629],[-0.114,-0.632],[-0.102,-0.634],[-0.091,-0.636],[-0.08,-0.638],[-0.069,-0.639],[-0.058,-0.64],[-0.046,-0.641],[-0.034,-0.641],[-0.021,-0.64],[-0.008,-0.638],[0.005,-0.635]]


SHAPES = {
    "square": dict(area=1.0, label="1", unit="area of a 1 × 1 square", col=(56, 189, 248), dur=3.4,
                   cap=("a 1 × 1 square just slides round the corner", "it never has to turn: area 1"), big=("A square? Easy", "")),
    "rect": dict(area=2.0, label="2", unit="area of a 2 × 1 rectangle", col=(248, 90, 100), dur=4.6,
                 cap=("longer: a 2 × 1 rectangle, area 2", "it fills the hallway's width exactly"), big=("Longer?", "Stuck!")),
    "disc": dict(area=1.5708, label="1.5708", unit="area of a half-disc", col=(52, 211, 153), dur=4.4,
                 cap=("round it off: a half-disc of radius 1", "area = π × 1² ÷ 2 = π/2 ≈ 1.5708"), big=("Round it off...", "It turns!")),
    "hammersley": dict(area=2.2074, label="2.2074", unit="Hammersley's sofa (1968)", col=(167, 139, 250), dur=4.6,
                       cap=("Hammersley, 1968: cut a hole for the corner", "area = π/2 + 2/π ≈ 2.2074"), big=("Cut a hole for the corner", "Bigger!")),
    "gerver": dict(area=2.2195, label="2.2195", unit="Gerver's sofa (1992)", col=(96, 165, 250), dur=5.2,
                   cap=("Gerver, 1992: it touches the walls the whole way", "18 pieces: 3 straight + 15 curved, area ≈ 2.2195"), big=("Touch every wall", "The biggest. Proven!")),
}
ORDER = ["square", "rect", "disc", "hammersley", "gerver"]


def _ss(x): x = min(max(float(x), 0.0), 1.0); return x * x * (3 - 2 * x)


def _dense(P, n=40):
    P = np.asarray(P, float); Q = np.vstack([P, P[:1]]); out = []
    for a, b in zip(Q[:-1], Q[1:]):
        for u in np.linspace(0, 1, n, endpoint=False): out.append(a + (b - a) * u)
    return np.array(out)


def _poly(name):
    if name == "square": return np.array([(-.5, 0), (.5, 0), (.5, 1), (-.5, 1)], float)
    if name == "rect": return np.array([(-1, 0), (1, 0), (1, 1), (-1, 1)], float)
    if name == "disc":
        a = np.linspace(0, math.pi, 60); return np.c_[np.cos(a), np.sin(a)]
    if name == "hammersley":
        L = 4 / math.pi; r = 2 / math.pi; pts = []
        a = np.linspace(0, math.pi / 2, 30)
        pts += [(L / 2 + math.cos(q), math.sin(q)) for q in a]                      # right quarter disc: (L/2+1,0) -> (L/2,1)
        pts += [(-L / 2 + math.cos(q), math.sin(q)) for q in np.linspace(math.pi / 2, math.pi, 30)]   # left: (-L/2,1) -> (-L/2-1,0)
        pts += [(-r, 0)]
        pts += [(r * math.cos(q), r * math.sin(q)) for q in np.linspace(math.pi, 0, 40)]     # hole
        pts += [(r, 0)]
        return np.array(pts, float)
    return np.array(_GER_POLY, float)


def _rot(P, th):
    c, s = math.cos(th), math.sin(th)
    return np.c_[c * P[:, 0] + s * P[:, 1], -s * P[:, 0] + c * P[:, 1]]     # clockwise (y up)


def _motion(name):
    """-> fn(theta) -> (tx, ty): shape pushed into the outer corner (touching both outer walls)."""
    P = _dense(_poly(name), 12)
    if name == "gerver":
        pa = np.array(_GER_PATH, float); th = np.linspace(0, math.pi / 2, len(pa))
        return lambda t: (float(np.interp(t, th, pa[:, 0])), float(np.interp(t, th, pa[:, 1])))
    def f(t):
        R = _rot(P, t); return 1 - R[:, 0].max(), 1 - R[:, 1].max()
    return f


def _jam(name):
    """first rotation angle at which the pushed-in shape cuts into the solid inner corner (None = it turns)."""
    P = _dense(_poly(name), 40); f = _motion(name)
    for t in np.linspace(0, math.pi / 2, 400):
        tx, ty = f(t); R = _rot(P, t) + (tx, ty)
        if (np.minimum(-R[:, 0], -R[:, 1]) > 0.004).any(): return float(t)
    return None


def _check(c, x, y, s, col, a):
    p = skia.Path(); p.moveTo(x - 0.5 * s, y); p.lineTo(x - 0.12 * s, y + 0.4 * s); p.lineTo(x + 0.55 * s, y - 0.42 * s)
    c.drawPath(p, stroke_paint(col, 0.22 * s, a, blur=6)); c.drawPath(p, stroke_paint((255, 255, 255), 0.1 * s, a))


def moving_sofa(path, seed=1, text=True, dry=False, u=250.0, hue=0.0, speed=1.0, l1="What Is the Biggest Shape", l2="That Can Turn a", hi="Corner?",
                order=None):
    rng = np.random.default_rng(seed); order = order or ORDER
    Xi, Yi = 750.0, 770.0                       # inner corner on screen (x right, y down); hallway width u
    Xr = Xi + u; Yt = Yi - u
    def scr(P): return np.c_[Xi + P[:, 0] * u, Yi - P[:, 1] * u]
    def tint(col):
        if hue == 0: return col
        import colorsys
        h, s, v = colorsys.rgb_to_hsv(*(q / 255 for q in col)); r, g, b = colorsys.hsv_to_rgb((h + hue) % 1, s, v); return (r * 255, g * 255, b * 255)
    plan = []; t_ = 0.0
    for nm in order:
        d = SHAPES[nm]["dur"] / speed; plan.append((nm, t_, d)); t_ += d
    total = t_ + 2.6 / speed
    stars = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(1, 3.2), rng.uniform(0, TAU)) for _ in range(150)]
    A = Audio(); V = Writer(path, dry); fr = Frame()
    A.tone(0, E.midi(45), 0.09, total, "pad"); A.tone(0, E.midi(52), 0.07, total, "pad"); A.tone(0, E.midi(57), 0.05, total, "pad")
    info = {}
    for nm, t0, d in plan:
        sh = SHAPES[nm]; jam = _jam(nm); mot = _motion(nm); k = d / sh["dur"]
        info[nm] = (jam, mot)
        A.tone(t0, 330, 0.08, 0.5, "whoosh")
        if nm == "square":
            A.note(t0 + 0.9 * k, 76, 0.14, 0.5, "chime"); A.tone(t0 + 2.1 * k, 300, 0.1, 0.5, "whoosh")
        elif jam is not None:
            tj = t0 + (1.0 + 1.1) * k
            A.tone(tj, 90, 0.5, 0.3, "thud"); A.tone(tj, 160, 0.25, 0.1, "clack")
            n_ = int(0.55 * E.SR); tt = np.arange(n_) / E.SR
            buz = (np.sign(np.sin(TAU * 96 * tt)) * 0.5 + np.sign(np.sin(TAU * 101 * tt)) * 0.4) * np.exp(-tt * 3.2) * np.minimum(1, tt * 200)
            A.clip(tj + 0.05, (buz * 0.22).astype(np.float32), E.SR, 1.0)
        else:
            tw = t0 + 3.0 * k
            for q, m in enumerate((72, 76, 79, 84)): A.note(tw + 0.07 * q, m + {"disc": 0, "hammersley": 2, "gerver": 4}.get(nm, 0), 0.16, 1.1, "chime")
            A.tone(tw, 0, 0.2, 1.2, "whoosh")
        # tone while it rotates (rises with angle)
        if nm != "square" :
            for q in range(10): A.note(t0 + (1.05 + 0.18 * q) * k, 50 + q * 2, 0.045, 0.25, "pluck")
    tend = plan[-1][1] + plan[-1][2]
    A.tone(tend, 0, 0.5, 2.6, "crash"); A.chord(tend + 0.08, 52, 0.28)
    nf = int(total * FPS)
    if dry:
        for _ in range(nf): V.write(None)
        return V.close(A)
    polys = {nm: _poly(nm) for nm in order}
    counter = 0.0; cur_area = 0.0; prev_area = 0.0
    grid = skia.Paint(AntiAlias=True, Color=rgb((120, 90, 255), 38), Style=skia.Paint.kStroke_Style, StrokeWidth=1.2)
    for f in range(nf):
        t = f / FPS; c = fr.c
        fr.clear((12, 8, 40), (5, 4, 22))
        for (sx_, sy_, sr, sp) in stars:
            c.drawCircle(sx_, sy_, sr * (0.55 + 0.45 * math.sin(t * 1.3 + sp)), fill_paint((210, 215, 255), int(80 + 70 * math.sin(t * 1.3 + sp))))
        # the active shape
        act = None
        for nm, t0, d in plan:
            if t0 - 0.1 <= t < t0 + d: act = (nm, t0, d)
        if act is None: act = plan[-1] if t >= tend else plan[0]
        nm, t0, d = act; sh = SHAPES[nm]; k = d / sh["dur"]; jam, mot = info[nm]; lt = (t - t0) / k
        col = tint(sh["col"])
        # --- hallway
        hall = skia.Path(); hall.moveTo(-10, Yt); hall.lineTo(Xr, Yt); hall.lineTo(Xr, 1330); hall.lineTo(Xi, 1330); hall.lineTo(Xi, Yi); hall.lineTo(-10, Yi); hall.close()
        c.drawPath(hall, fill_paint((40, 28, 110), 120))
        c.save(); c.clipPath(hall, doAntiAlias=True)
        for gx_ in np.arange(Xi - u * 4, Xr + 1, u / 4): c.drawLine(gx_, Yt, gx_, 1330, grid)
        for gy_ in np.arange(Yt, 1331, u / 4): c.drawLine(0, gy_, Xr, gy_, grid)
        c.restore()
        outer = polyline([(-10, Yt), (Xr, Yt), (Xr, 1330)]); inner = polyline([(-10, Yi), (Xi, Yi), (Xi, 1330)])
        wcol = mix((150, 110, 255), col, 0.0)
        flash_red = 0.0
        # --- shape pose
        jt = jam if jam is not None else None
        if nm == "square":
            slide = _ss(lt / 0.9); th = 0.0; tx0, ty0 = mot(0.0)
            tx = tx0 - 1.9 * (1 - slide); ty = ty0 - 1.6 * _ss((lt - 1.2) / 1.5)
            alpha = 1 - _ss((lt - 2.5) / 0.6) if lt > 2.5 else 1.0
        else:
            end_th = jt if jt is not None else math.pi / 2
            if jt is not None:
                over = 0.025
                rt = _ss((lt - 1.0) / 1.1)
                th = (jt + over * math.sin(min(1.0, max(0.0, (lt - 2.1) / 0.2)) * math.pi)) * rt if lt < 2.3 else jt
                if lt > 2.1: flash_red = max(0.0, 1 - (lt - 2.1) / 1.2)
                shake = (0.012 * math.sin((lt - 2.1) * 55) * math.exp(-(lt - 2.1) * 3.0)) if lt > 2.1 else 0.0
            else:
                rt = _ss((lt - 1.0) / 2.0); th = end_th * rt; shake = 0.0
            tx0, ty0 = mot(max(th, 0.0)); slide = _ss(lt / 0.9)
            tx = tx0 - 2.0 * (1 - slide); ty = ty0
            if jt is not None:
                tx += shake; alpha = 1 - _ss((lt - 3.5) / 0.8) if lt > 3.5 else 1.0
                if lt > 3.2: tx -= 1.6 * _ss((lt - 3.2) / 1.0)
            else:
                alpha = 1.0
                if lt > 3.05: ty -= 1.9 * _ss((lt - 3.05) / 1.2); alpha = 1 - _ss((lt - 3.7) / (0.9 if nm != "gerver" else 1.0))
        if lt < 0: alpha = 0.0
        if nm != "square" and slide < 1: tx0, ty0 = mot(0.0)
        # wall glow (reacts to contact)
        c.drawPath(outer, stroke_paint(wcol, 16, 70, blur=10)); c.drawPath(outer, stroke_paint((190, 160, 255), 3.5))
        c.drawPath(inner, stroke_paint(wcol, 16, 70, blur=10)); c.drawPath(inner, stroke_paint((190, 160, 255), 3.5))
        if flash_red > 0:
            c.drawCircle(Xi, Yi, 60 + 30 * (1 - flash_red), fill_paint((255, 60, 70), int(150 * flash_red), blur=24))
        # --- draw the shape
        if alpha > 0.01 and lt >= -0.1:
            P = polys[nm]; Q = scr(_rot(P, th) + (tx, ty)); pth = polyline([tuple(q) for q in Q], close=True)
            ys = Q[:, 1]; g = skia.GradientShader.MakeLinear([(0, ys.min()), (0, ys.max())],
                                                           [rgb(mix(col, (255, 255, 255), 0.35), int(235 * alpha)), rgb(mix(col, (40, 20, 120), 0.25), int(225 * alpha))])
            if nm == "gerver":
                g = skia.GradientShader.MakeLinear([(Q[:, 0].min(), ys.min()), (Q[:, 0].max(), ys.max())],
                                                   [rgb((120, 200, 255), int(235 * alpha)), rgb((170, 120, 255), int(225 * alpha))])
            c.drawPath(pth, fill_paint(col, int(90 * alpha), blur=22))
            p_ = skia.Paint(AntiAlias=True, Shader=g); c.drawPath(pth, p_)
            c.drawPath(pth, stroke_paint((255, 255, 255), 3, int(200 * alpha)))
        # --- success ripple / check / finale
        ok_t = 3.0 if jt is None and nm != "square" else (1.3 if nm == "square" else None)
        if ok_t is not None and lt > ok_t and nm != "square":
            u_ = (lt - ok_t) / k
            for q in range(2 if nm != "gerver" else 4):
                r_ = (u_ - 0.12 * q) * 520
                if r_ > 0: c.drawCircle(Xi + 0.5 * u, Yi - 0.4 * u, r_, stroke_paint(col, 3, int(180 * max(0.0, 1 - r_ / 520))))
            _check(c, Xi + 0.5 * u, Yi - 0.3 * u, 40, (110, 255, 190), int(255 * _ss(u_ * 4) * (1 - _ss((lt - 4.1) / 0.4))))
        if nm == "gerver" and t >= tend - 0.4:
            u_ = (t - (tend - 0.4));
            for q in range(5):
                r_ = (u_ - 0.22 * q) * 800
                if r_ > 0: c.drawCircle(Xi + 0.4 * u, Yi - 0.2 * u, r_, stroke_paint(mix(col, (255, 255, 255), 0.3), 4, int(200 * max(0.0, 1 - r_ / 1100))))
            rr = np.random.default_rng(7)
            for q in range(70):
                ang = rr.uniform(0, TAU); sp_ = rr.uniform(200, 900); rr2 = rr.uniform(2, 5)
                px_ = Xi + 0.4 * u + math.cos(ang) * sp_ * u_ * 0.8; py_ = Yi - 0.2 * u + math.sin(ang) * sp_ * u_ * 0.8 + 120 * u_ * u_
                c.drawCircle(px_, py_, rr2, fill_paint(mix(col, (255, 255, 255), 0.5), int(255 * max(0.0, 1 - u_ / 2.2))))
        # --- text
        if text:
            f1 = E._font(52); f2 = E._font(52)
            draw_text(c, l1, W / 2, 130, 52, WHITE, stroke=0, shadow=False)
            w1 = E.text_w(l2 + " ", 52); w2 = E.text_w(hi, 52); x0 = W / 2 - (w1 + w2) / 2
            draw_text(c, l2 + " ", x0, 200, 52, WHITE, stroke=0, shadow=False, align="left"); draw_text(c, hi, x0 + w1, 200, 52, (90, 230, 255), stroke=0, shadow=False, align="left")
            # animated counter
            tgt = SHAPES[nm]["area"]
            idx = order.index(nm); prevA = SHAPES[order[idx - 1]]["area"] if idx > 0 else 0.0
            val = prevA + (tgt - prevA) * _ss(lt / 0.8)
            txt = (f"{val:.4f}".rstrip("0").rstrip(".") if abs(val - tgt) < 1e-6 else f"{val:.4f}")
            if abs(val - tgt) < 1e-6: txt = {"square": "1", "rect": "2"}.get(nm, f"{tgt:.4f}")
            c.drawString(txt, W / 2 - E.text_w(txt, 124) / 2, 380, E._font(124), fill_paint((120, 220, 255), 90, blur=14))
            draw_text(c, txt, W / 2, 380, 124, WHITE, stroke=0, shadow=False)
            draw_text(c, SHAPES[nm]["unit"], W / 2, 438, 30, (190, 175, 255), stroke=0, shadow=False, bold=False)
            # captions
            ca = int(255 * _ss(lt / 0.5) * (1 - _ss((lt - (d / k - 0.5)) / 0.4)))
            c1, c2 = SHAPES[nm]["cap"]; draw_text(c, c1, W / 2, 1400, 36, (225, 225, 240), stroke=0, shadow=False, bold=False, a=ca)
            draw_text(c, c2, W / 2, 1448, 28, (170, 160, 215), stroke=0, shadow=False, bold=False, a=ca)
            b1, b2 = SHAPES[nm]["big"]; done = (b2 and lt > (2.2 if jam is not None else 3.0))
            word = b2 if done else b1
            bc = (110, 255, 190) if (done and nm != "rect") else ((255, 90, 100) if done else (240, 240, 255))
            if nm == "gerver" and t > tend - 0.4: word = "The BIGGEST shape that can turn"; bc = (110, 255, 190)
            draw_text(c, word, W / 2, 1530, 50, bc, stroke=0, shadow=True, a=ca if not (nm == "gerver" and t > tend - 0.4) else 255)
        V.write(fr)
    return V.close(A)


def fit_moving_sofa(start=1, lo=18, hi=38, **kw):
    return start, moving_sofa(None, start, dry=True, **kw)


TEMPLATES = {"moving_sofa": {"fn": moving_sofa, "fit": fit_moving_sofa, "inspo": "in-20261219-v45w", "engine": "engine2",
                             "desc": "Moving-sofa problem: a glowing L-hallway, five shapes (square, rectangle that jams, half-disc, Hammersley, Gerver-style sofa) try to turn the corner with a live area counter; real touch-the-wall motion; buzz on jam, chime + ripple on success, shockwave finale.",
                             "knobs": ["order (shape list)", "u (hallway width)", "hue", "speed", "l1", "l2", "hi"],
                             "title": "What is the biggest shape that can turn a corner? 🛋️ #shorts #math"}}
