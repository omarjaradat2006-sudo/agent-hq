"""Auto-built Bounce Theory template (2026-12-29), no Claude: written by Gemini from the YouTube board idea
youtube-2026-12-15-1: 'Bounce Theory: SoPhy Plausible Physics Drop Simulation #shorts #physics'. Passed autobuild.py safety + test render (21.02 s). """
from sims import *


def _seg_dist(px, py, x1, y1, x2, y2):
    dx = x2 - x1
    dy = y2 - y1
    l2 = dx * dx + dy * dy
    if l2 < 1e-6:
        return math.hypot(px - x1, py - y1), x1, y1
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    nx = x1 + t * dx
    ny = y1 + t * dy
    return math.hypot(px - nx, py - ny), nx, ny


def auto_sophy_plausible_physics_drop(
    path,
    seed=1,
    text=True,
    dry=False,
    c0=(75, 75, 240),
    c1=(50, 205, 255),
    c2=(110, 220, 70),
    l1="SOPHY PHYSICS DROP",
    l2="CONTAINMENT TEST",
    sub="Can AI dampers prevent breach?"
):
    rng = np.random.default_rng(seed)
    A = Audio()
    V = None if dry else Video(path)
    cv_ = Canvas(0.84)
    E = Ender(40)

    # Container geometry
    wall_left = CX - 330
    wall_right = CX + 330
    floor_y = 1420

    # Gates setup [y_pos, hp, max_hp, angle, w, width, broken, col]
    gates = [
        [560, 90.0, 90.0, 0.08, 0.40, 520, False, c1],
        [790, 110.0, 110.0, -0.10, -0.45, 520, False, c2],
        [1020, 140.0, 140.0, 0.05, 0.35, 520, False, c0],
        [1250, 320.0, 320.0, 0.00, 0.00, 560, False, (245, 245, 245)],
    ]

    # Ball payload structure: [x, y, vx, vy, radius, mass, color, cd, is_core]
    balls = []
    parts = []
    wave_schedule = [
        (40, 10, c1, 16, 1.2, False),
        (260, 10, c2, 18, 1.5, False),
        (480, 10, hue(0.85), 20, 1.8, False),
        (700, 10, c0, 22, 2.2, False),
        (940, 1, (40, 140, 255), 44, 28.0, True),
    ]

    spawned_waves = set()
    bounces = 0
    last_sound_t = -1.0
    payoff_triggered = False
    payoff_text = "CONTAINMENT HELD!"
    gravity = 980.0

    f = 0
    while not E.done(f):
        t = f / FPS

        # Check spawn schedule
        for idx, (sf, count, col, rad, m, is_core) in enumerate(wave_schedule):
            if idx not in spawned_waves and f >= sf:
                spawned_waves.add(idx)
                if is_core:
                    balls.append([CX, 260.0, 0.0, 220.0, rad, m, col, 0.0, True])
                    A.chord(t, 0, 0.45)
                else:
                    for _ in range(count):
                        bx = CX + rng.uniform(-180, 180)
                        by = 240.0 + rng.uniform(-40, 40)
                        bvx = rng.uniform(-120, 120)
                        bvy = rng.uniform(40, 180)
                        balls.append([bx, by, bvx, bvy, rad, m, col, 0.0, False])
                    A.pop(t, 0.25)

        # Physics sub-stepping
        for _ in range(SUB):
            # Update balls
            nb = len(balls)
            for i in range(nb):
                b = balls[i]
                b[3] += gravity * DT  # Gravity
                b[2] *= 1.0 - 0.08 * DT  # Drag
                b[3] *= 1.0 - 0.08 * DT
                b[0] += b[2] * DT
                b[1] += b[3] * DT
                b[7] = max(0.0, b[7] - DT)

                # Wall collisions
                if b[0] - b[4] < wall_left:
                    b[0] = wall_left + b[4]
                    b[2] = abs(b[2]) * 0.65
                elif b[0] + b[4] > wall_right:
                    b[0] = wall_right - b[4]
                    b[2] = -abs(b[2]) * 0.65

                if b[1] + b[4] > floor_y:
                    b[1] = floor_y - b[4]
                    b[3] = -abs(b[3]) * 0.55
                    b[2] *= 0.85

                # Gate collisions
                for gk, g in enumerate(gates):
                    if g[6]:
                        continue  # Broken gate
                    gy, hp, max_hp, ang, w, gw, broken, gcol = g
                    x1 = CX - (gw / 2) * math.cos(ang)
                    y1 = gy - (gw / 2) * math.sin(ang)
                    x2 = CX + (gw / 2) * math.cos(ang)
                    y2 = gy + (gw / 2) * math.sin(ang)

                    dist, nx, ny = _seg_dist(b[0], b[1], x1, y1, x2, y2)
                    th = 10.0
                    if dist < b[4] + th:
                        dnx = (b[0] - nx) / (dist + 1e-5)
                        dny = (b[1] - ny) / (dist + 1e-5)
                        b[0] = nx + dnx * (b[4] + th + 0.5)
                        b[1] = ny + dny * (b[4] + th + 0.5)

                        vn = b[2] * dnx + b[3] * dny
                        if vn < 0:
                            restitution = 0.55 if not b[8] else 0.35
                            b[2] -= (1 + restitution) * vn * dnx
                            b[3] -= (1 + restitution) * vn * dny

                            # Damage gate
                            impulse = abs(vn) * b[5]
                            dmg = impulse * 0.018
                            g[1] -= dmg
                            if g[1] <= 0:
                                g[6] = True
                                burst(parts, nx, ny, gcol, 35, 500, rng)
                                A.chord(t, 4 + gk * 2, 0.4)
                                A.pop(t, 0.3)
                            elif t - last_sound_t > 0.06:
                                A.note(t, (bounces % 8) + 4, 0.22)
                                last_sound_t = t
                                bounces += 1

            # Ball-Ball Collisions
            for i in range(nb):
                for j in range(i + 1, nb):
                    b1, b2 = balls[i], balls[j]
                    dx = b2[0] - b1[0]
                    dy = b2[1] - b1[1]
                    d = math.hypot(dx, dy)
                    min_d = b1[4] + b2[4]
                    if 0.001 < d < min_d:
                        nx, ny = dx / d, dy / d
                        overlap = min_d - d
                        m1, m2 = b1[5], b2[5]
                        mt = m1 + m2
                        b1[0] -= nx * overlap * (m2 / mt)
                        b1[1] -= ny * overlap * (m2 / mt)
                        b2[0] += nx * overlap * (m1 / mt)
                        b2[1] += ny * overlap * (m1 / mt)

                        k = 2.0 * ((b1[2] - b2[2]) * nx + (b1[3] - b2[3]) * ny) / mt
                        b1[2] -= k * m2 * nx * 0.8
                        b1[3] -= k * m2 * ny * 0.8
                        b2[2] += k * m1 * nx * 0.8
                        b2[3] += k * m1 * ny * 0.8

            # Rotate non-bottom gates
            for g in gates[:3]:
                if not g[6]:
                    g[3] += g[4] * DT

        # Check core interaction with bottom gate for trigger payoff
        if not payoff_triggered and f > 1050:
            bottom_hp = gates[3][1]
            if bottom_hp <= 30.0 or f >= 1220:
                payoff_triggered = True
                A.chord(t, 7, 0.5)
                burst(parts, CX, gates[3][0], WHITE, 50, 700, rng)
                E.finish(f, 3.5)

        if dry:
            f += 1
            continue

        # Drawing
        img = cv_.frame()

        # Draw container walls
        line(img, (wall_left, 200), (wall_left, floor_y), (100, 110, 130), 4)
        line(img, (wall_right, 200), (wall_right, floor_y), (100, 110, 130), 4)
        line(img, (wall_left, floor_y), (wall_right, floor_y), (120, 130, 150), 6)

        # Draw gates
        for g in gates:
            if g[6]:
                continue
            gy, hp, max_hp, ang, w, gw, broken, gcol = g
            ratio = max(0.0, hp / max_hp)
            col = (
                int(gcol[0] * ratio + 50 * (1 - ratio)),
                int(gcol[1] * ratio + 50 * (1 - ratio)),
                int(gcol[2] * ratio + 240 * (1 - ratio)),
            )
            x1 = CX - (gw / 2) * math.cos(ang)
            y1 = gy - (gw / 2) * math.sin(ang)
            x2 = CX + (gw / 2) * math.cos(ang)
            y2 = gy + (gw / 2) * math.sin(ang)
            line(img, (x1, y1), (x2, y2), col, 10 if g == gates[3] else 6)

        # Draw balls
        for b in balls:
            bx, by, r, col, is_core = b[0], b[1], b[4], b[6], b[8]
            if is_core:
                circle(cv_.trail, bx, by, r * 1.1, col)
                circle(img, bx, by, r + 4, WHITE, 3)
            circle(img, bx, by, r, col)

        step_parts(img, parts)

        # Dynamic telemetry caption / UI
        bottom_shield_hp = max(0.0, gates[3][1] / gates[3][2] * 100.0)
        if text:
            title(img, l1, l2)
            if payoff_triggered:
                caption(img, payoff_text, 1530, 68, YELLOW)
                caption(img, f"FINAL STABILITY: {bottom_shield_hp:.1f}%", 1620, 52, WHITE)
            else:
                caption(img, f"SHIELD STABILITY: {bottom_shield_hp:.1f}%", 1540, 56, WHITE)
                caption(img, sub, 1620, 44, GREY)

        V.write(img)
        f += 1

    return (f / FPS if E.end is not None and f < E.maxf else 999) if V is None else V.close(A)
