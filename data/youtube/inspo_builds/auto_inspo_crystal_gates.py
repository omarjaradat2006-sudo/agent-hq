from auto_bounce2 import *
"""Inspo in-20261205-mvxk (Bounce Theory): '1 BALL VS 842 CRYSTAL BLOCKS - CAN IT REACH THE X1000?'

Night-blue backdrop. A rounded-diamond arena of glowing crystal tiles (blue/cyan outside, violet inside) split by thin
white walls. One ball bounces in, smashing every tile it touches into falling glitter. Gaps in the walls hold multiplier
gates (x2 x3 x4 x5): every ball that flies through splits. Balls that fall out of the drain at the bottom are lost. The
x1000 star in the middle is the prize: when a ball finally reaches it, a thousand balls burst out and the crystal is
wiped out. HUD: 'BALLS: n   CRYSTAL LEFT: x%'. Glassy ticks for every tile, pops + rising notes for gates, big chord for
x1000.

crystal_gates(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 22-34 s, set by the run).
"""

CG_GATE = {2: (120, 220, 90), 3: (240, 80, 110), 4: (250, 160, 40), 5: (80, 210, 240), 10: (200, 120, 255)}


def _cg_r(th, R, p):
    a = th - math.pi / 4
    return R / (abs(math.cos(a)) ** p + abs(math.sin(a)) ** p) ** (1 / p)


def crystal_gates(path, seed=1, text=True, dry=False, rings=(430, 360, 270, 175), core=64, p=3.0, tile=22, mults=None,
                  g=90.0, vmin=720.0, force_at=21.0, maxb=650, chunk=0.8, min_core=17.0, l2="CAN IT REACH THE X1000?"):
    rng = np.random.default_rng(seed); rngd = np.random.default_rng(seed + 99)   # rngd: visuals only (dry == real)
    cx, cy = W / 2, 830.0
    sp = pymunk.Space(); sp.gravity = (0, g); sp.iterations = 6
    BALL, TILE, WALL, GATE, CORE = 1, 2, 3, 4, 5
    # gates: one or two per inner wall
    if mults is None:
        mults = [[int(rng.choice([2, 3, 4])) for _ in range(4)], [int(rng.choice([2, 3, 5])) for _ in range(3)], [int(rng.choice([3, 4, 5])) for _ in range(3)]]
    gates = []; wall_segs = []
    for wi, R in enumerate(rings):
        gaps = []
        if wi == 0: gaps.append((math.pi / 2, 40.0, None))                       # drain at the bottom tip
        else:
            base = rng.uniform(0, TAU)
            for k, m in enumerate(mults[wi - 1]):
                gaps.append((base + k * TAU / len(mults[wi - 1]) + rng.uniform(-0.25, 0.25), 52.0, m))
        n = 260; pts = []
        for i in range(n + 1):
            th = TAU * i / n; rr = _cg_r(th, R, p); pts.append((cx + rr * math.cos(th), cy + rr * math.sin(th), th))
        for a, b in zip(pts[:-1], pts[1:]):
            mid = (a[2] + b[2]) / 2; rr = _cg_r(mid, R, p)
            if any(abs((mid - ga + math.pi) % TAU - math.pi) * rr < gw / 2 for ga, gw, _ in gaps): continue
            s = pymunk.Segment(sp.static_body, a[:2], b[:2], 3); s.elasticity = 0.95; s.friction = 0.0; s.collision_type = WALL
            if wi == 0: sp.add(s)                          # inner rings are drawn lines: balls carve through the crystal
            wall_segs.append((s, wi))
        for ga, gw, m in gaps:
            if m is None: continue
            rr = _cg_r(ga, R, p); gx, gy = cx + rr * math.cos(ga), cy + rr * math.sin(ga)
            s = pymunk.Circle(sp.static_body, 26, (gx, gy)); s.sensor = True; s.collision_type = GATE; sp.add(s)
            gates.append({"shape": s, "m": m, "x": gx, "y": gy, "flash": -9})
    core_s = pymunk.Circle(sp.static_body, core * 0.8, (cx, cy)); core_s.sensor = True; core_s.collision_type = CORE; sp.add(core_s)
    # tiles
    tiles = {}; th_ = tile - 3; grid_ix = {}; ix_of = {}
    for y in np.arange(cy - 520, cy + 520, tile):
        for x in np.arange(cx - 520, cx + 520, tile):
            u, v = (x - cx), (y - cy); th = math.atan2(v, u); rho = math.hypot(u, v)
            bands = [rho < _cg_r(th, R, p) for R in rings]
            if not bands[0] or rho < core + 12: continue
            if abs(rho - _cg_r(th, rings[0], p)) < th_ / 2 + 1.5: continue
            if any(abs(rho - _cg_r(th, R, p)) < th_ / 2 - 3 for R in rings[1:]): continue
            band = sum(bands) - 1
            s = pymunk.Poly(sp.static_body, [(x - th_ / 2, y - th_ / 2), (x + th_ / 2, y - th_ / 2), (x + th_ / 2, y + th_ / 2), (x - th_ / 2, y + th_ / 2)])
            s.elasticity = 0.9; s.friction = 0.0; s.collision_type = TILE; sp.add(s)
            base = [(70, 170, 240), (60, 200, 230), (110, 110, 240), (150, 90, 230)][min(band, 3)]
            tiles[s] = (x, y, mix(base, (255, 255, 255), float(rng.uniform(0, 0.25))), band)
            key = (int(round((x - cx) / tile)), int(round((y - cy) / tile))); grid_ix[key] = s; ix_of[s] = key
    NT = len(tiles)
    balls = {}   # body -> dict(col, used)
    flt = pymunk.ShapeFilter(group=7)

    def add_ball(x, y, vx, vy, col, used):
        if len(balls) >= maxb: return
        b = pymunk.Body(1, pymunk.moment_for_circle(1, 0, 9)); b.position = (x, y); b.velocity = (vx, vy)
        s = pymunk.Circle(b, 9); s.elasticity = 0.95; s.friction = 0.0; s.collision_type = BALL; s.filter = flt
        sp.add(b, s); balls[b] = {"col": col, "used": set(used), "s": s}
    broke = set(); gate_hits = []; core_hit = []
    def _pick(arb, ct):
        a_, b_ = arb.shapes
        return (a_, b_) if a_.collision_type == ct else (b_, a_)
    def on_tile(arb, space, data):
        broke.add(_pick(arb, TILE)[0])
    def on_gate(arb, space, data):
        gs, bs = _pick(arb, GATE); gate_hits.append((bs.body, gs))
    def on_core(arb, space, data):
        core_hit.append(1)
    sp.on_collision(BALL, TILE, pre_solve=on_tile); sp.on_collision(BALL, GATE, pre_solve=on_gate); sp.on_collision(BALL, CORE, pre_solve=on_core)
    add_ball(cx + 150, cy - _cg_r(-math.pi / 2, rings[0], p) + 40, -180, 60, WHITE, [])
    A = Audio(); V = Writer(path, dry); fr = Frame(); sub = 3; dt = 1 / (FPS * sub)
    A.tone(0, E.midi(38), 0.06, 40, "pad"); A.tone(0, E.midi(45), 0.04, 40, "pad")
    deb = np.zeros((0, 6)); debc = np.zeros((0, 3))
    finale = None; end_t = None; forced = False; last_tick = -1.0; t_cap = 36.0; peak_balls = 1
    gmap = {g_["shape"]: g_ for g_ in gates}
    stars = rng.random((90, 3))
    f = 0; frames_out = 0
    while True:
        t = f / FPS
        if end_t is not None and t >= end_t: break
        if t >= t_cap: break
        if PREV and t >= PREV: break
        for q in range(sub):
            ts = t + q * dt
            sp.step(dt)
            # tiles
            if broke:
                nb = 0
                order = sorted(broke, key=lambda s_: ix_of.get(s_, (0, 0)))   # fixed order: same run with or without drawing
                for s in order:                     # a hit cracks the neighbours too (chunky tunnels)
                    if s in ix_of and finale is None:
                        kx, ky = ix_of[s]
                        for dx_, dy_ in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
                            nb_s = grid_ix.get((kx + dx_, ky + dy_))
                            if nb_s is not None and nb_s in tiles and rng.random() < chunk: broke.add(nb_s)
                for s in sorted(broke, key=lambda s_: ix_of.get(s_, (0, 0))):
                    if s in tiles:
                        x, y, col, band = tiles.pop(s); sp.remove(s); nb += 1
                        if not dry:
                            k = 3; d_ = np.c_[np.full(k, x), np.full(k, y), rngd.normal(0, 90, k), rngd.normal(-60, 90, k), np.full(k, 1.0), rngd.uniform(2, 4, k)]
                            deb = np.r_[deb, d_]; debc = np.r_[debc, np.tile(col, (k, 1))]
                broke.clear()
                if nb and ts - last_tick > 0.018:
                    A.tone(ts, float(rng.uniform(2200, 4200)), min(0.22, 0.06 + 0.015 * nb), 0.06, "chime"); last_tick = ts
            # gates
            for b, gs in gate_hits:
                if b not in balls: continue
                gd = gmap[gs]; info = balls[b]
                if id(gs) in info["used"]: continue
                info["used"].add(id(gs)); info["col"] = CG_GATE.get(gd["m"], WHITE)
                if ts - gd["flash"] > 0.08: A.tone(ts, 0, 0.12, 0.08, "pop"); A.note(ts, 64 + 3 * gd["m"] % 24, 0.12, 0.25, "pluck")
                gd["flash"] = ts
                vx, vy = b.velocity
                for _ in range(gd["m"] - 1):
                    a = rng.uniform(-0.8, 0.8); ca, sa = math.cos(a), math.sin(a)
                    add_ball(b.position[0], b.position[1], vx * ca - vy * sa, vx * sa + vy * ca, info["col"], info["used"])
            gate_hits.clear()
            if finale is None and ts > force_at + 3.5: core_hit.append(1)
            if core_hit and finale is None and ts >= min_core:
                finale = ts; A.chord(ts, 60, 0.35); A.tone(ts, 0, 0.45, 1.4, "crash"); A.tone(ts, 0, 0.4, 0.4, "thud")
                for q2, n_ in enumerate([0, 4, 7, 12, 16, 19, 24]): A.note(ts + 0.12 + q2 * 0.07, 72 + n_, 0.16, 0.6, "chime")
                for k in range(maxb):
                    a = rng.uniform(0, TAU); sp_ = rng.uniform(500, 1100)
                    add_ball(cx, cy, sp_ * math.cos(a), sp_ * math.sin(a), (255, 214, 60), [id(g_["shape"]) for g_ in gates])
                end_t = ts + 4.6
            core_hit.clear()
            # speed keeping + drains
            dead = []
            for b in balls:
                vx, vy = b.velocity; s_ = math.hypot(vx, vy)
                if q == 0 and f % 12 == 0:                    # tiny random kick so no ball gets stuck in a ping-pong orbit
                    a = float(rng.uniform(-0.75, 0.75)); ca, sa = math.cos(a), math.sin(a); vx, vy = vx * ca - vy * sa, vx * sa + vy * ca; b.velocity = (vx, vy)
                if s_ < vmin: k = vmin / max(s_, 1e-3); b.velocity = (vx * k, vy * k)
                elif s_ > 1300: k = 1300 / s_; b.velocity = (vx * k, vy * k)
                if b.position[1] > H + 40 or b.position[0] < -60 or b.position[0] > W + 60: dead.append(b)
                if forced and finale is None:
                    dx, dy = cx - b.position[0], cy - b.position[1]; d = math.hypot(dx, dy) + 1
                    b.velocity = (b.velocity[0] + dx / d * 1400 * dt, b.velocity[1] + dy / d * 1400 * dt)
            for b in dead: sp.remove(b, balls[b]["s"]); del balls[b]
            if not balls and finale is None:
                add_ball(cx + rng.uniform(-120, 120), cy - _cg_r(-math.pi / 2, rings[0], p) + 40, rng.uniform(-200, 200), 50, WHITE, [])
            if finale is not None and ts - finale > 1.6 and tiles:       # shock wave wipes the rest
                rad = (ts - finale - 1.6) * 520
                gone = [s for s, (x, y, _, _) in tiles.items() if math.hypot(x - cx, y - cy) < rad]
                for s in gone: broke.add(s)
        if not forced and finale is None and t > force_at:
            forced = True
            A.tone(t, 0, 0.2, 0.5, "whoosh")
        peak_balls = max(peak_balls, len(balls))
        if not dry and len(deb):
            deb[:, 0] += deb[:, 2] / FPS; deb[:, 1] += deb[:, 3] / FPS; deb[:, 3] += 380 / FPS; deb[:, 4] -= 0.6 / FPS
            keep = (deb[:, 4] > 0) & (deb[:, 1] < H + 10); deb = deb[keep]; debc = debc[keep]
        f += 1
        if dry: V.write(None); continue
        c = fr.c; fr.clear((14, 12, 34), (8, 8, 20))
        for sx, sy, sb in stars: c.drawCircle(float(sx * W), float(sy * H), 1.2 + sb, fill_paint((200, 210, 255), int(60 + 80 * sb)))
        c.drawCircle(cx, cy, rings[0] * 1.05, fill_paint((60, 70, 200), 40, blur=60))
        # tiles
        for s, (x, y, col, band) in tiles.items():
            c.drawRect(skia.Rect(x - th_ / 2, y - th_ / 2, x + th_ / 2, y + th_ / 2), fill_paint(col, 230))
            c.drawLine(x - th_ / 2, y - th_ / 2 + 1, x + th_ / 2, y - th_ / 2 + 1, stroke_paint(mix(col, (255, 255, 255), 0.5), 2, 200))
        # walls
        for s, wi in wall_segs:
            a, b = s.a, s.b
            c.drawLine(a[0], a[1], b[0], b[1], stroke_paint((210, 220, 255), 7, 60, blur=4)); c.drawLine(a[0], a[1], b[0], b[1], stroke_paint(WHITE, 3))
        # core
        pulse = 1 + 0.08 * math.sin(t * 6)
        star = skia.Path()
        for k in range(24):
            rr = core * (0.95 if k % 2 == 0 else 0.62) * pulse; a = k * math.pi / 12 + t * 0.6
            (star.moveTo if k == 0 else star.lineTo)(cx + rr * math.cos(a), cy + rr * math.sin(a))
        star.close(); c.drawPath(star, fill_paint((255, 200, 40), 120, blur=14)); c.drawPath(star, fill_paint((255, 206, 50)))
        draw_text(c, "x1000", cx, cy + 12, 30, (90, 40, 0), stroke=0, shadow=False)
        # gates
        for gd in gates:
            col = CG_GATE.get(gd["m"], WHITE); fl = max(0.0, 1 - (t - gd["flash"]) / 0.3)
            c.drawCircle(gd["x"], gd["y"], 22 + 6 * fl, fill_paint((14, 12, 34), 230)); c.drawCircle(gd["x"], gd["y"], 22 + 6 * fl, stroke_paint(col, 4))
            if fl > 0: c.drawCircle(gd["x"], gd["y"], 30 + 10 * fl, fill_paint(col, int(120 * fl), blur=10))
            draw_text(c, f"x{gd['m']}", gd["x"], gd["y"] + 8, 22, col, stroke=0, shadow=False)
        # debris
        for (x, y, _, _, life, sz), col in zip(deb, debc):
            c.drawRect(skia.Rect(x - sz / 2, y - sz / 2, x + sz / 2, y + sz / 2), fill_paint(tuple(int(v) for v in col), int(255 * min(1, life * 1.5))))
        # balls
        for b, info in balls.items():
            x, y = b.position; col = info["col"]
            c.drawCircle(x, y, 13, fill_paint(col, 70, blur=5)); c.drawCircle(x, y, 9, fill_paint(col)); c.drawCircle(x - 2, y - 2, 2.5, fill_paint((255, 255, 255), 200))
        if finale is not None:
            k = max(0.0, 1 - (t - finale) / 0.9)
            if k > 0: c.drawRect(skia.Rect(0, 0, W, H), fill_paint((255, 240, 200), int(200 * k)))
            s_ = 1 + 0.4 * max(0.0, 1 - (t - finale) / 0.25)
            c.save(); c.translate(cx, cy - 10); c.scale(s_, s_); draw_text(c, "x1000!", 0, 0, 120, (255, 214, 40), stroke=12); c.restore()
        if text:
            draw_text(c, f"1 BALL VS {NT:,} CRYSTAL BLOCKS", W / 2, 150, 50, WHITE, stroke=7)
            draw_text(c, l2, W / 2, 214, 56, (255, 196, 40), stroke=7)
            left = round(100 * len(tiles) / NT)
            draw_text(c, f"BALLS: {len(balls):,}      CRYSTAL LEFT: {left}%", W / 2, 268, 34, WHITE, stroke=5)
        V.write(fr)
    return V.close(A)


TEMPLATES = {"crystal_gates": {"fn": crystal_gates, "fit": None, "inspo": "in-20261205-mvxk", "engine": "engine2",
                               "desc": "Night arena: rounded-diamond rings of glowing crystal tiles split by white walls; 1 ball smashes tiles into glitter, wall gaps hold x2/x3/x4/x5 gates that split balls, bottom drain loses them; reaching the x1000 star bursts a thousand balls and wipes the crystal. HUD BALLS / CRYSTAL LEFT %. Glassy ticks, gate pops, x1000 chord.",
                               "knobs": ["rings (radii)", "core", "p (squircle shape)", "tile", "mults (gate values per wall)", "g", "vmin", "force_at", "maxb", "l2"],
                               "title": "1 ball vs 1,000 crystal blocks 💎 can it reach the x1000? #shorts #satisfying"}}
