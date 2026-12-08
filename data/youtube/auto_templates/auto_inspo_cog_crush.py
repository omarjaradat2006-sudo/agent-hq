from auto_bounce2 import *
"""Inspo in-20261205-4m53 (Bounce Theory): 'Every broken ball makes the cog bigger... until it fits perfectly'.

Black stage, a big silver ring gear with teeth on the inside. A small cog rolls round inside it. Neon balls drop in and
bounce about; any ball caught between the cog and the ring gets crushed: the cog grows a little and two new balls drop
in. Few crushes at first, then the balls pile up and it snowballs, until the cog is the size of the ring and fits it
perfectly; the leftover balls get squeezed out over the top. HUD: 'Cog Size: 121 / 966 px', 'Balls Crushed', a little
'Balls over time' graph. Crunch pops, gear ticks, a big chord on the perfect fit.

cog_crush(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 24-30 s, set by the run).
"""

CC_COLS = [(255, 60, 80), (60, 255, 120), (80, 140, 255), (255, 220, 50), (255, 80, 230), (60, 230, 255), (255, 150, 40), (170, 90, 255)]


def _cc_gear(cx, cy, r_root, r_tip, n, ang, internal=False):
    p = skia.Path(); k = 0
    for i in range(n):
        a0 = ang + TAU * i / n
        for f, rr in ((0.0, r_root), (0.18, r_tip), (0.5, r_tip), (0.68, r_root)):
            a = a0 + f * TAU / n
            (p.moveTo if k == 0 else p.lineTo)(cx + rr * math.cos(a), cy + rr * math.sin(a)); k += 1
    p.close(); return p


def cog_crush(path, seed=1, text=True, dry=False, R=430.0, teeth=60, r0=0.125, orbit=1.5, per_crush=2, target=1500, maxb=900,
              grav=900.0, grow_rate=0.11, l1="Every broken ball makes the cog bigger...", l2="until it fits perfectly", full_at=27.0):
    rng = np.random.default_rng(seed)
    cx, cy = W / 2, 760.0; rb = 8.0; tooth = TAU * R / teeth * 0.32
    sp = pymunk.Space(); sp.gravity = (0, grav); sp.iterations = 8
    n = 140
    for i in range(n):
        a0, a1 = TAU * i / n, TAU * (i + 1) / n
        s = pymunk.Segment(sp.static_body, (cx + R * math.cos(a0), cy + R * math.sin(a0)), (cx + R * math.cos(a1), cy + R * math.sin(a1)), 4)
        s.elasticity = 0.55; s.friction = 0.3; sp.add(s)
    cog = pymunk.Body(body_type=pymunk.Body.KINEMATIC); rc = R * r0
    phi = -math.pi / 2 + 0.6; cog.position = (cx + (R - rc) * math.cos(phi), cy + (R - rc) * math.sin(phi))
    cs = pymunk.Circle(cog, rc - tooth * 0.3); cs.elasticity = 0.4; cs.friction = 0.6; sp.add(cog, cs)
    balls = []

    def spawn(k):
        for _ in range(k):
            if len(balls) >= maxb: return
            b = pymunk.Body(1, pymunk.moment_for_circle(1, 0, rb)); b.position = (cx + rng.uniform(-150, 150), cy - R + 60 + rng.uniform(0, 40))
            b.velocity = (rng.uniform(-200, 200), rng.uniform(0, 200))
            s = pymunk.Circle(b, rb); s.elasticity = 0.6; s.friction = 0.2; sp.add(b, s)
            balls.append((b, s, CC_COLS[int(rng.integers(len(CC_COLS)))]))
    spawn(1)
    A = Audio(); V = Writer(path, dry); fr = Frame(); sub = 3; dt = 1 / (FPS * sub)
    A.tone(0, E.midi(36), 0.06, 40, "pad"); A.tone(0, E.midi(43), 0.04, 40, "pad")
    crushed = 0; size = r0; th_c = 0.0; hist = []; last_snd = -1.0; tick_acc = 0.0
    fit_t = None; end_t = None; ejected = []; next_drop = 0.8
    f = 0
    while True:
        t = f / FPS
        if end_t is not None and t >= end_t: break
        if t > 38 or (PREV and t >= PREV): break
        for q in range(sub):
            ts = t + q * dt
            # cog size: from crushes, plus a floor that guarantees the fit by full_at
            want = r0 + (1 - r0) * min(1.0, crushed / target) ** 0.6
            floor = r0 + (1 - r0) * _cc_ease(min(1.0, max(0.0, (ts - (full_at - 13)) / 13)))
            size = min(1.0, size + grow_rate * dt, max(size, want, floor * 0.999))   # grows fast, but never jumps
            rc = R * size - (0 if size < 1 else 0)
            rc_eff = min(rc, R - 1.0)
            cs.unsafe_set_radius(max(10.0, rc_eff - tooth * 0.3))
            dphi = orbit * (1.0 - 0.6 * size) * dt
            phi += dphi
            th_c += -((R - rc_eff) / rc_eff) * dphi
            tgt = (cx + (R - rc_eff) * math.cos(phi), cy + (R - rc_eff) * math.sin(phi))
            cog.velocity = ((tgt[0] - cog.position[0]) / dt, (tgt[1] - cog.position[1]) / dt)
            cog.angular_velocity = -((R - rc_eff) / rc_eff) * orbit
            sp.step(dt)
            tick_acc += abs(dphi) * R / (TAU * R / teeth)
            if tick_acc >= 1 and fit_t is None:
                tick_acc -= 1
                if int(ts * 1000) % 2 == 0 or True: A.tone(ts, 1500, 0.035, 0.02, "tick")
            # crush: a ball pushed deep into the cog (trapped against the ring)
            cpos = cog.position; keep = []; nc = 0
            for b, s, col in balls:
                d = math.hypot(b.position[0] - cpos[0], b.position[1] - cpos[1])
                dr = math.hypot(b.position[0] - cx, b.position[1] - cy)
                if (d < rc_eff + rb + 2 and dr > R - 2 * rb - 8) or d < rc_eff - tooth * 0.3 + rb - 5 or dr > R + 30:   # caught in the mesh
                    sp.remove(b, s); nc += 1
                    if fit_t is not None or dr > R + 30: ejected.append([b.position[0], b.position[1], rng.uniform(-300, 300), rng.uniform(-900, -400), col])
                else: keep.append((b, s, col))
            balls[:] = keep
            if nc:
                crushed += nc
                if fit_t is None: spawn(per_crush * nc)
                if ts - last_snd > 0.03:
                    A.tone(ts, float(rng.uniform(300, 700)), min(0.3, 0.12 + 0.02 * nc), 0.06, "clack"); A.tone(ts, 0, min(0.2, 0.06 + 0.01 * nc), 0.05, "pop"); last_snd = ts
            if fit_t is None and crushed < 6 and ts >= next_drop: spawn(1); next_drop = ts + 0.9
            if fit_t is None and size >= 0.999:
                fit_t = ts; end_t = ts + 3.2
                A.chord(ts, 60, 0.35); A.tone(ts, 0, 0.4, 0.5, "thud")
                for q2, n_ in enumerate([0, 7, 12, 16, 19, 24]): A.note(ts + 0.15 + q2 * 0.09, 72 + n_, 0.16, 0.8, "chime")
        hist.append(len(balls))
        for e in ejected: e[0] += e[2] / FPS; e[1] += e[3] / FPS; e[3] += 1400 / FPS
        ejected[:] = [e for e in ejected if e[1] < H + 30][-1500:]
        f += 1
        if dry: V.write(None); continue
        c = fr.c; fr.clear((24, 24, 26), (8, 8, 10))
        c.drawCircle(cx, cy, R + 120, fill_paint((70, 70, 74), 60, blur=80))
        # ring gear
        ring = skia.Path(); ring.addCircle(cx, cy, R + 52)
        inner = _cc_gear(cx, cy, R + 10, R - 18, teeth, 0.0); ring.setFillType(skia.PathFillType.kEvenOdd); ring.addPath(inner)
        c.drawPath(ring, fill_paint((150, 152, 158), shader=skia.GradientShader.MakeLinear([(cx - R, cy - R), (cx + R, cy + R)], [rgb((215, 217, 222)), rgb((120, 122, 130)), rgb((190, 192, 198))])))
        c.drawCircle(cx, cy, R + 52, stroke_paint((90, 92, 98), 4)); c.drawPath(inner, stroke_paint((80, 82, 90), 2))
        c.drawCircle(cx, cy, R + 34, stroke_paint((235, 236, 240), 2, 120))
        # balls
        for b, s, col in balls:
            x, y = b.position; c.drawCircle(x, y, rb + 4, fill_paint(col, 60, blur=4)); c.drawCircle(x, y, rb, fill_paint(col)); c.drawCircle(x - 2.5, y - 2.5, 2.5, fill_paint((255, 255, 255), 190))
        # cog
        ccx, ccy = cog.position; ncog = max(8, int(round(teeth * rc_eff / R)))
        gp = _cc_gear(ccx, ccy, rc_eff - 16, rc_eff + 4, ncog, th_c)
        c.drawPath(gp, fill_paint((10, 10, 12), 120, blur=10))
        c.drawPath(gp, fill_paint((170, 172, 178), shader=skia.GradientShader.MakeRadial((ccx - rc_eff * 0.3, ccy - rc_eff * 0.3), rc_eff * 1.4, [rgb((236, 237, 240)), rgb((140, 142, 150))])))
        c.drawPath(gp, stroke_paint((90, 92, 100), 2))
        c.drawCircle(ccx, ccy, rc_eff * 0.72, stroke_paint((120, 122, 130), 3, 160))
        for k in range(6 if rc_eff > 60 else 0):
            a = th_c + k * TAU / 6; c.drawCircle(ccx + rc_eff * 0.48 * math.cos(a), ccy + rc_eff * 0.48 * math.sin(a), max(3.0, rc_eff * 0.05), fill_paint((110, 112, 120)))
        c.drawCircle(ccx, ccy, max(6.0, rc_eff * 0.09), fill_paint((90, 92, 100))); c.drawCircle(ccx, ccy, max(3.0, rc_eff * 0.04), fill_paint((230, 232, 236)))
        for x, y, _, _, col in ejected: c.drawCircle(x, y, rb, fill_paint(col))
        if fit_t is not None:
            k = max(0.0, 1 - (t - fit_t) / 0.6)
            if k > 0: c.drawCircle(cx, cy, R + 60, fill_paint((255, 255, 255), int(140 * k), blur=30))
        if text:
            draw_text(c, l1, W / 2, 150, 42, (225, 225, 230), stroke=0, shadow=True); draw_text(c, l2, W / 2, 202, 42, (225, 225, 230), stroke=0, shadow=True)
            if fit_t is not None:
                s_ = 1 + 0.3 * max(0.0, 1 - (t - fit_t) / 0.25)
                c.save(); c.translate(cx, cy + 20); c.scale(s_, s_); draw_text(c, "PERFECT FIT!", 0, 0, 96, (120, 255, 140), stroke=10); c.restore()
            disp = int(round(966 * min(1.0, rc_eff / R if size < 0.999 else 1.0)))
            yb = cy + R + 110
            draw_text(c, "Cog Size:", 170, yb - 40, 30, (200, 200, 205), stroke=0, shadow=False, align="left")
            draw_text(c, f"{disp} / 966 px", 170, yb + 8, 44, (255, 220, 90) if fit_t is not None else WHITE, stroke=0, shadow=False, align="left")
            lb = "Balls Crushed"; draw_text(c, lb, W - 170 - E._font(30).measureText(lb), yb - 40, 30, (200, 200, 205), stroke=0, shadow=False, align="left")
            nb_ = f"{crushed:,}"; draw_text(c, nb_, W - 170 - E._font(60).measureText(nb_), yb + 12, 60, (110, 255, 120), stroke=0, shadow=False, align="left")
            # graph
            gx0, gy0, gw, gh = 300, yb + 50, 480, 150
            c.drawLine(gx0, gy0 + gh, gx0 + gw, gy0 + gh, stroke_paint((120, 120, 126), 2)); c.drawLine(gx0, gy0, gx0, gy0 + gh, stroke_paint((120, 120, 126), 2))
            draw_text(c, "Balls over time", gx0 + gw / 2, gy0 + 14, 24, (200, 200, 205), stroke=0, shadow=False)
            if len(hist) > 2:
                mx = max(10, max(hist)); xs = np.linspace(gx0, gx0 + gw * min(1.0, len(hist) / (FPS * 28)), len(hist))
                pth = skia.Path(); pth.moveTo(xs[0], gy0 + gh - hist[0] / mx * (gh - 30))
                step_ = max(1, len(hist) // 300)
                for i in range(step_, len(hist), step_): pth.lineTo(xs[i], gy0 + gh - hist[i] / mx * (gh - 30))
                pp = stroke_paint((110, 255, 120), 4); pp.setShader(skia.GradientShader.MakeLinear([(gx0, 0), (gx0 + gw, 0)], [rgb((255, 70, 70)), rgb((255, 200, 60)), rgb((110, 255, 120))]))
                c.drawPath(pth, pp)
        V.write(fr)
    return V.close(A)


def _cc_ease(x):
    return x * x * (3 - 2 * x)


TEMPLATES = {"cog_crush": {"fn": cog_crush, "fit": None, "inspo": "in-20261205-4m53", "engine": "engine2",
                           "desc": "Black stage, silver internal ring gear; a small cog rolls inside it. Neon balls drop in; any ball trapped between cog and ring is crushed: cog grows, 2 new balls drop (snowballs) until the cog fills the ring - PERFECT FIT, leftovers squeezed out. HUD Cog Size x/966 px, Balls Crushed, balls-over-time graph. Crunch pops, gear ticks, chord.",
                           "knobs": ["R", "teeth", "r0 (start size)", "orbit (speed)", "per_crush (new balls)", "target (crushes to fill)", "maxb", "grav", "full_at", "l1", "l2"],
                           "title": "Every crushed ball makes the cog bigger ⚙️ until it fits perfectly #shorts #satisfying"}}
