from auto_bounce2 import *
"""Inspo in-20261205-mco5 (Bounce Theory): 'Which box holds the most oranges?'

Dark studio, three identical glass boxes. A: just pour them in (live 3D pour, ~62% of the space). B: neat rows (simple
cubic, 52%). C: the grocer's stack (face-centred cubic layers + a little pyramid, 74%) wins: 'NEW BEST, N more than just
pouring'. Then the story: 1611 Kepler says nothing packs tighter, 1998 Hales proves it by computer, 2014 a computer checks
every step. End card: pi/sqrt(18) ~ 74.05%, the densest way to stack spheres, with A/B/C shares. Thuds for the pour, a
rising tick for each placed orange, chime on the new best, warm chord at the end.

orange_pack(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 31 s).
"""
from scipy.spatial import cKDTree


def _op_fcc(hw, hgt, pyramid=True):
    pts = []; dy = 2 * math.sqrt(2 / 3); shifts = [(0.0, 0.0), (1.0, 1 / math.sqrt(3)), (0.0, 2 / math.sqrt(3))]
    j = 0; y = 1.0; extra = 0
    while True:
        lim = hw - 1.0
        if y > hgt - 1.0:
            if not pyramid: break
            extra += 1; lim = hw - 1.0 - 1.05 * extra
            if lim < 0.4: break
        sx, sz = shifts[j % 3]; row = 0
        for zr in np.arange(-hw - 3, hw + 3, math.sqrt(3)):
            off = (row % 2) * 1.0
            for xr in np.arange(-hw - 3, hw + 3, 2.0):
                x = xr + off + sx; z = zr + sz
                if abs(x) <= lim + 1e-6 and abs(z) <= lim + 1e-6: pts.append((x, y, z))
            row += 1
        j += 1; y += dy
    return np.array(pts)


def orange_pack(path, seed=1, text=True, dry=False, hw=6.0, hgt=22.0, scene_secs=None, g=70.0, rate=120.0, fruit=(242, 128, 28),
                l1="Which box holds", l2="the most oranges?", sub="same box · same oranges · 3 ways in"):
    rng = np.random.default_rng(seed)
    sc = scene_secs or [3.0, 6.6, 5.6, 6.4, 4.6, 4.8]          # hook, A, B, C, history, end
    T0 = np.r_[0, np.cumsum(sc)]; total = float(T0[-1])
    if PREV: total = min(total, PREV)
    # B: simple cubic
    n_ = int(hw); xs = np.arange(-hw + 1, hw, 2.0)
    B = np.array([(x, y, z) for y in np.arange(1, hgt, 2.0) for z in xs for x in xs])
    C = _op_fcc(hw, hgt)
    goal_a = len(B) + 12 + int(rng.integers(0, 14))  # a random pour beats neat rows, just
    # A: live pour (position-based spheres in the box)
    PA = np.zeros((0, 3)); VA = np.zeros((0, 3)); pour_done = False; next_spawn = 0.0
    cap = int(0.78 * (2 * hw) ** 2 * hgt / 4.18879); inside = 0; spill = np.zeros(0, bool)  # safety cap; the pour stops once enough sit below the rim
    boxx = [-15.5, 0.0, 15.5]
    sprites = [sphere(tuple(int(min(255, v * k)) for v in fruit), 96, 0.55, 0.25) for k in (0.86, 0.93, 1.0, 1.05, 1.1)]
    var = rng.integers(0, len(sprites), 2000)
    A = Audio(); V = Writer(path, dry); fr = Frame(); nf = int(total * FPS)
    A.tone(0, E.midi(41), 0.05, total, "pad"); A.tone(0, E.midi(48), 0.035, total, "pad")
    # B / C drop schedules (layer by layer, speeding up)
    def sched(P, t0, dur):
        o = np.lexsort((P[:, 0], P[:, 2], P[:, 1])); u = (np.arange(len(P)) / len(P)) ** 0.85
        tt = np.empty(len(P)); tt[o] = t0 + 0.3 + u * (dur - 1.7); return tt
    tB = sched(B, T0[2], sc[2]); tC = sched(C, T0[3], sc[3])
    for tt_, base in ((tB, 60), (tC, 62)):
        ts_sorted = np.sort(tt_); last = -1
        for i, tt in enumerate(ts_sorted):
            if tt + 0.3 - last > 0.045: A.tone(tt + 0.3, 600 + 1400 * i / len(ts_sorted), 0.07, 0.03, "tick"); last = tt + 0.3
    a_count = [0]
    A.note(T0[3] + sc[3] - 1.2, 76, 0.2, 0.6, "chime"); A.note(T0[3] + sc[3] - 1.05, 81, 0.2, 0.8, "chime")
    for q, tt in enumerate([T0[4] + 0.3, T0[4] + 1.6, T0[4] + 2.9]): A.note(tt, [69, 72, 76][q], 0.16, 0.9, "pluck")
    A.chord(T0[5] + 0.3, 60, 0.28)
    def cam(t):
        far = (np.array([0.0, 40.0, -92.0]), np.array([0.0, 9.0, 0.0]), 1500.0)
        def near(bx): return (np.array([bx + 10.0, 30.0, -40.0]), np.array([bx, 10.5, 0.0]), 1480.0)
        top = (np.array([10.0, 36.0, -24.0]), np.array([boxx[2], 21.0, 0.0]), 1500.0)
        keys = [(T0[0], far), (T0[1] - 0.4, far), (T0[1] + 0.3, near(boxx[0])), (T0[2] - 0.3, near(boxx[0])), (T0[2] + 0.3, near(boxx[1])),
                (T0[3] - 0.3, near(boxx[1])), (T0[3] + 0.3, near(boxx[2])), (T0[4] - 0.2, near(boxx[2])), (T0[4] + 0.6, top), (T0[5] - 0.3, top), (T0[5] + 0.5, far), (999, far)]
        for (ta, ka), (tb, kb) in zip(keys[:-1], keys[1:]):
            if ta <= t <= tb:
                k = _op_ease((t - ta) / max(tb - ta, 1e-6)); return ka[0] + (kb[0] - ka[0]) * k, ka[1] + (kb[1] - ka[1]) * k, ka[2] + (kb[2] - ka[2]) * k
        return far
    last_thud = -1.0; best_a = 0
    for f in range(nf):
        t = f / FPS
        # ---- pour physics (scene A and after: A stays settled)
        if T0[1] + 0.2 <= t and not pour_done:
            for q in range(3):
                dt = 1 / (FPS * 3); ts = t + q * dt
                if ts >= next_spawn and t < T0[2] - 1.2 and len(PA) < cap and inside < goal_a:
                    k = 2
                    newp = np.c_[rng.uniform(-hw + 1.3, hw - 1.3, k), rng.uniform(hgt + 4, hgt + 9, k), rng.uniform(-hw + 1.3, hw - 1.3, k)]
                    PA = np.r_[PA, newp]; VA = np.r_[VA, np.c_[rng.normal(0, 1, k), np.full(k, -15.0), rng.normal(0, 1, k)]]; next_spawn = ts + k / rate
                if len(spill) < len(PA): spill = np.r_[spill, np.zeros(len(PA) - len(spill), bool)]
                if ts >= T0[2] - 1.15: spill |= PA[:, 1] > hgt - 0.3  # the heap over the rim rolls off the sides
                if spill.any():
                    sx = np.where(PA[spill, 0] >= 0, 1.0, -1.0); VA[spill, 0] += sx * 40 * dt
                VA[:, 1] -= g * dt; prev = PA.copy(); PA = PA + VA * dt
                for it in range(3):
                    pr = cKDTree(PA).query_pairs(2.0, output_type="ndarray")
                    if len(pr):
                        i, j = pr[:, 0], pr[:, 1]; d = PA[j] - PA[i]; dl = np.linalg.norm(d, axis=1); nrm = d / np.maximum(dl, 1e-6)[:, None]
                        corr = nrm * ((2.0 - dl) * 0.5)[:, None]; np.add.at(PA, i, -corr); np.add.at(PA, j, corr)
                    m = ~spill
                    PA[m, 1] = np.maximum(PA[m, 1], 1.0)
                    PA[m, 0] = np.clip(PA[m, 0], -hw + 1, hw - 1); PA[m, 2] = np.clip(PA[m, 2], -hw + 1, hw - 1)
                newv = (PA - prev) / dt
                hits = int(((VA[:, 1] < -12) & (newv[:, 1] > -3)).sum())
                if hits and ts - last_thud > 0.04: A.tone(ts, 0, min(0.18, 0.05 + 0.01 * hits), 0.08, "thud"); A.tone(ts, float(rng.uniform(300, 500)), 0.05, 0.04, "clack"); last_thud = ts
                VA = newv * 0.985
            gone = spill & ((PA[:, 1] < -12) | (np.abs(PA[:, 0]) > hw + 14))
            if gone.any(): PA = PA[~gone]; VA = VA[~gone]; spill = spill[~gone]
            inside = int(((PA[:, 1] < hgt - 0.6) & ~spill).sum()); best_a = max(best_a, inside)
            if t > T0[2] - 0.4:
                keep = (PA[:, 1] < hgt - 0.6) & ~spill; PA = PA[keep]; spill = spill[keep]; VA = VA[keep]; pour_done = True; best_a = len(PA)
        if dry: V.write(None); continue
        C_, T_, Fz = cam(t); fwd = T_ - C_; fwd /= np.linalg.norm(fwd); rt = np.cross([0, 1, 0], fwd); rt /= np.linalg.norm(rt); up = np.cross(fwd, rt)
        def proj(P):
            P = np.atleast_2d(P); d = P - C_; z = d @ fwd
            return W / 2 + Fz * (d @ rt) / z, 930 - Fz * (d @ up) / z, z
        c = fr.c; fr.clear((44, 46, 48), (16, 16, 18))
        c.drawRect(skia.Rect(0, 900, W, H), fill_paint((30, 31, 33), 200, blur=30))
        # what is in each box right now
        nB = int((tB <= t - 0.3).sum()); nC = int((tC <= t - 0.3).sum())
        content = []
        if len(PA): content.append((boxx[0], PA, None))
        showB = t >= T0[2] or t < T0[1]; showC = t >= T0[3] or t < T0[1]
        def drop(P, tt):
            k = np.clip((t - tt) / 0.3, 0, 1); vis = k > 0
            y = P[:, 1] + (1 - _op_bounce(k)) * 14
            return np.c_[P[:, 0], y, P[:, 2]][vis]
        if t < T0[1]:
            Ahook = _op_hook_a(hw, hgt, rng_seed=seed)
            content = [(boxx[0], Ahook, None), (boxx[1], B, None), (boxx[2], C, None)]
        else:
            if showB: content.append((boxx[1], drop(B, tB) if t < T0[3] else B, None))
            if showC: content.append((boxx[2], drop(C, tC) if t < T0[4] else C, None))
        for bx in boxx: _op_box(c, proj, bx, hw, hgt, back=True)
        allp = []
        for bx, P, _ in content:
            if len(P): allp.append(P + (bx, 0, 0))
        if allp:
            Pall = np.vstack(allp); X, Y, Z = proj(Pall); order = np.argsort(-Z); shrink = np.ones(len(Pall))
            if not pour_done and len(PA) and T0[2] - 0.7 < t:  # level off the heap: balls over the rim melt away
                shrink[:len(PA)] = np.where(PA[:, 1] > hgt - 0.6, max(0.0, (T0[2] - 0.4 - t) / 0.3), 1.0)
            for i in order:
                if Z[i] < 1: continue
                rr = Fz * 1.0 / Z[i] * shrink[i]
                if rr < 0.5: continue
                draw_sprite(c, sprites[var[i % len(var)]], float(X[i]), float(Y[i]), rr * 1.02)
        for bx in boxx: _op_box(c, proj, bx, hw, hgt, back=False)
        if text:
            sc_i = int(np.searchsorted(T0, t, side="right") - 1); u = t - T0[sc_i]
            if sc_i == 0:
                draw_text(c, l1, W / 2, 190, 72, WHITE, stroke=0); draw_text(c, l2, W / 2, 272, 72, WHITE, stroke=0)
                draw_text(c, sub, W / 2, 330, 32, (190, 190, 196), stroke=0, shadow=False)
            if sc_i in (0, 5):
                for bx, lab in zip(boxx, "ABC"):
                    X, Y, _ = proj(np.array([bx, -3.2, -hw])); draw_text(c, lab, float(X[0]), float(Y[0]) + 40, 56, WHITE, stroke=0)
            if sc_i == 1:
                n = int(((PA[:, 1] < hgt - 0.6) & ~spill[:len(PA)]).sum()) if len(PA) else 0
                _op_head(c, "A · JUST POUR THEM IN", n, None)
                if u > sc[1] - 0.9: _op_pill(c, f"the score to beat: {n}", 1330)
            if sc_i == 2:
                col = (240, 80, 80) if nB >= len(B) and nB < best_a else WHITE
                _op_head(c, "B · NEAT ROWS", nB, f"BEST {best_a}", col)
            if sc_i == 3:
                newbest = nC > best_a
                _op_head(c, "C · THE GROCER'S STACK", nC, "NEW BEST" if newbest else f"BEST {best_a}", (255, 196, 60) if newbest else WHITE)
                if u > sc[3] - 1.3: _op_pill(c, f"{len(C) - best_a} more than just pouring", 1330, (255, 196, 60))
            if sc_i == 4:
                lines = [("1611", "Kepler: nothing packs tighter"), ("1998", "Thomas Hales proves it, by computer"), ("2014", "a computer checks every step")]
                for q, (yr, txt) in enumerate(lines):
                    a_ = int(255 * min(1.0, max(0.0, (u - 0.3 - 1.3 * q) / 0.4)))
                    if a_ > 0:
                        draw_text(c, yr, 120, 190 + q * 62, 40, (255, 196, 60), stroke=0, shadow=True, align="left", a=a_)
                        draw_text(c, txt, 250, 190 + q * 62, 36, WHITE, stroke=0, shadow=True, align="left", a=a_)
            if sc_i == 5:
                draw_text(c, "π/√18 ≈ 74.05%", W / 2, 200, 76, WHITE, stroke=0)
                draw_text(c, "the densest way to stack spheres", W / 2, 258, 36, (200, 200, 206), stroke=0, shadow=False)
                for bx, pct, n, col in zip(boxx, ("~62%", "52%", "74%"), (best_a, len(B), len(C)), (WHITE, WHITE, (255, 196, 60))):
                    X, Y, _ = proj(np.array([bx, -3.2, -hw]))
                    draw_text(c, pct, float(X[0]), float(Y[0]) + 120, 60, col, stroke=0)
                    draw_text(c, f"{n} oranges", float(X[0]), float(Y[0]) + 160, 26, (190, 190, 196), stroke=0, shadow=False)
                draw_text(c, "share of the space filled, away from the walls", W / 2, 1440, 26, (150, 150, 156), stroke=0, shadow=False)
        V.write(fr)
    return V.close(A)


_OP_HOOK = {}


def _op_hook_a(hw, hgt, rng_seed=1):
    """A loose random-looking fill for the opening card (no physics needed: jittered lattice, ~62% look)."""
    if rng_seed in _OP_HOOK: return _OP_HOOK[rng_seed]
    r = np.random.default_rng(rng_seed + 7); pts = []
    for y in np.arange(1.0, hgt - 0.8, 1.86):
        for z in np.arange(-hw + 1.1, hw - 0.9, 2.15):
            for x in np.arange(-hw + 1.1, hw - 0.9, 2.15):
                pts.append((x + r.uniform(-0.15, 0.15), y + r.uniform(-0.1, 0.1), z + r.uniform(-0.15, 0.15)))
    _OP_HOOK[rng_seed] = np.array(pts); return _OP_HOOK[rng_seed]


def _op_ease(x):
    x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)


def _op_bounce(k):
    return np.where(k < 0.8, (k / 0.8) ** 2, 1 - 0.12 * np.sin((k - 0.8) / 0.2 * math.pi))


def _op_box(c, proj, bx, hw, hgt, back):
    v = np.array([[bx + sx * hw, y, sz * hw] for y in (0, hgt) for sz in (-1, 1) for sx in (-1, 1)])
    X, Y, Z = proj(v)
    faces = {"front": [0, 1, 5, 4], "back": [2, 3, 7, 6], "left": [0, 2, 6, 4], "right": [1, 3, 7, 5], "bottom": [0, 1, 3, 2]}
    for name, idx in faces.items():
        is_back = name in ("back", "bottom") or (name == "left" and X[0] > X[2]) or (name == "right" and X[1] < X[3])
        if is_back != back: continue
        p = skia.Path(); p.addPoly([skia.Point(float(X[i]), float(Y[i])) for i in idx], True)
        c.drawPath(p, fill_paint((200, 210, 220), 14 if back else 22))
        c.drawPath(p, stroke_paint((220, 228, 236), 2, 70 if back else 140))
        if not back and name == "front":
            x0, y0 = float(X[4]), float(Y[4]); x1, y1 = float(X[0]), float(Y[0])
            c.drawLine(x0 + 30, y0 + 20, x1 + 90, y1 - 120, stroke_paint((255, 255, 255), 10, 18, blur=4))


def _op_head(c, label, n, best, col=WHITE):
    draw_text(c, label, W / 2, 150, 32, (225, 225, 230), stroke=0, shadow=True)
    draw_text(c, f"{n}", W / 2, 250, 100, col, stroke=0, shadow=True)
    if best: draw_text(c, best, W / 2 + 40 + E._font(100).measureText(f"{n}") / 2, 236, 24, (255, 196, 60) if best == "NEW BEST" else (170, 170, 176), stroke=0, shadow=False, align="left")


def _op_pill(c, msg, y, col=WHITE):
    fw = E._font(32).measureText(msg) + 60
    c.drawRoundRect(skia.Rect(W / 2 - fw / 2, y - 38, W / 2 + fw / 2, y + 16), 27, 27, fill_paint((20, 20, 22), 210))
    draw_text(c, msg, W / 2, y, 32, col, stroke=0, shadow=False)


TEMPLATES = {"orange_pack": {"fn": orange_pack, "fit": None, "inspo": "in-20261205-mco5", "engine": "engine2",
                             "desc": "Dark studio, 3 identical glass boxes (own 3D). A: live pour (~62%), B: neat rows (52%), C: grocer's stack FCC + pyramid (74%) wins with NEW BEST / N more than pouring. Then 1611 Kepler, 1998 Hales, 2014 verified; end card pi/sqrt18 = 74.05% with A/B/C shares. Pour thuds, rising ticks, chime, chord.",
                             "knobs": ["hw (box half width)", "hgt (box height)", "scene_secs", "g", "rate (pour speed)", "fruit (rgb: oranges/limes/...)", "l1", "l2", "sub"],
                             "title": "Which box holds the most oranges? 🍊 #shorts #math"}}
