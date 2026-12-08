from auto_bounce2 import *
"""Inspo in-20261205-4jvv (Bounce Theory): three interlocking pastel gears with a rolling ball on a track.

Dark blue backdrop, a never-ending column of big soft pastel gears (pink, sky blue, tan, lilac, mint), each meshing
with the next and turning the other way. On every gear face there's a raised round track (2-3 coloured arcs with gaps).
The balls roll in the bottom of the track; when a gap swings under them they drop through and land in the next
gear's track (its gap swings round to the top at the same moment, because meshed gears turn in step). The camera follows
them down: 'GEAR 14'. Soft ratchet clicks for the teeth, clacks on the track, a pop + rising note on every drop.

gear_drop(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 24 s).
"""

GD_PAL = [(232, 178, 196), (168, 206, 226), (226, 190, 166), (196, 180, 226), (170, 214, 196), (236, 200, 214), (186, 196, 236)]
GD_TRACK = [(250, 245, 235), (176, 216, 240), (240, 196, 214), (190, 230, 206), (220, 206, 245)]


def gear_drop(path, seed=1, text=True, dry=False, R=480.0, omega=1.1, gaps=1, gap_deg=34.0, seams=3, lag=0.32, chute=60.0, balls=2, g=1900.0, secs=24.0,
              teeth=84, l1="WHERE WILL THE BALL END UP?", l2=None, palette=None):
    rng = np.random.default_rng(seed); pal = palette or GD_PAL
    cx = W / 2; D = 2 * R * 0.985; rt = R * 0.80; gw = math.radians(gap_deg)
    sp = pymunk.Space(); sp.gravity = (0, g); sp.iterations = 15
    gears = []   # dict(body, y, dir, col, arcs)

    def add_gear(k):
        y = 760 + k * D; d = 1 if k % 2 == 0 else -1
        b = pymunk.Body(body_type=pymunk.Body.KINEMATIC); b.position = (cx, y)
        # gap centres: synced so gear k's gap is at the bottom when gear k+1's is at the top
        base = math.pi / 2 if k % 2 == 0 else -math.pi / 2
        b.angle = d * (ph0 + omega * (now[0] - k * lag)); b.angular_velocity = d * omega
        arcs = []; segs = []
        cols = [GD_TRACK[int(rng.integers(len(GD_TRACK)))] for _ in range(gaps)]
        for j in range(gaps):
            g0 = base + j * TAU / gaps + gw / 2; g1 = base + (j + 1) * TAU / gaps - gw / 2
            for q in range(seams):     # coloured sections (visual seams only)
                arcs.append((g0 + (g1 - g0) * q / seams + 0.015, g0 + (g1 - g0) * (q + 1) / seams - 0.015, GD_TRACK[int(rng.integers(len(GD_TRACK)))]))
            angs = np.linspace(g0, g1, 18)
            for a0, a1 in zip(angs[:-1], angs[1:]):
                s = pymunk.Segment(b, (rt * math.cos(a0), rt * math.sin(a0)), (rt * math.cos(a1), rt * math.sin(a1)), 9)
                s.elasticity = 0.3; s.friction = 0.5; s.collision_type = 2; segs.append(s)
        sp.add(b, *segs)
        if k > 0:   # little chute between the tracks, so a dropped ball always lands on the next track
            for sg in (-1, 1):
                s = pymunk.Segment(sp.static_body, (cx + sg * chute * 2.7, y - D + rt + 14), (cx + sg * chute, y - rt - 14), 5); s.elasticity = 0.3; s.friction = 0.4
                sp.add(s); segs.append(s)
        gears.append({"b": b, "y": y, "d": d, "col": pal[(k + int(rng.integers(0, 2))) % len(pal)] if k else pal[0], "arcs": arcs, "segs": segs, "k": k})
    ph0 = -omega * 2.6; now = [0.0]       # first gap reaches the bottom after ~2.6 s
    for k in range(4): add_gear(k)
    bl = []
    for j in range(balls):
        b = pymunk.Body(1, pymunk.moment_for_circle(1, 0, 17)); b.position = (cx + (j - (balls - 1) / 2) * 60, 760 + rt - 60)
        s = pymunk.Circle(b, 17); s.elasticity = 0.35; s.friction = 0.35; s.collision_type = 1; sp.add(b, s); bl.append(b)
    hits = []
    sp.on_collision(1, 2, begin=lambda arb, s, d: hits.append(1))
    A = Audio(); V = Writer(path, dry); fr = Frame(); sub = 4; dt = 1 / (FPS * sub)
    total = secs if not PREV else min(secs, PREV); nf = int(total * FPS)
    A.tone(0, E.midi(43), 0.08, total, "pad"); A.tone(0, E.midi(50), 0.05, total, "pad")
    tooth_dt = TAU / teeth / omega; t_ = 0.0
    while t_ < total: A.tone(t_, 1800 + 200 * ((t_ / tooth_dt) % 2), 0.035, 0.03, "tick"); t_ += tooth_dt
    deepest = 0; cam = 0.0; last_clack = -1; drops = []
    for f in range(nf):
        t = f / FPS
        for s_ in range(sub):
            ts = t + s_ * dt; hits.clear(); sp.step(dt); now[0] = ts + dt
            for b in bl:
                v = b.velocity
                if abs(v[0]) > 1500 or abs(v[1]) > 1500: b.velocity = (max(-1500, min(1500, v[0])), max(-1500, min(1500, v[1])))
            if hits and ts - last_clack > 0.07:
                sp_ = max(math.hypot(*b.velocity) for b in bl)
                if sp_ > 120: A.tone(ts, 700 + rng.uniform(-60, 60), 0.10, 0.08, "clack"); A.impact(ts, sp_, 520, "chime", 0.06, unit=50, d=0.3)
                last_clack = ts
        # which gear is each ball in?  deepest reached
        for b in bl:
            k = int(round((b.position[1] - 760) / D))
            if k > deepest and abs(b.position[1] - (760 + k * D)) < rt * 0.8:
                deepest = k; A.tone(t, 0, 0.22, 0.12, "pop"); A.note(t, 64 + [0, 2, 4, 7, 9, 12, 14, 16][deepest % 8], 0.16, 0.6, "chime")
                drops.append(t)
        while gears[-1]["k"] < deepest + 3: add_gear(gears[-1]["k"] + 1)
        while gears[0]["k"] < deepest - 2:
            gd = gears.pop(0); sp.remove(gd["b"], *[s for s in gd["segs"] if s.body is gd["b"]]); sp.remove(*[s for s in gd["segs"] if s.body is not gd["b"]])
        ylow = max(b.position[1] for b in bl)
        target = min(ylow, 760 + (deepest + 0.6) * D) - 900
        cam += (max(0.0, target) - cam) * 0.06
        if dry: V.write(None); continue
        c = fr.c; fr.clear((58, 60, 122), (38, 40, 88))
        for gd in gears:
            y = gd["y"] - cam
            if y < -R - 40 or y > H + R + 40: continue
            ang = gd["b"].angle; col = gd["col"]
            path_ = skia.Path()
            for j in range(teeth * 2):
                rr = R if j % 2 == 0 else R - 18
                for q in (-0.5, 0.5):
                    a = ang + (j + q * 0.8) * math.pi / teeth
                    (path_.moveTo if (j == 0 and q == -0.5) else path_.lineTo)(cx + rr * math.cos(a), y + rr * math.sin(a))
            path_.close()
            c.save(); c.translate(10, 16); c.drawPath(path_, fill_paint((10, 10, 40), 90, blur=14)); c.restore()
            lo = mix(col, (60, 50, 90), 0.35); hi = mix(col, (255, 255, 255), 0.35)
            c.drawPath(path_, fill_paint(col, shader=skia.GradientShader.MakeLinear([(cx - R, y - R), (cx + R, y + R)], [rgb(hi), rgb(col), rgb(lo)])))
            c.drawCircle(cx, y, R - 22, stroke_paint(mix(col, (0, 0, 0), 0.18), 3, 120))
            c.drawCircle(cx, y, 9, fill_paint(mix(col, (0, 0, 0), 0.3)))
            for g0, g1, tc in gd["arcs"]:
                rect = skia.Rect(cx - rt, y - rt, cx + rt, y + rt); a0 = math.degrees(g0 + ang); sw = math.degrees(g1 - g0)
                p_ = skia.Path(); p_.addArc(rect, a0, sw)
                c.save(); c.translate(5, 8); c.drawPath(p_, stroke_paint((20, 20, 60), 22, 80, blur=5)); c.restore()
                c.drawPath(p_, stroke_paint(mix(tc, (0, 0, 0), 0.15), 22)); c.drawPath(p_, stroke_paint(mix(tc, (255, 255, 255), 0.4), 8, 220))
        for gd in gears[1:]:
            y = gd["y"] - cam
            for sg in (-1, 1):
                c.drawLine(cx + sg * chute * 2.7, y - D + rt + 14, cx + sg * chute, y - rt - 14, stroke_paint(mix(gd["col"], (60, 60, 100), 0.4), 8))
        for b in bl:
            x, y = b.position[0], b.position[1] - cam
            c.drawCircle(x + 5, y + 9, 17, fill_paint((10, 10, 40), 110, blur=6))
            draw_sprite(c, sphere((246, 214, 232), 96, 0.9, 0.35), x, y, 18)
        if text:
            if t < 4.0 or l2 is None:
                a_ = 255 if t < 3.5 else int(255 * max(0, 1 - (t - 3.5) / 0.5))
                if a_ > 0: draw_text(c, l1, W / 2, 200, 66, WHITE, a=a_)
            draw_text(c, f"GEAR {deepest + 1}", W / 2, 1440, 84, YELLOW if drops and t - drops[-1] < 0.4 else WHITE)
        V.write(fr)
    return V.close(A)


TEMPLATES = {"gear_drop": {"fn": gear_drop, "fit": None, "inspo": "in-20261205-4jvv", "engine": "engine2",
                           "desc": "Endless column of meshed pastel gears with raised round tracks (gaps); balls roll in the track and drop through each gap into the next gear (gaps sync because meshed gears turn in step); camera follows; GEAR N counter; ratchet ticks + pops.",
                           "knobs": ["R", "omega", "gaps", "gap_deg", "balls", "g", "secs", "teeth", "palette", "l1"],
                           "title": "Where will the ball end up? ⚙️ #shorts #satisfying"}}
