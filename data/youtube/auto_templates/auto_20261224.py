"""Auto-built Bounce Theory template (2026-12-24), no Claude: written by Gemini from the YouTube board idea
youtube-2026-12-10-1: 'Line-Break Velocity Simulation: Ball Gains 15% Speed Per Line #shorts #physics'. Passed autobuild.py safety + test render (16.0 s). """
from sims import *


def auto_line_break_velocity_simulati(
    path,
    seed=1,
    text=True,
    dry=False,
    n_rings=11,
    sides=9,
    r_in=90,
    r_out=450,
    v0=135.0,
    boost=1.15,
    max_speed=3500.0,
    c0=(50, 205, 255),
    c1=(245, 160, 50),
    c2=(110, 220, 70),
    l1="LINE-BREAK VELOCITY",
    l2="+15% SPEED PER LINE",
    sub="Will the ball break out?",
):
    rng = np.random.default_rng(seed)
    A = Audio()
    V = None if dry else Video(path)
    cv_ = Canvas(0.85)
    E = Ender(40)

    ring_cols = [hue(0.08 + 0.75 * k / max(1, n_rings - 1)) for k in range(n_rings)]
    rot_speeds = [((-1) ** k) * (0.07 + 0.02 * k) for k in range(n_rings)]
    rot_angles = rng.uniform(0, TAU, n_rings)

    lines_alive = np.ones((n_rings, sides), dtype=bool)

    p = np.array([CX + 14.0, CY - 12.0], dtype=np.float64)
    ang0 = 0.65
    v = np.array([v0 * math.cos(ang0), v0 * math.sin(ang0)], dtype=np.float64)
    r = 14.0

    lines_broken = 0
    parts = []
    escaped = False
    escaped_f = None

    f = 0
    sub_dt = DT

    while not E.done(f):
        t = f / FPS

        for _ in range(SUB):
            rot_angles += np.array(rot_speeds) * sub_dt
            p += v * sub_dt

            if not escaped:
                best_col = None
                min_d = 1e9

                for k in range(n_rings):
                    Rk = r_in + k * (r_out - r_in) / max(1, n_rings - 1)
                    ang_base = rot_angles[k]
                    da = TAU / sides

                    for j in range(sides):
                        if not lines_alive[k, j]:
                            continue

                        a1 = ang_base + j * da
                        a2 = ang_base + (j + 1) * da
                        ax, ay = CX + Rk * math.cos(a1), CY + Rk * math.sin(a1)
                        bx, by = CX + Rk * math.cos(a2), CY + Rk * math.sin(a2)

                        ux, uy = bx - ax, by - ay
                        L2 = ux * ux + uy * uy
                        if L2 < 1e-6:
                            continue

                        tc = ((p[0] - ax) * ux + (p[1] - ay) * uy) / L2
                        tc = max(0.0, min(1.0, tc))
                        cx, cy = ax + tc * ux, ay + tc * uy

                        dx, dy = p[0] - cx, p[1] - cy
                        dist = math.hypot(dx, dy)

                        if dist < r and dist < min_d:
                            min_d = dist
                            best_col = (dist, k, j, cx, cy, ax, ay, bx, by)

                if best_col is not None:
                    dist, k, j, cx, cy, ax, ay, bx, by = best_col
                    lines_alive[k, j] = False
                    lines_broken += 1

                    dx, dy = p[0] - cx, p[1] - cy
                    if dist > 1e-4:
                        nx, ny = dx / dist, dy / dist
                    else:
                        ux, uy = bx - ax, by - ay
                        L = math.hypot(ux, uy)
                        nx, ny = -uy / L, ux / L
                        if nx * (p[0] - CX) + ny * (p[1] - CY) < 0:
                            nx, ny = -nx, -ny

                    p[0] = cx + nx * (r + 0.5)
                    p[1] = cy + ny * (r + 0.5)

                    vn = v[0] * nx + v[1] * ny
                    if vn < 0:
                        v[0] -= 2 * vn * nx
                        v[1] -= 2 * vn * ny
                        sp = math.hypot(v[0], v[1])
                        new_sp = min(sp * boost, max_speed)
                        if sp > 1e-4:
                            v *= new_sp / sp

                    A.note(t, lines_broken % 15, v=0.35, base=220)
                    A.pop(t, v=0.2)
                    burst(parts, cx, cy, ring_cols[k], 25, 450, rng)

                dist_center = math.hypot(p[0] - CX, p[1] - CY)
                if dist_center > r_out + 40:
                    escaped = True
                    escaped_f = f
                    A.chord(t, root=4, v=0.4)
                    E.finish(f, 2.5)

        if dry:
            f += 1
            continue

        img = cv_.frame()

        for k in range(n_rings):
            Rk = r_in + k * (r_out - r_in) / max(1, n_rings - 1)
            ang_base = rot_angles[k]
            da = TAU / sides
            col = ring_cols[k]

            for j in range(sides):
                if lines_alive[k, j]:
                    a1 = ang_base + j * da
                    a2 = ang_base + (j + 1) * da
                    ax, ay = CX + Rk * math.cos(a1), CY + Rk * math.sin(a1)
                    bx, by = CX + Rk * math.cos(a2), CY + Rk * math.sin(a2)
                    line(img, (ax, ay), (bx, by), col, 4)

        step_parts(img, parts)

        circle(cv_.trail, p[0], p[1], r * 0.8, (220, 220, 220))
        sp_curr = math.hypot(v[0], v[1])
        circle(img, p[0], p[1], r, WHITE)
        circle(img, p[0], p[1], r + 3, c0, 2)

        if text:
            title(img, l1, l2)
            caption(
                img,
                f"SPEED: {int(sp_curr)} px/s   LINES: {lines_broken}",
                1520,
                52,
                WHITE,
            )
            if escaped:
                caption(img, "MAX SPEED BREAKOUT!", 1610, 66, YELLOW)
            else:
                caption(img, sub, 1610, 48, GREY)

        V.write(img)
        f += 1

    return (
        (f / FPS if E.end is not None and f < E.maxf else 999)
        if V is None
        else V.close(A)
    )
