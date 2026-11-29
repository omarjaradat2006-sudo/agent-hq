from auto_bounce2 import *
"""Inspo in-20261125-3c9d (Bounce Theory): spheres with radiating strings inside a gold circle.

Six pastel spheres bounce (zero gravity, elastic) inside a gold ring on a deep-blue background. Every sphere is tied to
every anchor point on the ring by a thin string of its own colour, so the fans sweep and overlap into moire patterns.
Wall hits play marimba notes whose pitch follows WHERE on the ring they hit (pentatonic), ball-ball hits chime.
Every few seconds one sphere pops and its fan retracts: complex -> clean two-sphere sweeps -> payoff, then the popped
spheres fade back to where they started (loops).

string_orbs(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 30 s).
"""

ORB_PAL = [(190, 140, 255), (255, 205, 80), (80, 225, 200), (110, 170, 255), (255, 140, 200), (245, 245, 250), (255, 160, 110)]
PENTA = [0, 2, 4, 7, 9]


def _vivid(col):
    import colorsys
    h, s_, v = colorsys.rgb_to_hsv(*(x / 255 for x in col))
    return tuple(int(x * 255) for x in colorsys.hsv_to_rgb(h, max(s_, 0.7) if s_ > 0.1 else 0.0, 1.0))


def string_orbs(path, seed=1, text=True, dry=False, n=6, anchors=48, R=450.0, speed=430.0, every=5.0, keep=2,
                links="fan", hue_shift=0.0, l1=None, l2="WATCH THE PATTERN CHANGE", root=60, tail=7.0):
    rng = np.random.default_rng(seed); cx, cy = W / 2, 915.0
    n = int(max(keep, min(7, n)))
    pal = list(ORB_PAL[:n]) if not hue_shift else [tuple(int(v) for v in hsv(hue_shift + k / n, 0.42, 1.0)) for k in range(n)]
    if l1 is None: l1 = f"{n} BALLS. {n * anchors} STRINGS."
    sp = pymunk.Space(); sp.gravity = (0, 0); sp.iterations = 10
    ring = []
    for a0 in np.linspace(0, TAU, 121)[:-1]:
        a1 = a0 + TAU / 120
        s = pymunk.Segment(sp.static_body, (cx + (R + 6) * math.cos(a0), cy + (R + 6) * math.sin(a0)), (cx + (R + 6) * math.cos(a1), cy + (R + 6) * math.sin(a1)), 6)
        s.elasticity = 1.0; s.friction = 0; s.collision_type = 1; ring.append(s)
    sp.add(*ring)
    anc = [(cx + R * math.cos(a), cy + R * math.sin(a)) for a in np.linspace(0, TAU, anchors, endpoint=False) + rng.uniform(0, TAU / anchors)]
    orbs = []
    for k in range(n):   # start on a ring, moving tangentially-ish
        a = TAU * k / n + rng.uniform(-0.2, 0.2); rr = R * rng.uniform(0.35, 0.6); rad = rng.uniform(26, 40)
        b = pymunk.Body(1, pymunk.moment_for_circle(1, 0, rad)); b.position = (cx + rr * math.cos(a), cy + rr * math.sin(a))
        va = a + math.pi / 2 + rng.uniform(-0.8, 0.8); v = speed * rng.uniform(0.85, 1.15); b.velocity = (v * math.cos(va), v * math.sin(va))
        s = pymunk.Circle(b, rad); s.elasticity = 1.0; s.friction = 0; s.collision_type = 2
        sp.add(b, s); orbs.append({"b": b, "s": s, "r": rad, "col": pal[k], "v": v, "p0": tuple(b.position), "v0": tuple(b.velocity), "alive": True, "pop": None, "k": k})
    A = Audio(); V = Writer(path, dry); fr = Frame()
    n_pop = n - keep; pop_t = [every * (j + 1) + 1.0 for j in range(n_pop)]
    t_end = (pop_t[-1] if pop_t else 6.0) + tail; total = t_end + 2.6
    A.tone(0, E.midi(root - 24), 0.10, total, "pad"); A.tone(0, E.midi(root - 17), 0.07, total, "pad")
    last = {"t": -1.0}; T = {"t": 0.0}

    def wall_hit(arb, space, data):
        sh = [s for s in arb.shapes if s.collision_type == 2][0]
        p = sh.body.position; ang = math.atan2(p.y - cy, p.x - cx) % TAU
        deg = int(ang / TAU * 10); m = root + 12 * (deg // 5) + PENTA[deg % 5]
        if T["t"] - last["t"] > 0.045:
            A.note(T["t"], m, 0.24, 0.35, "pluck"); A.note(T["t"], m + 12, 0.06, 0.25, "chime"); last["t"] = T["t"]
    def orb_hit(arb, space, data):
        if T["t"] - last["t"] > 0.045: A.note(T["t"], root + 19 + int(rng.integers(0, 5)) * 2, 0.12, 0.6, "chime"); last["t"] = T["t"]
    sp.on_collision(1, 2, begin=wall_hit); sp.on_collision(2, 2, begin=orb_hit)
    sub = 4; dt = 1 / (FPS * sub); nf = int(total * FPS); popped = 0; respawn = False
    bgsh = skia.GradientShader.MakeRadial((cx, cy), 1200, [rgb((14, 26, 62)), rgb((4, 7, 22))])
    for f in range(nf):
        t = f / FPS
        while popped < n_pop and t >= pop_t[popped]:   # pop the fastest-living orb that isn't one of the last `keep`
            alive = [o for o in orbs if o["alive"]]; o = alive[int(rng.integers(len(alive)))]
            o["alive"] = False; o["pop"] = t; sp.remove(o["b"], o["s"]); popped += 1
            A.tone(t, 0, 0.35, 0.2, "pop"); A.chord(t + 0.03, root - 12 + 5 * (popped % 3), 0.13, "chime")
        if not respawn and t >= t_end + 1.4:
            respawn = True
            for o in orbs:
                if not o["alive"]: o["fade"] = t
        for s_ in range(sub):
            T["t"] = t + s_ * dt; sp.step(dt)
            for o in orbs:   # keep each orb at its own speed (no energy drift), keep it inside
                if not o["alive"]: continue
                b = o["b"]; vx, vy = b.velocity; sv = math.hypot(vx, vy) or 1; b.velocity = (vx / sv * o["v"], vy / sv * o["v"])
                dx, dy = b.position.x - cx, b.position.y - cy; d = math.hypot(dx, dy)
                if d > R - o["r"]: b.position = (cx + dx / d * (R - o["r"]), cy + dy / d * (R - o["r"]))
        if t >= t_end and t < t_end + 0.02: A.chord(t, root, 0.2); A.tone(t, 0, 0.18, 1.4, "crash")
        if dry: V.write(None); continue
        c = fr.c; c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=bgsh))
        c.drawCircle(cx, cy, R + 6, stroke_paint((255, 190, 60), 26, 40, blur=14))
        draw_list = []
        for o in orbs:
            if o["alive"]: x, y = o["b"].position; a = 1.0; rad = o["r"]
            elif "fade" in o: x, y = o["p0"]; a = min(1.0, (t - o["fade"]) / 1.0); rad = o["r"]
            else:
                u = (t - o["pop"]) / 0.45
                if u > 1: continue
                x, y = o["b"].position; a = 1 - u; rad = o["r"] * (1 + 0.6 * u)
            draw_list.append((o, x, y, a, rad))
        for o, x, y, a, rad in draw_list:   # strings first (under the orbs)
            path_ = skia.Path(); reach = a
            for ax, ay in anc:
                path_.moveTo(x, y); path_.lineTo(x + (ax - x) * reach, y + (ay - y) * reach)
            c.drawPath(path_, stroke_paint(_vivid(o["col"]), 2.0, int(135 * a), cap=False))
        if links == "web":
            for i in range(len(draw_list)):
                for j in range(i + 1, len(draw_list)):
                    (_, x1, y1, a1, _), (_, x2, y2, a2, _) = draw_list[i], draw_list[j]
                    c.drawLine(x1, y1, x2, y2, stroke_paint((255, 255, 255), 2, int(90 * min(a1, a2))))
        c.drawCircle(cx, cy, R + 6, stroke_paint((235, 180, 60), 10))
        c.drawCircle(cx, cy, R + 6, stroke_paint((255, 225, 140), 3, 200))
        for ax, ay in anc: c.drawCircle(ax, ay, 3.2, fill_paint((255, 215, 120)))
        for o, x, y, a, rad in draw_list:
            draw_sprite(c, glow_dot(o["col"], a=int(150 * a)), x, y, rad * 2.4)
            if a >= 0.99: draw_sprite(c, sphere(o["col"]), x, y, rad)
            else: draw_sprite(c, sphere(o["col"]), x, y, rad, skia.Paint(Color=skia.Color(255, 255, 255, int(255 * a))))
        if text:
            title(c, l1, l2, 220, 76)
            live = sum(1 for o in orbs if o["alive"])
            if t < t_end:
                draw_text(c, f"{live} BALLS  •  {live * anchors} STRINGS", W / 2, 1440, 52, WHITE if live > keep else YELLOW, stroke=6)
            else:
                a_ = int(255 * min(1, (t - t_end) / 0.3) * (1 - max(0, t - t_end - 1.6) / 0.6) if t < t_end + 2.2 else 0)
                if a_ > 0: draw_text(c, "PURE GEOMETRY", W / 2, 1440, 64, YELLOW, stroke=8, a=max(0, a_))
        V.write(fr)
    return V.close(A)


def fit_string_orbs(start=1, lo=22, hi=38, **kw):
    return start, string_orbs(None, start, dry=True, **kw)


TEMPLATES = {"string_orbs": {"fn": string_orbs, "fit": fit_string_orbs, "inspo": "in-20261125-3c9d", "engine": "engine2",
                             "desc": "Pastel spheres bounce in a gold ring, each tied to every ring anchor by strings (moire fans); marimba note per wall hit by angle; spheres pop one by one down to 2, then return (loop).",
                             "knobs": ["n (4-7)", "anchors (24-72)", "speed", "every", "keep", "links (fan/web)", "hue_shift", "root", "l1", "l2"],
                             "title": "6 balls, 288 strings… watch the pattern 🎶 #shorts #satisfying"}}
