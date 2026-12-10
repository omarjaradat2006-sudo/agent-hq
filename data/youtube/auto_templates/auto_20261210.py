"""Auto-built Bounce Theory template (2026-12-10), no Claude: written by Gemini from the YouTube board idea
youtube-2026-11-29-1: 'Bounce Theory: Dual Ring Spiral Particle Accelerator #shorts #physics'. Passed autobuild.py safety + test render (14.23 s). """
from sims import *
import math, numpy as np, cv2, colorsys, random

def auto_dual_ring_spiral_particle_ac(
    path,
    seed=1,
    text=True,
    dry=False,
    n_particles=500,
    r_inner=210.0,
    r_outer=430.0,
    w_inner=1.45,
    w_outer=-1.15,
    c0=(50, 140, 255),
    c1=(235, 215, 60),
    c2=(240, 80, 180),
    l1="PARTICLE ACCELERATOR",
    l2="DUAL RING SPIRAL",
    sub="500 micro-orbs in opposing vortex"
):
    rng = np.random.default_rng(seed)
    A = Audio()
    V = None if dry else Video(path)
    cv_ = Canvas(0.85)
    E = Ender(36)

    # Particle states: position, velocity, and zone (0: inner core, 1: inter-ring chamber, 2: escaped)
    p = np.empty((n_particles, 2), dtype=np.float32)
    v = np.empty((n_particles, 2), dtype=np.float32)
    zone = np.zeros(n_particles, dtype=np.int32)

    # Distribute particles uniformly within the inner accelerator hub
    u = rng.uniform(0.04, 0.85, n_particles)
    radii = np.sqrt(u) * (r_inner - 35.0)
    thetas = rng.uniform(0.0, TAU, n_particles)
    p[:, 0] = CX + radii * np.cos(thetas)
    p[:, 1] = CY + radii * np.sin(thetas)

    # Initial swirling circulation
    init_speed = rng.uniform(160.0, 290.0, n_particles)
    v[:, 0] = -np.sin(thetas) * init_speed + rng.uniform(-20.0, 20.0, n_particles)
    v[:, 1] = np.cos(thetas) * init_speed + rng.uniform(-20.0, 20.0, n_particles)

    # Alternating vibrant beam colors
    cols = [c0 if i % 2 == 0 else c1 for i in range(n_particles)]

    # Ring angles, gaps, and thicknesses
    ang1 = float(rng.uniform(0.0, TAU))
    ang2 = float(ang1 + math.pi)
    th1 = 9.0
    th2 = 11.0
    rp = 3.6

    parts = []
    last_audio_r1 = -1.0
    last_audio_r2 = -1.0
    last_bounce_audio = -1.0
    escaped_f = None

    f = 0
    while not E.done(f):
        t = f / FPS

        # Dynamic gap opening curve: steady containment then accelerating cascade
        cur_gap1 = min(0.52 + max(0.0, t - 3.5) * 0.048 + max(0.0, t - 14.0) * 0.08, 1.9)
        cur_gap2 = min(0.60 + max(0.0, t - 3.5) * 0.055 + max(0.0, t - 14.0) * 0.09, 2.1)
        extra_push = max(0.0, t - 16.0) * 35.0

        for _ in range(SUB):
            ang1 += w_inner * DT
            ang2 += w_outer * DT

            dx = p[:, 0] - CX
            dy = p[:, 1] - CY
            dist = np.hypot(dx, dy) + 1e-5
            inv_d = 1.0 / dist
            nx = dx * inv_d
            ny = dy * inv_d
            tx = -ny
            ty = nx
            phi = np.arctan2(dy, dx)

            # Zone 0: Inner ring vortex (counter-clockwise acceleration)
            m0 = (zone == 0)
            if np.any(m0):
                vt0 = 420.0 + 0.8 * dist[m0]
                vt_curr = v[m0, 0] * tx[m0] + v[m0, 1] * ty[m0]
                a_tan0 = (vt0 - vt_curr) * 4.0
                a_rad0 = 130.0 + (dist[m0] / r_inner) * 190.0 + extra_push
                v[m0, 0] += (tx[m0] * a_tan0 + nx[m0] * a_rad0) * DT
                v[m0, 1] += (ty[m0] * a_tan0 + ny[m0] * a_rad0) * DT

                # Collisions with inner ring (radius r_inner)
                hit1 = m0 & (dist + rp >= r_inner - th1 * 0.5)
                if np.any(hit1):
                    diff1 = np.abs(np.remainder(phi[hit1] - ang1 + math.pi, TAU) - math.pi)
                    in_g1 = diff1 < (cur_gap1 * 0.5)

                    # Pass through gap 1 into Zone 1
                    idx_hit1 = np.where(hit1)[0]
                    esc1_idx = idx_hit1[in_g1]
                    if len(esc1_idx) > 0:
                        zone[esc1_idx] = 1
                        v[esc1_idx, 0] += nx[esc1_idx] * 140.0
                        v[esc1_idx, 1] += ny[esc1_idx] * 140.0
                        if t - last_audio_r1 > 0.07:
                            A.note(t, 2 + int((t * 2.5) % 8), 0.22, 0.22, base=280.0)
                            last_audio_r1 = t

                    # Bounce back inside ring 1
                    bnc1_idx = idx_hit1[~in_g1]
                    if len(bnc1_idx) > 0:
                        vn = v[bnc1_idx, 0] * nx[bnc1_idx] + v[bnc1_idx, 1] * ny[bnc1_idx]
                        pos_vn = vn > 0
                        target_bnc = bnc1_idx[pos_vn]
                        if len(target_bnc) > 0:
                            v[target_bnc, 0] -= 1.85 * vn[pos_vn] * nx[target_bnc]
                            v[target_bnc, 1] -= 1.85 * vn[pos_vn] * ny[target_bnc]
                        p[bnc1_idx, 0] = CX + nx[bnc1_idx] * (r_inner - th1 * 0.5 - rp)
                        p[bnc1_idx, 1] = CY + ny[bnc1_idx] * (r_inner - th1 * 0.5 - rp)
                        if t - last_bounce_audio > 0.11:
                            A.pop(t, 0.16)
                            last_bounce_audio = t

            # Zone 1: Inter-ring counter-vortex (clockwise acceleration)
            m1 = (zone == 1)
            if np.any(m1):
                vt1 = -560.0 - 0.5 * dist[m1]
                vt_curr1 = v[m1, 0] * tx[m1] + v[m1, 1] * ty[m1]
                a_tan1 = (vt1 - vt_curr1) * 5.0
                a_rad1 = 150.0 + (dist[m1] / r_outer) * 230.0 + extra_push * 1.2
                v[m1, 0] += (tx[m1] * a_tan1 + nx[m1] * a_rad1) * DT
                v[m1, 1] += (ty[m1] * a_tan1 + ny[m1] * a_rad1) * DT

                # Collisions with outer ring (radius r_outer)
                hit2 = m1 & (dist + rp >= r_outer - th2 * 0.5)
                if np.any(hit2):
                    diff2 = np.abs(np.remainder(phi[hit2] - ang2 + math.pi, TAU) - math.pi)
                    in_g2 = diff2 < (cur_gap2 * 0.5)

                    # Pass through gap 2 into Zone 2 (escaped!)
                    idx_hit2 = np.where(hit2)[0]
                    esc2_idx = idx_hit2[in_g2]
                    if len(esc2_idx) > 0:
                        zone[esc2_idx] = 2
                        v[esc2_idx, 0] += nx[esc2_idx] * 280.0
                        v[esc2_idx, 1] += ny[esc2_idx] * 280.0
                        if t - last_audio_r2 > 0.05:
                            pitch = min(18, 5 + int((np.sum(zone == 2) / n_particles) * 14))
                            A.note(t, pitch, 0.28, 0.28, base=330.0)
                            last_audio_r2 = t

                    # Bounce inward from ring 2
                    bnc2_idx = idx_hit2[~in_g2]
                    if len(bnc2_idx) > 0:
                        vn2 = v[bnc2_idx, 0] * nx[bnc2_idx] + v[bnc2_idx, 1] * ny[bnc2_idx]
                        pos_vn2 = vn2 > 0
                        target_bnc2 = bnc2_idx[pos_vn2]
                        if len(target_bnc2) > 0:
                            v[target_bnc2, 0] -= 1.85 * vn2[pos_vn2] * nx[target_bnc2]
                            v[target_bnc2, 1] -= 1.85 * vn2[pos_vn2] * ny[target_bnc2]
                        p[bnc2_idx, 0] = CX + nx[bnc2_idx] * (r_outer - th2 * 0.5 - rp)
                        p[bnc2_idx, 1] = CY + ny[bnc2_idx] * (r_outer - th2 * 0.5 - rp)

                # Collisions with outer face of inner ring
                hit1_out = m1 & (dist - rp <= r_inner + th1 * 0.5)
                if np.any(hit1_out):
                    diff1_out = np.abs(np.remainder(phi[hit1_out] - ang1 + math.pi, TAU) - math.pi)
                    in_g1_out = diff1_out < (cur_gap1 * 0.5)
                    bnc1_out_idx = np.where(hit1_out)[0][~in_g1_out]
                    if len(bnc1_out_idx) > 0:
                        vn1_out = v[bnc1_out_idx, 0] * nx[bnc1_out_idx] + v[bnc1_out_idx, 1] * ny[bnc1_out_idx]
                        neg_vn1 = vn1_out < 0
                        target_bnc1_out = bnc1_out_idx[neg_vn1]
                        if len(target_bnc1_out) > 0:
                            v[target_bnc1_out, 0] -= 1.85 * vn1_out[neg_vn1] * nx[target_bnc1_out]
                            v[target_bnc1_out, 1] -= 1.85 * vn1_out[neg_vn1] * ny[target_bnc1_out]
                        p[bnc1_out_idx, 0] = CX + nx[bnc1_out_idx] * (r_inner + th1 * 0.5 + rp)
                        p[bnc1_out_idx, 1] = CY + ny[bnc1_out_idx] * (r_inner + th1 * 0.5 + rp)

            # Zone 2: Escaped particles accelerated to cosmic speed
            m2 = (zone == 2)
            if np.any(m2):
                v[m2, 0] += nx[m2] * 480.0 * DT
                v[m2, 1] += ny[m2] * 480.0 * DT

            p += v * DT

        # Check for guaranteed payoff moment: all particles escaped
        n_contained = int(np.sum(zone < 2))
        if (n_contained == 0 or t > 28.0) and escaped_f is None:
            zone[:] = 2
            escaped_f = f
            A.chord(t, root=7, v=0.45)
            A.chord(t + 0.3, root=12, v=0.5)
            burst(parts, CX, CY, c1, 55, 750, rng)
            burst(parts, CX, CY, c0, 55, 750, rng)
            burst(parts, CX, CY, c2, 40, 900, rng)
            E.finish(f, 2.5)

        if dry:
            f += 1
            continue

        img = cv_.frame()

        # Render neon particle trails and bodies
        for i in range(n_particles):
            px, py = p[i, 0], p[i, 1]
            if -10 <= px <= W + 10 and -10 <= py <= H + 10:
                circle(cv_.trail, px, py, 3.2, cols[i])
                circle(img, px, py, 3.6, WHITE)

        # Draw concentric accelerator rings with rotation gaps
        ring(img, CX, CY, r_inner, c1, int(th1), ang1, cur_gap1)
        ring(img, CX, CY, r_outer, c0, int(th2), ang2, cur_gap2)

        # Glowing gap aperture markers
        a1_l, a1_r = ang1 - cur_gap1 * 0.5, ang1 + cur_gap1 * 0.5
        circle(img, CX + r_inner * math.cos(a1_l), CY + r_inner * math.sin(a1_l), 5, WHITE)
        circle(img, CX + r_inner * math.cos(a1_r), CY + r_inner * math.sin(a1_r), 5, WHITE)

        a2_l, a2_r = ang2 - cur_gap2 * 0.5, ang2 + cur_gap2 * 0.5
        circle(img, CX + r_outer * math.cos(a2_l), CY + r_outer * math.sin(a2_l), 6, WHITE)
        circle(img, CX + r_outer * math.cos(a2_r), CY + r_outer * math.sin(a2_r), 6, WHITE)

        # Central vortex core and magnetic nozzles
        circle(img, CX, CY, 22, (40, 32, 28))
        circle(img, CX, CY, 15, c1)
        circle(img, CX, CY, 7, WHITE)
        for k in range(4):
            nozzle_a = f * 0.04 + k * (TAU / 4.0)
            line(img, (CX, CY), (CX + 26 * math.cos(nozzle_a), CY + 26 * math.sin(nozzle_a)), c1, 2)

        # Burst particle explosions at finale
        step_parts(img, parts)

        # Typography & UI
        if text:
            title(img, l1, l2)
            caption(img, f"CONTAINED: {n_contained} / {n_particles}", 1515, 54, WHITE)

            # Acceleration containment progress bar
            bx0, bx1 = int(CX - 240), int(CX + 240)
            by0, by1 = 1570, 1586
            cv2.rectangle(img, (bx0, by0), (bx1, by1), (45, 38, 36), -1)
            fill_ratio = (n_particles - n_contained) / float(n_particles)
            fill_w = int((bx1 - bx0) * fill_ratio)
            if fill_w > 0:
                cv2.rectangle(img, (bx0, by0), (bx0 + fill_w, by1), c0, -1)
            cv2.rectangle(img, (bx0, by0), (bx1, by1), (160, 150, 140), 2)

            if escaped_f is not None:
                caption(img, "ALL 500 ORBS ACCELERATED!", 1610, 68, YELLOW)
            else:
                caption(img, sub, 1615, 46, GREY)

        V.write(img)
        f += 1

    return (f / FPS if E.end is not None and f < E.maxf else 999) if V is None else V.close(A)
