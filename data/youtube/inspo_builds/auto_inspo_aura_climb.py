from auto_bounce2 import *
"""Inspo in-20261213-4wnw (Bounce Theory): 'CAN IT REACH +INFINITY AURA?' (built 2026-12-13 from the real reel).

Look (matched to the reel): pure black background, white "CAN IT REACH" + yellow "+∞ AURA?" on top, small attempt / best pills,
a tall dark shaft with rainbow sawtooth comb walls and a stack of tier panels (NPC, MID, LOCKED IN ... SKIBIDI BOSS) that light up
when the ball passes them, an orange launch ramp at the bottom-left with a power % that charges before every shot, a glowing ball
that is fired up the shaft and bounces off the teeth (real pymunk physics), "NEW BEST: <tier>!" pops, a "GUESS: WHICH ATTEMPT
MAKES IT?" tease and a final shot that passes the top with confetti, then a result card (attempts, best before it, "DID YOU GUESS n?").

Sound: rising charge ticks, whoosh + thump on launch, a tick on every tooth hit (pitch climbs with height), a soft chime as each tier
is passed, a 3-note chime on a new best, low boing on a flop, crash + sparkle + chord on the final success.

aura_climb(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 28 s).
Knobs: attempts (8-14), g (gravity), tiers (names, low to high), l1/l2 title, near (how close the best fail gets, 0.9-0.99).
"""
import functools
from auto_inspo_sfx import _put, _whoosh, _tick, _thump, _bell, _sparkle, _chime, _click, _pop

TIERS = ["NPC", "MID", "LOCKED IN", "COOKED", "SIGMA", "AURA FARMER", "GOATED", "RIZZ GOD", "SKIBIDI BOSS"]
TCOL = [(255, 100, 100), (110, 235, 120), (90, 200, 255), (255, 205, 90), (190, 140, 255), (60, 240, 210), (255, 160, 60), (255, 100, 200), (255, 232, 70)]
TIER_H = 330.0; WALL_L, WALL_R = 60.0, 1020.0; BR = 20.0; PITCH = 46.0; DEPTH = 30.0; WY0 = 300.0


def _ease(u): u = min(1.0, max(0.0, u)); return u * u * (3 - 2 * u)
def _rr(c, x0, y0, x1, y1, r, col, a=255):
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x0, y0, x1, y1), r, r), fill_paint(col, a))


def _ramp(u): return 50 + 250 * u, 22 + 228 * (u ** 2.2)


def _fly(v0, vx0, g, htop, x0, y0):
    sp = pymunk.Space(); sp.gravity = (0, -g); sp.iterations = 20
    n = int((htop + 700 - WY0) / PITCH) + 2
    for side in (0, 1):
        pts = []
        for k in range(n):
            y = WY0 + k * PITCH
            if side == 0: pts += [(WALL_L, y), (WALL_L + DEPTH, y + PITCH / 2)]
            else: pts += [(WALL_R, y), (WALL_R - DEPTH, y + PITCH / 2)]
        for a, b in zip(pts[:-1], pts[1:]):
            s = pymunk.Segment(sp.static_body, a, b, 1.0); s.elasticity = 0.82; s.friction = 0.1; sp.add(s)
    body = pymunk.Body(1, pymunk.moment_for_circle(1, 0, BR)); body.position = (x0, y0); body.velocity = (vx0, v0)
    sh = pymunk.Circle(body, BR); sh.elasticity = 0.85; sh.friction = 0.1; sp.add(body, sh)
    traj = []; hits = []; peak = y0; t = 0.0; dt = 1 / 240.0; tpk = 0.0; pv = body.velocity
    step = 0
    while t < 14.0:
        sp.step(dt); t += dt; step += 1
        v = body.velocity; dv = math.hypot(v.x - pv.x, v.y - pv.y)
        if dv > 260 and body.position.y > WY0 - 20: hits.append((t, float(abs(v.x - pv.x) + 1), body.position.y))
        pv = v
        if body.position.y > peak: peak = body.position.y; tpk = t
        if step % 4 == 0: traj.append((body.position.x, body.position.y))
        if t > tpk + 0.34 and v.y < 0: break
        if body.position.y > htop + 600: break
    return traj, hits, peak


def _plan(seed, N, g, near):
    rng = np.random.default_rng(seed)
    htop = TIER_H * (len(TIERS) + 0.4) + 260.0
    base = np.linspace(0.14, 0.9, N - 1) + rng.uniform(-0.12, 0.10, N - 1)
    base = np.clip(base, 0.07, 0.93); base[-1] = near if N > 2 else near
    base[rng.integers(0, max(1, N // 3))] = 0.07 + 0.1 * rng.random()       # an early flop
    tg = list(base) + [1.14]
    out = []
    for k, f in enumerate(tg):
        v0 = math.sqrt(2 * g * f * htop) * 1.04; x0, y0 = _ramp(min(1.0, f))
        xt = 540 + rng.uniform(-260, 260); vx0 = float(np.clip((xt - x0) / 0.22, -900, 900))
        for it in range(5):
            traj, hits, peak = _fly(v0, vx0, g, htop, x0, y0)
            want = f * htop
            if k == len(tg) - 1:
                if peak >= htop + 60: break
                v0 *= 1.08
            else:
                if abs(peak - want) < 0.035 * htop: break
                v0 *= math.sqrt(max(0.3, min(2.0, want / max(peak, 80.0))))
        out.append(dict(traj=traj, hits=hits, peak=peak, frac=min(1.0, peak / htop), x0=x0, y0=y0, win=(k == len(tg) - 1)))
    return out, htop


def _tier(peak): return int(np.clip((peak - TIER_H * 0.55) // TIER_H, 0, len(TIERS) - 1)) if peak > TIER_H * 0.55 else -1


def aura_climb(path, seed=1, text=True, dry=False, attempts=11, g=1500.0, near=0.965, l1="CAN IT REACH", l2="+∞ AURA?"):
    rng = np.random.default_rng(seed + 100)
    N = int(min(14, max(8, attempts))); P, htop = _plan(seed, N, g, near)
    TC, HOLD = 0.60, 0.60
    sched = []; t = 0.0; best = -1; best_frac = 0.0
    for k, p in enumerate(P):
        tf = len(p["traj"]) / 60.0 + (0.5 if p["win"] else 0.0)
        p.update(t0=t, tc=TC, tf=tf, hold=HOLD + (0.3 if p["win"] else 0.0)); tr = _tier(p["peak"]); p["tier"] = tr
        p["newbest"] = (not p["win"]) and tr > best;
        if p["newbest"]: best = tr
        if not p["win"]: best_frac = max(best_frac, p["frac"])
        p["best_after"] = best
        t += TC + tf + p["hold"]
    t_card = t; total = t + 3.6
    A = Audio(); V = Writer(path, dry); fr = Frame()
    A.tone(0, E.midi(38), 0.12, total, "pad"); A.tone(0, E.midi(45), 0.06, total, "pad")
    pent = [0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24]
    for k, p in enumerate(P):
        t0 = p["t0"]; fl = t0 + TC
        for j in range(8): _put(A, t0 + 0.05 + j * 0.065, _tick(700 + 150 * j * (0.4 + p["frac"]), 0.05), 0.16)
        _put(A, fl, _whoosh(0.6, 500, 2600, 0.4, seed=k), 0.38); _put(A, fl, _thump(80, 0.3), 0.5)
        for (th, sp_, hy) in p["hits"]:
            _put(A, fl + th, _tick(1100 + 55 * (hy / 100.0) % 1500, 0.06), 0.28)
        for ti in range(0, p["tier"] + 1 if not p["win"] else len(TIERS)):
            yc = TIER_H * (ti + 0.55) + 90
            for q, (x, y) in enumerate(p["traj"]):
                if y >= yc: A.note(fl + q / 60.0, 64 + pent[ti], 0.07, 0.5, "chime"); break
        tp = fl + len(p["traj"]) / 60.0
        if p["win"]:
            A.tone(tp - 0.1, 90, 0.7, 0.9, "crash"); _put(A, tp - 0.1, _bell(1318.5, 3.0, 1.0), 0.32); _put(A, tp - 0.1, _sparkle(1.6, 2800, seed=5), 0.4)
            _chime(A, tp - 0.1, root=74, v=0.22); _chime(A, tp + 0.5, root=79, v=0.16)
        elif p["newbest"]:
            for q, m in enumerate((72, 76, 79)): A.note(tp + q * 0.07, m + 2 * p["tier"] % 7, 0.2, 0.7, "chime")
        else:
            A.tone(tp, 160, 0.18, 0.35, "boing")
    _put(A, t_card, _bell(1046.5, 2.0, 0.8), 0.2)
    if PREV: total = min(total, PREV)
    seen_max = 0.0; cr = np.random.default_rng(7)
    hue_att = lambda k: (0.55 + 0.11 * k) % 1.0
    for f in range(int(total * FPS)):
        t = f / FPS
        if dry: V.write(None); continue
        k = max(i for i, p in enumerate(P) if t >= p["t0"]) if t < t_card else N
        fr.clear((6, 6, 12), (0, 0, 0)); c = fr.c
        if text:
            draw_text(c, l1, W / 2, 148, 62, WHITE, stroke=0, shadow=False); draw_text(c, l2, W / 2, 238, 84, YELLOW, stroke=0, shadow=False)
        if k >= N:
            # result card
            u = _ease((t - t_card) / 0.4); p = P[-1]
            c.save(); c.translate(W / 2, 760); c.scale(0.9 + 0.1 * u, 0.9 + 0.1 * u); c.translate(-W / 2, -760)
            _rr(c, 150, 480, 930, 1040, 40, (18, 20, 28), int(250 * u)); c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(150, 480, 930, 1040), 40, 40), stroke_paint((120, 100, 40), 3, int(200 * u)))
            draw_text(c, "+∞ AURA AFTER", W / 2, 600, 52, (255, 214, 70), stroke=0, shadow=False, a=int(255 * u))
            draw_text(c, f"{N} ATTEMPTS", W / 2, 740, 120, WHITE, stroke=0, shadow=False, a=int(255 * u), maxw=700)
            draw_text(c, f"BEST BEFORE IT: {int(best_frac * 100)}%", W / 2, 850, 48, GREY, stroke=0, shadow=False, a=int(255 * u))
            _rr(c, 270, 920, 810, 1000, 26, (30, 40, 60), int(240 * u)); draw_text(c, f"DID YOU GUESS {N}?", W / 2, 976, 46, (110, 220, 255), stroke=0, shadow=False, a=int(255 * u))
            c.restore()
            V.write(fr); continue
        p = P[k]; tau = t - p["t0"]; col = hsv(hue_att(k), 0.7, 1.0)
        # pills
        draw_text(c, f"ATTEMPT {k + 1}", 70, 330, 34, col, stroke=0, align="left", shadow=False)
        bt = "BEST: " + (TIERS[P[k - 1]["best_after"]] if k > 0 and P[k - 1]["best_after"] >= 0 else "—") if tau < TC + len(p["traj"]) / 60.0 else "BEST: " + (TIERS[p["best_after"]] if p["best_after"] >= 0 else "—")
        wv = E._font(34).measureText(bt); draw_text(c, bt, 1010 - wv, 330, 34, (255, 214, 70), stroke=0, align="left", shadow=False)
        if k < 2: draw_text(c, "GUESS: WHICH ATTEMPT MAKES IT?", W / 2, 380, 30, (110, 220, 255), stroke=0, shadow=False)
        # ball state
        if tau < TC:
            prog = _ease(tau / TC); u = min(1.0, p["frac"]) * prog; bx, by = _ramp(u); cam = 0.0; pct = int(round(p["frac"] * 100 * prog)); flying = False; pos_i = 0
        else:
            q = (tau - TC) * 60.0; pos_i = int(min(len(p["traj"]) - 1, q)); bx, by = p["traj"][pos_i]; flying = True; pct = int(round(p["frac"] * 100))
            cam = max(0.0, by - 520.0)
            if p["win"] and q >= len(p["traj"]): by = p["traj"][-1][1]
        seen = max(0.0, max((y for (_, y) in p["traj"][:pos_i + 1]), default=0)) if flying else 0.0
        S = lambda wx, wy: (wx, 1400 - (wy - cam))
        c.save(); c.clipRect(skia.Rect(0, 410, W, 1440))
        # tier panels
        for i, nm in enumerate(TIERS):
            yc = TIER_H * (i + 0.55) + 90; sx, sy = S(540, yc)
            if sy < 330 or sy > 1560: continue
            lit = seen >= yc - 30; cc = TCOL[i]
            _rr(c, 120, sy - 140, 960, sy + 140, 22, (20, 24, 32), 190 if lit else 120)
            if lit:
                c.drawOval(skia.Rect(540 - 330, sy - 120, 540 + 330, sy + 120), fill_paint(cc, 34, blur=60))
            draw_text(c, nm, 540, sy + 28, 84, cc if lit else (58, 64, 78), stroke=0, shadow=False, maxw=700, a=255 if lit else 255)
        # top ring
        rx, ry = S(540, htop + 150)
        if ry > 300 - 300:
            c.drawCircle(rx, ry, 240, skia.Paint(Shader=skia.GradientShader.MakeRadial((rx, ry), 260, [rgb((255, 214, 70), 90), rgb((255, 214, 70), 0)])))
            c.drawCircle(rx, ry, 170, stroke_paint((255, 214, 70), 8, 230))
            draw_text(c, "+∞ AURA", rx, ry + 24, 70, (255, 224, 110), stroke=0, shadow=False)
        # comb walls
        y_lo = cam - 80; y_hi = cam + 1200
        k0 = max(0, int((y_lo - WY0) // PITCH)); k1 = int((y_hi - WY0) // PITCH) + 1
        for kk in range(k0, k1 + 1):
            wy = WY0 + kk * PITCH; hc = hsv((wy / 900.0) % 1.0, 0.85, 1.0)
            for sd in (0, 1):
                x_v = WALL_L if sd == 0 else WALL_R; x_t = WALL_L + DEPTH if sd == 0 else WALL_R - DEPTH
                ax, ay = S(x_v, wy); bx2, by2 = S(x_t, wy + PITCH / 2); cx2, cy2 = S(x_v, wy + PITCH)
                c.drawPath(polyline([(ax, ay), (bx2, by2), (cx2, cy2)]), stroke_paint(hc, 5, 235))
                c.drawPath(polyline([(ax, ay), (bx2, by2), (cx2, cy2)]), stroke_paint(hc, 10, 40, blur=8))
        # floor + ramp
        fx, fy = S(0, 0); c.drawLine(0, fy, W, fy, stroke_paint((90, 90, 100), 3))
        fill_u = (min(1.0, p["frac"]) * (_ease(tau / TC) if tau < TC else 1.0))
        pts = [_ramp(u / 24.0) for u in range(25)]
        sp_ = [S(x, y) for x, y in pts]
        c.drawPath(polyline(sp_ + [(sp_[-1][0], fy), (sp_[0][0], fy)], True), fill_paint((120, 60, 20), 70))
        n_f = int(fill_u * 24)
        if n_f >= 1:
            fpts = [S(*_ramp(u / 24.0)) for u in range(n_f + 1)]
            c.drawPath(polyline(fpts + [(fpts[-1][0], fy), (fpts[0][0], fy)], True), fill_paint((255, 140, 30), 200))
        c.drawPath(polyline(sp_), stroke_paint((255, 170, 70), 6))
        if not flying or tau < TC + 0.25:
            px_, py_ = S(*_ramp(min(1.0, p["frac"]) if True else 0))
            draw_text(c, f"{pct}%", 190, fy - 60 - (0 if cam == 0 else 0), 56, (255, 190, 90), stroke=0, shadow=False) if cam < 200 else None
        # trail + ball
        if flying:
            for j in range(14, 0, -1):
                qi = max(0, pos_i - j * 2); tx_, ty_ = S(*p["traj"][qi])
                c.drawCircle(tx_, ty_, BR * (1 - j / 18.0), fill_paint(col, int(110 * (1 - j / 14.0))))
        sx_, sy_ = S(bx, by)
        draw_sprite(c, glow_dot(tuple(int(v) for v in col), 128, 190), sx_, sy_, BR * 3.2)
        draw_sprite(c, sphere(tuple(int(v) for v in col), 96, 0.9, 0.4), sx_, sy_, BR * 1.1)
        c.restore()
        # finale
        if p["win"] and flying:
            ft = tau - TC - len(p["traj"]) / 60.0 + 0.5
            if ft > 0:
                rg = np.random.default_rng(3)
                for j in range(120):
                    a = rg.uniform(0, TAU); v = rg.uniform(180, 800); ca = ft
                    px = 540 + math.cos(a) * v * ca; py = 760 + math.sin(a) * v * ca + 700 * ca * ca
                    c.drawCircle(px, py, 6, fill_paint(hsv(rg.uniform(0, 1), 0.8, 1.0), int(255 * max(0, 1 - ca / 1.3))))
                sc = 1 + 0.35 * math.exp(-ft * 8)
                c.save(); c.translate(540, 640); c.scale(sc, sc); draw_text(c, "IT MADE IT!", 0, 0, 100, (255, 224, 90), stroke=12); c.restore()
        elif flying and tau > TC + len(p["traj"]) / 60.0 - 0.15:
            ft = tau - (TC + len(p["traj"]) / 60.0 - 0.15); sc = 1 + 0.3 * math.exp(-ft * 9)
            if p["newbest"]:
                c.save(); c.translate(540, 560); c.scale(sc, sc)
                draw_text(c, f"NEW BEST: {TIERS[p['tier']]}!", 0, 0, 62, TCOL[p["tier"]], stroke=10, maxw=900); c.restore()
            elif p["tier"] < 0 or True:
                pass
        V.write(fr)
    return V.close(A)
