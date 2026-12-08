from auto_bounce2 import *
"""Inspo in-20261205-iyyr (Bounce Theory): 'THE PRESS MERGES EVERY PAIR - will it become the Sun?'

Dark starry space. A round glass flask with a glowing purple-pink neon outline is full of 1,024 grains of space dust.
A metal press plate comes down the neck, squeezes the pile, and every pair merges into the next cosmic body:
1,024 SPACE DUST -> 512 ROCKS -> 256 ASTEROIDS -> 128 MOONS -> 64 MERCURY -> 32 MARS -> 16 EARTH -> 8 NEPTUNE ->
4 SATURN -> 2 JUPITER -> 1 THE SUN (final form, glowing). Real 2D physics (pymunk): the new bodies pop in and tumble
down. Hydraulic thud per press, popping merges, victory chord + glow for the Sun.

cosmic_press(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 20 s).
"""
from auto_bounce2 import _planet
from scipy.spatial import cKDTree
import functools

CP_TIERS = [("SPACE DUST", (176, 150, 120)), ("ROCKS", (150, 132, 112)), ("ASTEROIDS", (110, 104, 100)), ("MOONS", (205, 205, 210)),
            ("MERCURY", (150, 146, 142)), ("MARS", (205, 90, 55)), ("EARTH", (60, 120, 220)), ("NEPTUNE", (60, 90, 235)),
            ("SATURN", (225, 195, 135)), ("JUPITER", (215, 160, 110)), ("THE SUN", (255, 200, 60))]


@functools.lru_cache(maxsize=64)
def _cp_sprite(tier, px):
    name, col = CP_TIERS[tier]; px = max(8, px); m = 1.9 if name == "SATURN" else 1.0
    s = int(px * 2 * m) + 4; S = skia.Surface(s, s); c = S.getCanvas(); c.clear(skia.Color(0, 0, 0, 0)); o = s / 2; R = px - 1
    rng = np.random.default_rng(tier)
    if name == "SATURN":
        c.save(); c.translate(o, o); c.rotate(-18); c.scale(1, 0.32)
        c.drawCircle(0, 0, R * 1.8, stroke_paint((235, 215, 170), R * 0.38, 190, cap=False)); c.restore()
    if name == "THE SUN":
        c.drawCircle(o, o, R, fill_paint(col, shader=skia.GradientShader.MakeRadial((o, o), R, [rgb((255, 255, 230)), rgb((255, 215, 80)), rgb((255, 150, 30))], [0, 0.6, 1])))
        return S.makeImageSnapshot()
    _planet(c, o, o, R, col, "earth" if name == "EARTH" else ("gas" if name in ("JUPITER", "SATURN", "NEPTUNE") else None), atm=False)
    if name in ("MOONS", "MERCURY", "ASTEROIDS", "ROCKS"):
        c.save(); p = skia.Path(); p.addCircle(o, o, R); c.clipPath(p, doAntiAlias=True)
        for _ in range(7):
            a, d = rng.uniform(0, TAU), rng.uniform(0, 0.7) * R; cr = rng.uniform(0.1, 0.22) * R
            c.drawCircle(o + d * math.cos(a), o + d * math.sin(a), cr, fill_paint(mix(col, (0, 0, 0), 0.35), 120))
        c.restore()
    if name == "MARS":
        c.save(); p = skia.Path(); p.addCircle(o, o, R); c.clipPath(p, doAntiAlias=True)
        for _ in range(4):
            c.drawOval(skia.Rect.MakeXYWH(o + rng.uniform(-0.8, 0.3) * R, o + rng.uniform(-0.6, 0.4) * R, R * 0.6, R * 0.25), fill_paint((120, 45, 30), 140))
        c.restore()
    if name == "JUPITER":
        c.save(); p = skia.Path(); p.addCircle(o, o, R); c.clipPath(p, doAntiAlias=True)
        for j in range(-4, 5):
            c.drawRect(skia.Rect(o - R, o + j * R * 0.22 - R * 0.06, o + R, o + j * R * 0.22 + R * 0.06), fill_paint((175, 105, 70) if j % 2 else (245, 225, 195), 130))
        c.drawCircle(o + R * 0.3, o + R * 0.3, R * 1.05, fill_paint((0, 0, 20), 110, blur=R * 0.25)); c.restore()
    return S.makeImageSnapshot()


def cosmic_press(path, seed=1, text=True, dry=False, levels=10, period=1.5, R=380.0, hue=0.85, l1="THE PRESS MERGES", l2="EVERY PAIR",
                 sub="will it become the Sun?", tiers=None, outro=3.2):
    rng = np.random.default_rng(seed); T = tiers or CP_TIERS
    k0 = len(T) - 1 - levels; n0 = 2 ** levels
    cx, cy = W / 2, 980.0; neck_w = 70.0; neck_top = cy - R - 120
    area = math.pi * R * R; r0 = math.sqrt(0.48 * area / (n0 * math.pi))
    rad = [r0 * math.sqrt(2) ** j for j in range(levels + 1)]
    sp = pymunk.Space(); sp.gravity = (0, 1500); sp.iterations = 12
    a_neck = math.asin(neck_w / R)
    pts = [(cx + R * math.sin(a), cy - R * math.cos(a)) for a in np.linspace(a_neck, TAU - a_neck, 120)]
    walls = [pymunk.Segment(sp.static_body, p, q, 6) for p, q in zip(pts[:-1], pts[1:])]
    walls += [pymunk.Segment(sp.static_body, pts[0], (cx + neck_w, neck_top), 6), pymunk.Segment(sp.static_body, pts[-1], (cx - neck_w, neck_top), 6)]
    for s in walls: s.elasticity = 0.3; s.friction = 0.5
    sp.add(*walls)
    plate = pymunk.Body(body_type=pymunk.Body.KINEMATIC); plate.position = (cx, cy - R * 0.78)
    pw = R * 0.92
    ps = pymunk.Segment(plate, (-pw, 0), (pw, 0), 10); ps.elasticity = 0.1; ps.friction = 0.6; sp.add(plate, ps)
    bodies = []
    def add(p, lv, v=(0, 0)):
        r = rad[lv]; b = pymunk.Body(r * r, pymunk.moment_for_circle(r * r, 0, r)); b.position = tuple(p); b.velocity = v
        s = pymunk.Circle(b, r); s.elasticity = 0.2; s.friction = 0.5; sp.add(b, s); bodies.append([b, s, lv, -9.0])
    # settle the dust: fill a hex lattice in the lower bowl
    yy = cy + R - r0 - 4; placed = 0; row = 0
    while placed < n0:
        half = math.sqrt(max(0.0, (R - r0 - 4) ** 2 - (yy - cy) ** 2)); x = cx - half + (r0 if row % 2 else 0)
        while x <= cx + half and placed < n0:
            add((x + rng.uniform(-0.5, 0.5), yy), 0); placed += 1; x += 2 * r0 + 0.6
        yy -= r0 * 1.75; row += 1
    for _ in range(90): sp.step(1 / 120)
    stars = np.c_[rng.uniform(0, W, 220), rng.uniform(0, H, 220), rng.uniform(0.3, 1, 220), rng.uniform(0, TAU, 220)]
    A = Audio(); V = Writer(path, dry); fr = Frame(); sub_n = 3; dt = 1 / (FPS * sub_n)
    t_start = 1.2; presses = [t_start + j * period for j in range(levels)]
    total = max(18.5, presses[-1] + period * 0.55 + outro)   # Shorts floor: the outro holds longer if there are few levels
    if PREV: total = min(total, PREV)
    nf = int(total * FPS); A.tone(0, E.midi(40), 0.1, total, "pad"); A.tone(0, E.midi(47), 0.06, total, "pad")
    level = 0; flashes = []; sun_t = None; done_merge = set()
    for f in range(nf):
        t = f / FPS
        # plate motion: down (40%), hold (10%), up (50%) of each period
        y_top = cy - R * 0.78; y_plate = y_top
        top_pile = min((b[0].position[1] - rad[b[2]] for b in bodies), default=cy)
        for j, tp in enumerate(presses):
            u = (t - tp) / period
            if 0 <= u < 1:
                y_bot = min(top_pile + 6, cy + R - 30)
                if u < 0.4: y_plate = y_top + (y_bot - y_top) * _smooth(u / 0.4)
                elif u < 0.5: y_plate = y_bot
                else: y_plate = y_bot + (y_top - y_bot) * _smooth((u - 0.5) / 0.5)
                if u >= 0.4 and j not in done_merge:
                    done_merge.add(j); level += 1
                    A.tone(t, 48, 0.7, 0.5, "thud"); A.tone(t, 0, 0.25, 0.35, "crash")
                    P = np.array([b[0].position for b in bodies]); n = len(bodies); new = []
                    order = np.lexsort((P[:, 0] * (1 - 2 * (np.round(P[:, 1] / (2.2 * rad[level - 1])) % 2)), np.round(P[:, 1] / (2.2 * rad[level - 1]))))
                    for q in range(0, n - 1, 2): new.append((P[order[q]] + P[order[q + 1]]) / 2)
                    for b in bodies: sp.remove(b[0], b[1])
                    bodies.clear()
                    for p in new:
                        add((p[0], min(p[1], cy + R - rad[level] - 8)), level, (rng.uniform(-60, 60), rng.uniform(-200, 0))); bodies[-1][3] = t
                        if len(new) <= 128: flashes.append((p[0], p[1], t))
                    for q in range(min(6, len(new))): A.tone(t + 0.03 * q + rng.uniform(0, 0.02), 0, 0.12, 0.1, "pop")
                    A.note(t + 0.05, 60 + [0, 2, 4, 5, 7, 9, 11, 12, 14, 16][min(level - 1, 9)], 0.2, 0.6, "chime")
                    if level == levels:
                        sun_t = t; A.chord(t + 0.1, 60, 0.3); A.chord(t + 0.5, 67, 0.22); A.tone(t, 0, 0.6, 2.0, "crash")
        pw = math.sqrt(max(0.0, R * R - (y_plate - cy) ** 2)) - 16; ps.unsafe_set_endpoints((-pw, 0), (pw, 0))
        for s_ in range(sub_n):
            p0 = plate.position[1]; plate.velocity = (0, (y_plate - p0) * FPS); sp.step(dt)
        plate.position = (cx, y_plate); plate.velocity = (0, 0)
        if dry: V.write(None); continue
        c = fr.c; fr.clear((14, 12, 30), (4, 4, 12))
        for x, y, b_, ph in stars: c.drawCircle(x, y, 1.6 * b_, fill_paint((255, 255, 255), int(200 * b_ * (0.7 + 0.3 * math.sin(t * 2 + ph)))))
        # flask
        fl = skia.Path(); fl.moveTo(cx - neck_w, neck_top)
        fl.lineTo(*pts[-1]); fl.arcTo(skia.Rect(cx - R, cy - R, cx + R, cy + R), -90 - math.degrees(a_neck), -(360 - 2 * math.degrees(a_neck)), False)
        fl.lineTo(cx + neck_w, neck_top)
        c.drawCircle(cx, cy, R, fill_paint(hsv(hue, 0.5, 0.3), 40))
        sh = skia.GradientShader.MakeLinear([(cx - R, cy - R), (cx + R, cy + R)], [rgb(hsv(hue - 0.1, 0.6, 1.0)), rgb(hsv(hue + 0.08, 0.6, 1.0)), rgb(hsv(hue - 0.3, 0.5, 1.0))])
        g = stroke_paint((255, 255, 255), 22, 90, blur=12); g.setShader(sh); c.drawPath(fl, g)
        g2 = stroke_paint((255, 255, 255), 5); g2.setShader(sh); c.drawPath(fl, g2)
        # bodies
        sun_glow = 0.0
        for b, s, lv, tb in bodies:
            k = min(1.0, (t - tb) / 0.25); sc = 0.6 + 0.4 * (1 - (1 - k) ** 2) + 0.12 * math.sin(math.pi * k)
            r = rad[lv] * sc; ti = k0 + lv
            if T[ti][0] == "THE SUN":
                sun_glow = min(1.0, (t - tb) / 0.6)
                draw_sprite(c, glow_dot((255, 190, 60), 256, 200), b.position[0], b.position[1], r * (2.2 + 0.15 * math.sin(t * 4)))
            img = _cp_sprite(ti, int(round(rad[lv]))); hw = img.width() / 2 * sc
            c.save(); c.translate(*b.position); c.rotate(math.degrees(b.angle) if T[ti][0] not in ("SATURN", "THE SUN", "JUPITER", "EARTH") else 0)
            c.drawImageRect(img, skia.Rect(-hw, -hw, hw, hw), skia.SamplingOptions(skia.FilterMode.kLinear)); c.restore()
        for x, y, tf in flashes:
            u = (t - tf) / 0.3
            if 0 <= u < 1: draw_sprite(c, glow_dot((255, 255, 255), a=160), x, y, 10 + 30 * u)
        flashes[:] = [fl_ for fl_ in flashes if t - fl_[2] < 0.3]
        # press: rod + plate
        yp = plate.position[1]
        c.drawRect(skia.Rect(cx - 18, neck_top - 60, cx + 18, yp), fill_paint((150, 150, 165), shader=skia.GradientShader.MakeLinear([(cx - 18, 0), (cx + 18, 0)], [rgb((110, 110, 125)), rgb((230, 230, 240)), rgb((120, 120, 135))])))
        c.drawRect(skia.Rect(cx - 48, neck_top - 70, cx + 48, neck_top - 46), fill_paint((170, 170, 185)))
        pl = skia.Rect(cx - pw, yp - 12, cx + pw, yp + 12)
        c.drawRect(pl.makeOffset(0, 8), fill_paint((0, 0, 0), 120, blur=8))
        c.drawRoundRect(pl, 5, 5, fill_paint((160, 160, 175), shader=skia.GradientShader.MakeLinear([(0, yp - 12), (0, yp + 12)], [rgb((235, 235, 245)), rgb((120, 120, 135))])))
        c.drawRect(skia.Rect(cx - pw, yp - 13, cx + pw, yp - 9), fill_paint((230, 190, 110)))
        if sun_glow > 0: c.drawRect(skia.Rect(0, 0, W, H), fill_paint((255, 210, 120), int(40 * sun_glow * max(0, 1 - (t - sun_t) / 1.5))))
        if text:
            title(c, l1, l2, 170, 70); draw_text(c, sub, W / 2, 300, 40, WHITE, stroke=4)
            ti = k0 + level; nm, col = T[ti]
            pop = 1 + 0.2 * max(0.0, 1 - (t - (presses[level - 1] + period * 0.4 if level else 0)) / 0.25) if level else 1.0
            c.save(); c.translate(W / 2, cy + R + 120); c.scale(pop, pop)
            draw_text(c, nm, 0, 0, 84, mix(col, (255, 255, 255), 0.35)); c.restore()
            draw_text(c, "FINAL FORM!" if nm == "THE SUN" else f"x {len(bodies):,}", W / 2, cy + R + 180, 46, YELLOW if nm == "THE SUN" else WHITE, stroke=5)
        V.write(fr)
    return V.close(A)


def _smooth(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)


TEMPLATES = {"cosmic_press": {"fn": cosmic_press, "fit": None, "inspo": "in-20261205-iyyr", "engine": "engine2",
                              "desc": "Neon space flask full of 1,024 dust grains; a press plate comes down and every pair merges into the next cosmic body (rocks, asteroids, moons ... Jupiter) until ONE Sun glows. Real pymunk pile, thud per press, pops, victory chord.",
                              "knobs": ["levels (merges, 6-10)", "period (s per press)", "R (flask)", "hue (flask neon)", "tiers (list of (name, rgb))", "outro", "l1", "l2", "sub"],
                              "title": "The press merges every pair… will it become the Sun? ☀️ #shorts #satisfying"}}
