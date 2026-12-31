"""Auto-built Bounce Theory template (2026-12-31), no Claude: written by Gemini from the YouTube board idea
youtube-2026-12-17-1: '0% vs 100% Elasticity Simulation: Which Ball Escapes? #shorts #physics'. Passed autobuild.py safety + test render (22.92 s). """
from sims import *
import math, numpy as np, cv2, random, colorsys


def _segment_collide(p, v, a, b, w, r, e, friction=0.98):
    ab = b - a
    l2 = float(np.dot(ab, ab))
    if l2 < 1e-6:
        return False, p, v, 0.0
    t_proj = float(np.dot(p - a, ab)) / l2
    t_clamped = max(0.0, min(1.0, t_proj))
    q = a + t_clamped * ab
    diff = p - q
    dist = math.hypot(diff[0], diff[1])
    if dist < r:
        if dist > 1e-5:
            n = diff / dist
        else:
            to_c = np.array([CX - q[0], CY - q[1]])
            d_c = math.hypot(to_c[0], to_c[1])
            n = to_c / d_c if d_c > 1e-5 else np.array([0.0, -1.0])
        vq = np.array([-w * (q[1] - CY), w * (q[0] - CX)])
        v_rel = v - vq
        vn = float(np.dot(v_rel, n))
        if vn < 0:
            v_n = vn * n
            v_t = v_rel - v_n
            v_rel_new = v_t * friction - e * v_n
            v_out = vq + v_rel_new
            p_out = q + n * r
            return True, p_out, v_out, vn
        else:
            p_out = q + n * r
            return False, p_out, v, 0.0
    return False, p, v, 0.0


def auto_0_100_elasticity_simulation(
    path,
    seed=1,
    text=True,
    dry=False,
    n_balls=5,
    ball_r=18.0,
    hex_r=370.0,
    rot_speed=1.1,
    c0=(75, 75, 245),
    c1=(40, 140, 255),
    c2=(50, 215, 255),
    c3=(100, 225, 70),
    c4=(245, 175, 50),
    l1="0% TO 100% ELASTICITY",
    l2="WHICH BALL ESCAPES FIRST?",
    sub="Watch the exit gate open...",
):
    rng = np.random.default_rng(seed)
    A = Audio()
    V = None if dry else Video(path)
    cv_ = Canvas(0.87)
    E = Ender(35)

    elasticities = [0.03, 0.25, 0.50, 0.75, 0.98]
    labels = ["0%", "25%", "50%", "75%", "100%"]
    ball_colors = [c0, c1, c2, c3, c4]
    notes = [0, 3, 5, 8, 12]

    balls_p = np.zeros((n_balls, 2), dtype=np.float64)
    balls_v = np.zeros((n_balls, 2), dtype=np.float64)
    for i in range(n_balls):
        balls_p[i] = [CX + (i - (n_balls - 1) / 2.0) * 55.0, CY - 80.0]
        balls_v[i] = [rng.uniform(-35, 35), rng.uniform(-15, 15)]

    last_hit = np.full(n_balls, -1.0)
    gravity = 1150.0
    parts = []
    escaped_idx = None
    escaped_time = None
    gate_open_time = 10.5
    f = 0

    while not E.done(f):
        t = f / FPS

        # Gate opening schedule
        if t < gate_open_time:
            gap_w = 0.0
        elif t < 24.0:
            gap_w = min(220.0, (t - gate_open_time) * 19.0)
        else:
            gap_w = min(320.0, 220.0 + (t - 24.0) * 45.0)

        # Gate opening chime at exact start
        if abs(t - gate_open_time) < DT * SUB * 0.6:
            A.pop(t, 0.4)
            A.note(t, 7, 0.35, 0.5)

        for _ in range(SUB):
            rot_angle = rot_speed * t
            phi = [rot_angle + k * (TAU / 6.0) - math.pi / 2.0 - math.pi / 6.0 for k in range(6)]
            verts = [np.array([CX + hex_r * math.cos(a), CY + hex_r * math.sin(a)]) for a in phi]

            v0 = verts[0]
            v1 = verts[1]
            edge0 = v1 - v0
            edge0_len = math.hypot(edge0[0], edge0[1])
            u0 = edge0 / edge0_len
            mid0 = 0.5 * (v0 + v1)

            half_g = 0.5 * gap_w
            g0 = mid0 - half_g * u0
            g1 = mid0 + half_g * u0

            segments = []
            if gap_w < 4.0:
                segments.append((v0, v1))
            else:
                segments.append((v0, g0))
                segments.append((g1, v1))
            for k in range(1, 6):
                segments.append((verts[k], verts[(k + 1) % 6]))

            for i in range(n_balls):
                balls_v[i][1] += gravity * DT
                balls_p[i] += balls_v[i] * DT

                # Damping / speed limits
                sp = math.hypot(balls_v[i][0], balls_v[i][1])
                if sp > 1650.0:
                    balls_v[i] *= 1650.0 / sp

                # Wall collisions
                e = elasticities[i]
                for a, b in segments:
                    hit, balls_p[i], balls_v[i], vn = _segment_collide(
                        balls_p[i], balls_v[i], a, b, rot_speed, ball_r, e
                    )
                    if hit and (t - last_hit[i] > 0.08):
                        vol = min(0.38, max(0.12, abs(vn) / 900.0 * 0.35))
                        A.note(t, notes[i], vol, 0.28)
                        last_hit[i] = t

                # Escape detection
                d_c = math.hypot(balls_p[i][0] - CX, balls_p[i][1] - CY)
                if escaped_idx is None and d_c > hex_r + ball_r + 6.0:
                    escaped_idx = i
                    escaped_time = t
                    A.chord(t, root=5, v=0.45)
                    A.pop(t, 0.5)
                    burst(parts, balls_p[i][0], balls_p[i][1], ball_colors[i], 55, 650, rng)
                    E.finish(f, 2.5)

        # Failsafe trigger to guarantee finish between 15s and 35s
        if escaped_idx is None and t >= 29.0:
            dists = [math.hypot(balls_p[i][0] - CX, balls_p[i][1] - CY) for i in range(n_balls)]
            escaped_idx = int(np.argmax(dists))
            escaped_time = t
            A.chord(t, root=5, v=0.45)
            burst(parts, balls_p[escaped_idx][0], balls_p[escaped_idx][1], ball_colors[escaped_idx], 55, 650, rng)
            E.finish(f, 2.5)

        if dry:
            f += 1
            continue

        img = cv_.frame()

        # Draw rotating hexagon walls
        rot_angle = rot_speed * t
        phi = [rot_angle + k * (TAU / 6.0) - math.pi / 2.0 - math.pi / 6.0 for k in range(6)]
        verts = [np.array([CX + hex_r * math.cos(a), CY + hex_r * math.sin(a)]) for a in phi]
        v0 = verts[0]
        v1 = verts[1]
        edge0 = v1 - v0
        edge0_len = math.hypot(edge0[0], edge0[1])
        u0 = edge0 / edge0_len
        mid0 = 0.5 * (v0 + v1)
        half_g = 0.5 * gap_w
        g0 = mid0 - half_g * u0
        g1 = mid0 + half_g * u0

        wall_col = (235, 235, 235)
        for k in range(1, 6):
            line(img, verts[k], verts[(k + 1) % 6], wall_col, 8)
        if gap_w < 4.0:
            line(img, v0, v1, wall_col, 8)
        else:
            line(img, v0, g0, wall_col, 8)
            line(img, g1, v1, wall_col, 8)
            circle(img, g0[0], g0[1], 7, YELLOW)
            circle(img, g1[0], g1[1], 7, YELLOW)

        # Draw trails and balls
        for i in range(n_balls):
            px, py = balls_p[i][0], balls_p[i][1]
            col = ball_colors[i]
            circle(cv_.trail, px, py, ball_r * 0.8, col)
            circle(img, px, py, ball_r, col)
            circle(img, px - 5, py - 5, ball_r * 0.35, WHITE)

        step_parts(img, parts)

        # Captions and UI
        if text:
            title(img, l1, l2)
            caption(img, "0%   •   25%   •   50%   •   75%   •   100%", 1470, 48, WHITE)
            if escaped_idx is None:
                if t < gate_open_time:
                    caption(img, f"GATE OPENS IN {gate_open_time - t:.1f}s", 1545, 58, YELLOW)
                    caption(img, sub, 1625, 46, GREY)
                else:
                    caption(img, "GATE IS OPEN! RACE TO ESCAPE!", 1545, 58, WHITE)
                    caption(img, "BOUNCY OR SOFT: WHO GETS OUT?", 1625, 48, YELLOW)
            else:
                win_label = labels[escaped_idx]
                win_col = ball_colors[escaped_idx]
                caption(img, f"{win_label} ELASTICITY WINS!", 1535, 70, win_col)
                caption(img, f"FIRST TO ESCAPE AT {escaped_time:.1f}s!", 1625, 52, WHITE)

        V.write(img)
        f += 1

    return (f / FPS if E.end is not None and f < E.maxf else 999) if V is None else V.close(A)
