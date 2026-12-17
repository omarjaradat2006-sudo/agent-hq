"""Auto-built Bounce Theory template (2026-12-17), no Claude: written by Gemini from the YouTube board idea
youtube-2026-12-03-1: 'Bounce Theory: Shrinking Circle Marble Trap — 50 Marbles vs Decreasing Boundaries'. Passed autobuild.py safety + test render (32.08 s). """
from sims import *

def auto_shrinking_circle_marble_trap(
    path,
    seed=1,
    text=True,
    dry=False,
    n_marbles=50,
    r_marble=13,
    shrink_speed=13.5,
    c0=(50, 205, 255),
    c1=(245, 160, 50),
    c2=(75, 75, 240),
    l1="SHRINKING MARBLE TRAP",
    l2="50 MARBLES VS RING",
    sub="Which marble will survive?"
):
    rng = np.random.default_rng(seed)
    A = Audio()
    V = None if dry else Video(path)
    cv_ = Canvas(0.84)
    E = Ender(38)

    R0 = 435.0
    R = R0
    p = np.zeros((n_marbles, 2), dtype=np.float64)
    v = np.zeros((n_marbles, 2), dtype=np.float64)
    cols = [hue(k / n_marbles, s=0.85, v=1.0) for k in range(n_marbles)]
    alive = [True] * n_marbles

    placed = 0
    attempts = 0
    while placed < n_marbles and attempts < 3000:
        attempts += 1
        ang = rng.uniform(0, TAU)
        rad = rng.uniform(0, R0 - r_marble - 25)
        pt = np.array([CX + rad * math.cos(ang), CY + rad * math.sin(ang)])
        ok = True
        for k in range(placed):
            if math.hypot(*(pt - p[k])) < 2 * r_marble + 4:
                ok = False
                break
        if ok:
            p[placed] = pt
            spd = rng.uniform(180, 320)
            v_ang = rng.uniform(0, TAU)
            v[placed] = [spd * math.cos(v_ang), spd * math.sin(v_ang)]
            placed += 1

    for k in range(placed, n_marbles):
        ang = rng.uniform(0, TAU)
        rad = rng.uniform(0, R0 - r_marble - 25)
        p[k] = [CX + rad * math.cos(ang), CY + rad * math.sin(ang)]
        spd = rng.uniform(180, 320)
        v_ang = rng.uniform(0, TAU)
        v[k] = [spd * math.cos(v_ang), spd * math.sin(v_ang)]

    winner_id = None
    win_gap_ang = 0.0
    last_sound_t = -1.0
    parts = []
    f = 0

    while not E.done(f):
        t = f / FPS
        for _ in range(SUB):
            if winner_id is None:
                R = max(r_marble + 15.0, R0 - shrink_speed * t)

            for k in range(n_marbles):
                if not alive[k]:
                    continue
                v[k][1] += 120.0 * DT
                p[k] += v[k] * DT

                if winner_id == k:
                    continue

                d = p[k] - np.array([CX, CY])
                dist = math.hypot(d[0], d[1])
                max_d = R - r_marble
                if dist > max_d and dist > 1e-5:
                    n_vec = d / dist
                    p[k] = np.array([CX, CY]) + n_vec * max_d
                    vn = np.dot(v[k], n_vec)
                    if vn > 0:
                        v[k] -= 1.85 * vn * n_vec
                        v[k] -= n_vec * (shrink_speed * 1.2)
                    if t - last_sound_t > 0.05:
                        A.note(t, k % 12, v=0.15, d=0.15)
                        last_sound_t = t

            for i in range(n_marbles):
                if not alive[i]:
                    continue
                for j in range(i + 1, n_marbles):
                    if not alive[j]:
                        continue
                    d = p[j] - p[i]
                    dist = math.hypot(d[0], d[1])
                    min_dist = 2 * r_marble
                    if dist < min_dist and dist > 1e-5:
                        n_vec = d / dist
                        overlap = min_dist - dist
                        p[i] -= n_vec * (overlap * 0.5)
                        p[j] += n_vec * (overlap * 0.5)
                        v_rel = np.dot(v[j] - v[i], n_vec)
                        if v_rel < 0:
                            impulse = 0.9 * v_rel * n_vec
                            v[i] += impulse
                            v[j] -= impulse

            num_alive = sum(alive)
            if winner_id is None and num_alive > 1:
                eff_area = num_alive * math.pi * (r_marble * 1.15) ** 2 * 1.15
                ring_area = math.pi * max(5.0, R - r_marble) ** 2
                if eff_area > ring_area:
                    furthest_k = -1
                    max_dist = -1.0
                    for k in range(n_marbles):
                        if alive[k]:
                            d_c = math.hypot(p[k][0] - CX, p[k][1] - CY)
                            if d_c > max_dist:
                                max_dist = d_c
                                furthest_k = k
                    if furthest_k != -1:
                        alive[furthest_k] = False
                        burst(parts, p[furthest_k][0], p[furthest_k][1], cols[furthest_k], 25, 400, rng)
                        A.pop(t, v=0.3)
                        A.note(t, 14 + furthest_k % 10, v=0.25, d=0.2)
                        num_alive -= 1

            if winner_id is None and num_alive == 1:
                for k in range(n_marbles):
                    if alive[k]:
                        winner_id = k
                        break
                win_gap_ang = math.atan2(p[winner_id][1] - CY, p[winner_id][0] - CX)
                burst(parts, p[winner_id][0], p[winner_id][1], c0, 45, 650, rng)
                A.chord(t, root=4, v=0.45)
                E.finish(f, hold=2.5)

            if winner_id is not None:
                esc_dir = np.array([math.cos(win_gap_ang), math.sin(win_gap_ang)])
                v[winner_id] += esc_dir * 900.0 * DT

        if dry:
            f += 1
            continue

        img = cv_.frame()
        th = 8
        ring_col = hue(0.55 - 0.5 * (R0 - R) / R0)
        if winner_id is not None:
            ring(img, CX, CY, R, c0, th, win_gap_ang, gap=1.3)
        else:
            ring(img, CX, CY, R, ring_col, th)

        step_parts(img, parts)

        for k in range(n_marbles):
            if alive[k]:
                circle(cv_.trail, p[k][0], p[k][1], r_marble * 0.8, cols[k])
                circle(img, p[k][0], p[k][1], r_marble, cols[k])
                circle(img, p[k][0] - r_marble * 0.3, p[k][1] - r_marble * 0.3, r_marble * 0.35, WHITE)

        if text:
            title(img, l1, l2)
            num_a = sum(alive)
            if winner_id is not None:
                caption(img, f"MARBLE #{winner_id + 1} ESCAPED THE TRAP!", 1530, 56, YELLOW)
                caption(img, "WINNER!", 1610, 70, WHITE)
            else:
                caption(img, f"MARBLES ALIVE: {num_a} / {n_marbles}", 1530, 56, WHITE)
                caption(img, sub, 1610, 46, GREY)

        V.write(img)
        f += 1

    return (f / FPS if E.end is not None and f < E.maxf else 999.0) if dry else V.close(A)
