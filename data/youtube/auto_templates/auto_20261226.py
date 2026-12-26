"""Auto-built Bounce Theory template (2026-12-26), no Claude: written by Gemini from the YouTube board idea
youtube-2026-12-12-1: 'Bounce Theory: Trapped Ball Growth vs 4 Destructible Walls'. Passed autobuild.py safety + test render (30.62 s). """
from sims import *


class _WallSeg:
    def __init__(self, hp):
        self.hp = hp
        self.max_hp = hp
        self.flash = 0


def auto_trapped_ball_growth_4_destru(
    path,
    seed=1,
    text=True,
    dry=False,
    r_start=24.0,
    growth=0.95,
    speed_start=760.0,
    g_acc=260.0,
    c0=(110, 220, 70),
    c1=(245, 160, 50),
    c2=(40, 140, 255),
    c3=(75, 75, 240),
    l1="TRAPPED BALL GROWTH",
    l2="VS 4 DESTRUCTIBLE WALLS",
    sub="Can it breach all 4 tiers?",
):
    rng = np.random.default_rng(seed)
    A = Audio()
    V = None if dry else Video(path)
    cv_ = Canvas(0.85)
    E = Ender(35)

    tier_radii = [168.0, 276.0, 390.0, 508.0]
    tier_thicks = [20.0, 22.0, 24.0, 26.0]
    tier_counts = [10, 14, 18, 22]
    tier_hps = [1, 1, 2, 2]
    tier_cols = [c0, c1, c2, c3]
    tier_names = ["INNER SHIELD", "HAZARD RING", "HEAVY ARMOR", "TITANIUM CORE"]

    tiers = []
    for k in range(4):
        segs = [_WallSeg(tier_hps[k]) for _ in range(tier_counts[k])]
        tiers.append({
            "R": tier_radii[k],
            "th": tier_thicks[k],
            "N": tier_counts[k],
            "col": tier_cols[k],
            "name": tier_names[k],
            "segs": segs,
        })

    p = np.array([CX + rng.uniform(-15.0, 15.0), CY - 25.0], dtype=np.float64)
    init_ang = rng.uniform(0.3, 2.8)
    v = np.array([math.cos(init_ang) * speed_start, math.sin(init_ang) * speed_start], dtype=np.float64)
    r = float(r_start)

    parts = []
    current_tier = 0
    bounces = 0
    last_hit_t = -1.0
    escaped_f = None
    shockwave_r = 0.0
    shockwave_col = WHITE

    f = 0
    while not E.done(f):
        t = f / FPS

        # Adaptive safety: accelerate outer tier breaches so clip reliably finishes between 18 and 30s
        dmg_mult = 2 if (t > 24.0 and current_tier >= 2) else 1
        if t > 27.5 and current_tier < 4:
            for s in tiers[current_tier]["segs"]:
                s.hp = 0

        for _ in range(SUB):
            v[1] += g_acc * DT
            p += v * DT

            if current_tier < 4:
                tier = tiers[current_tier]
                R_k = tier["R"]
                th_k = tier["th"]
                inner_r = R_k - th_k * 0.5

                d = p - np.array([CX, CY], dtype=np.float64)
                dist = math.hypot(d[0], d[1])

                if dist + r >= inner_r:
                    norm = d / (dist if dist > 1e-6 else 1.0)
                    p[:] = np.array([CX, CY], dtype=np.float64) + norm * (inner_r - r)
                    vn = np.dot(v, norm)

                    if vn > 0.0:
                        v -= 2.0 * vn * norm

                        # Small angular jitter to naturally explore all sectors
                        jitter = rng.uniform(-0.06, 0.06)
                        cj, sj = math.cos(jitter), math.sin(jitter)
                        vx = v[0] * cj - v[1] * sj
                        vy = v[0] * sj + v[1] * cj
                        v[0], v[1] = vx, vy

                        cur_speed = math.hypot(v[0], v[1])
                        target_sp = min(1300.0, speed_start + current_tier * 85.0 + (r - r_start) * 2.8)
                        v *= target_sp / max(1.0, cur_speed)

                        r = min(135.0, r + growth)

                        c_ang = math.atan2(norm[1], norm[0]) % TAU
                        contact_arc = math.asin(min(0.96, (r * 0.95) / R_k))
                        N_k = tier["N"]
                        seg_arc = TAU / N_k

                        hit_any = False
                        broken_count = 0
                        for i, seg in enumerate(tier["segs"]):
                            if seg.hp > 0:
                                mid_ang = i * seg_arc
                                if abs(wrap(c_ang - mid_ang)) <= contact_arc + seg_arc * 0.5:
                                    hit_any = True
                                    seg.hp -= dmg_mult
                                    seg.flash = 5
                                    if seg.hp <= 0:
                                        broken_count += 1
                                        if not dry:
                                            bx = CX + R_k * math.cos(mid_ang)
                                            by = CY + R_k * math.sin(mid_ang)
                                            burst(parts, bx, by, tier["col"], 12, 420, rng)

                        # Cleave into nearest remaining segment so hits are never wasted
                        if not hit_any:
                            closest_idx = None
                            min_d = 999.0
                            for i, seg in enumerate(tier["segs"]):
                                if seg.hp > 0:
                                    mid_ang = i * seg_arc
                                    da = abs(wrap(c_ang - mid_ang))
                                    if da < min_d:
                                        min_d = da
                                        closest_idx = i
                            if closest_idx is not None:
                                s = tier["segs"][closest_idx]
                                s.hp -= dmg_mult
                                s.flash = 5
                                if s.hp <= 0:
                                    broken_count += 1
                                    if not dry:
                                        bx = CX + R_k * math.cos(closest_idx * seg_arc)
                                        by = CY + R_k * math.sin(closest_idx * seg_arc)
                                        burst(parts, bx, by, tier["col"], 12, 420, rng)

                        if t - last_hit_t > 0.04:
                            last_hit_t = t
                            bounces += 1
                            A.note(t, current_tier * 4 + bounces % 6, 0.32, 0.25)
                            if broken_count > 0:
                                A.pop(t, 0.38)

                        # Breach check
                        rem = sum(1 for s in tier["segs"] if s.hp > 0)
                        if rem == 0:
                            if not dry:
                                shockwave_r = R_k
                                shockwave_col = tier["col"]
                                for k_p in range(28):
                                    ang_p = k_p / 28.0 * TAU
                                    parts.append([
                                        CX + R_k * math.cos(ang_p),
                                        CY + R_k * math.sin(ang_p),
                                        math.cos(ang_p) * 540.0,
                                        math.sin(ang_p) * 540.0,
                                        1.1,
                                        tier["col"],
                                    ])
                            A.chord(t, root=current_tier * 2 + 1, v=0.45)
                            current_tier += 1
                            if current_tier == 4:
                                escaped_f = f
                                A.chord(t + 0.12, root=8, v=0.6)
                                E.finish(f, 2.7)

        if dry:
            f += 1
            continue

        img = cv_.frame()

        # Expanding shockwave on breach
        if shockwave_r > 0:
            circle(img, CX, CY, shockwave_r, shockwave_col, 4)
            shockwave_r += 14.0
            if shockwave_r > 750.0:
                shockwave_r = 0.0

        # Draw destructible concentric walls
        for k in range(current_tier, 4):
            tier = tiers[k]
            R_k = tier["R"]
            th_k = tier["th"]
            N_k = tier["N"]
            seg_arc = TAU / N_k
            half_span = seg_arc * 0.5 - 0.024

            for i, seg in enumerate(tier["segs"]):
                if seg.hp <= 0:
                    continue
                mid_ang = i * seg_arc
                s_deg = math.degrees(mid_ang - half_span)
                e_deg = math.degrees(mid_ang + half_span)

                if seg.flash > 0:
                    col = WHITE
                    seg.flash -= 1
                elif seg.hp < seg.max_hp:
                    col = tuple(max(30, int(c * 0.72)) for c in tier["col"])
                else:
                    col = tier["col"]

                cv2.ellipse(
                    img,
                    P(CX, CY),
                    (int(round(R_k * 16)), int(round(R_k * 16))),
                    0,
                    s_deg,
                    e_deg,
                    col,
                    int(round(th_k)),
                    cv2.LINE_AA,
                    4,
                )

                # Visual crack on damaged segment
                if seg.hp < seg.max_hp:
                    r1 = R_k - th_k * 0.5
                    r2 = R_k + th_k * 0.5
                    p_in = (CX + r1 * math.cos(mid_ang), CY + r1 * math.sin(mid_ang))
                    p_out = (CX + r2 * math.cos(mid_ang), CY + r2 * math.sin(mid_ang))
                    line(img, p_in, p_out, WHITE, 2)

        # Debris particles
        step_parts(img, parts)

        # Ball trail
        trail_col = tier_cols[min(3, current_tier)]
        t_col = tuple(max(20, int(c * 0.6)) for c in trail_col)
        circle(cv_.trail, p[0], p[1], r * 0.88, t_col)

        # 3D Ball Rendering
        circle(img, p[0], p[1], r + 6.0, trail_col, 3)
        circle(img, p[0], p[1], r, WHITE, -1)
        # Specular 3D highlight
        hl_x = p[0] - r * 0.3
        hl_y = p[1] - r * 0.3
        circle(img, hl_x, hl_y, r * 0.38, (255, 255, 255), -1)

        if text:
            title(img, l1, l2)
            growth_pct = int((r / r_start - 1.0) * 100.0)
            if escaped_f is None:
                caption(img, f"WALL {current_tier + 1}/4: {tiers[current_tier]['name']}", 1520, 58, WHITE)
                caption(img, f"BALL DIAMETER: {int(r * 2)}px (+{growth_pct}%)", 1595, 46, YELLOW)
            else:
                caption(img, "ALL 4 WALLS OBLITERATED!", 1520, 60, (75, 75, 240))
                caption(img, "TOTAL CONTAINMENT BREACH!", 1600, 72, YELLOW)

        V.write(img)
        f += 1

    return (f / FPS if E.end is not None and f < E.maxf else 999) if V is None else V.close(A)
