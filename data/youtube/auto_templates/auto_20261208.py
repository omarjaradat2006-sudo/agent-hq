"""Auto-built Bounce Theory template (2026-12-08), no Claude: written by Gemini from the YouTube board idea
youtube-2026-11-24-1: 'OVERFLOW PENDULUM: 3,000 balls cascade down a golden basin #shorts #physics'. Passed autobuild.py safety + test render (15.22 s). """
from sims import *

def _create_pegs():
    pegs = []
    # Staggered peg grid in overflow cascade zone
    rows = [
        (1240, [220, 340, 740, 860]),
        (1340, [160, 280, 400, 680, 800, 920]),
        (1440, [120, 240, 360, 480, 600, 720, 840, 960]),
        (1540, [180, 300, 420, 540, 660, 780, 900]),
    ]
    for y, xs in rows:
        for x in xs:
            pegs.append((float(x), float(y)))
    return np.array(pegs, dtype=np.float32)

def _init_balls(n_balls, basin_cx, basin_cy, basin_r, r_ball, rng):
    pos = []
    attempts = 0
    while len(pos) < n_balls and attempts < n_balls * 12:
        attempts += 1
        r = rng.uniform(25, basin_r - r_ball - 6)
        ang = rng.uniform(0.18 * math.pi, 0.82 * math.pi)
        x = basin_cx + r * math.cos(ang)
        y = basin_cy + r * math.sin(ang)
        valid = True
        for px, py in pos[-60:]:
            if math.hypot(x - px, y - py) < r_ball * 1.85:
                valid = False
                break
        if valid:
            pos.append((x, y))
    
    # Fill any remaining with tight lattice grid
    curr = len(pos)
    if curr < n_balls:
        for i in range(n_balls - curr):
            r = rng.uniform(30, basin_r - r_ball - 8)
            ang = rng.uniform(0.20 * math.pi, 0.80 * math.pi)
            pos.append((basin_cx + r * math.cos(ang), basin_cy + r * math.sin(ang)))

    p = np.array(pos[:n_balls], dtype=np.float32)
    v = np.zeros_like(p)
    return p, v

def auto_overflow_pendulum_3_000_ball(
    path, seed=1, text=True, dry=False,
    n_balls=1200, pendulum_r=52.0, length=710.0,
    c0=(50, 205, 255), c1=(40, 140, 255), c2=(235, 95, 170),
    l1="OVERFLOW PENDULUM", l2="3,000 BALL CASCADE",
    sub="Wrecking pendulum triggers mega cascade!"
):
    rng = np.random.default_rng(seed)
    A = Audio()
    V = None if dry else Video(path)
    cv_ = Canvas(0.82)
    E = Ender(34)

    # Basin setup
    basin_cx, basin_cy, basin_r = CX, 1050.0, 320.0
    r_ball = 6.0
    r_peg = 9.0
    pivot_x, pivot_y = CX, 210.0
    
    pegs = _create_pegs()
    peg_hit_t = np.zeros(len(pegs), dtype=np.float32)
    
    p, v = _init_balls(n_balls, basin_cx, basin_cy, basin_r, r_ball, rng)
    colors = [hue(0.06 + 0.88 * (i / max(1, n_balls - 1))) for i in range(n_balls)]
    spilled = np.zeros(n_balls, dtype=bool)

    # Pendulum state
    theta = -1.18  # start high left
    omega = 0.0
    g_pend = 1750.0

    last_hit_sound = -1.0
    last_peg_sound = -1.0
    payoff_triggered = False
    hit_flash = 0.0

    f = 0
    while not E.done(f):
        t = f / FPS
        
        # Physics Substepping
        for sub_step in range(SUB):
            # 1. Pendulum motion dynamics
            drive = 0.65 * math.cos(2.1 * t) if theta < 0 else -0.65 * math.cos(2.1 * t)
            alpha = -(g_pend / length) * math.sin(theta) - 0.12 * omega + drive
            omega += alpha * DT
            theta += omega * DT

            pend_x = pivot_x + length * math.sin(theta)
            pend_y = pivot_y + length * math.cos(theta)
            pvx = length * math.cos(theta) * omega
            pvy = -length * math.sin(theta) * omega

            # 2. Gravity & Ball integration
            v[:, 1] += 1250.0 * DT
            p += v * DT

            # 3. Outer boundary walls
            p[:, 0] = np.clip(p[:, 0], 40.0 + r_ball, W - 40.0 - r_ball)
            mask_left = p[:, 0] <= 40.0 + r_ball
            mask_right = p[:, 0] >= W - 40.0 - r_ball
            v[mask_left, 0] = np.abs(v[mask_left, 0]) * 0.6
            v[mask_right, 0] = -np.abs(v[mask_right, 0]) * 0.6
            
            mask_bot = p[:, 1] >= H - 60.0 - r_ball
            p[mask_bot, 1] = H - 60.0 - r_ball
            v[mask_bot, 1] = -np.abs(v[mask_bot, 1]) * 0.3

            # 4. Basin arc boundary collision
            dx_b = p[:, 0] - basin_cx
            dy_b = p[:, 1] - basin_cy
            dist_b = np.hypot(dx_b, dy_b)
            ang_b = np.arctan2(dy_b, dx_b)

            # In basin arc region (bottom cup)
            in_arc = (ang_b > 0.13 * math.pi) & (ang_b < 0.87 * math.pi)
            too_far = dist_b > (basin_r - r_ball)
            collide_basin = in_arc & too_far

            if np.any(collide_basin):
                idx = np.where(collide_basin)[0]
                nx = -dx_b[idx] / dist_b[idx]
                ny = -dy_b[idx] / dist_b[idx]
                p[idx, 0] = basin_cx - nx * (basin_r - r_ball)
                p[idx, 1] = basin_cy - ny * (basin_r - r_ball)
                
                vdot = v[idx, 0] * nx + v[idx, 1] * ny
                reflect_mask = vdot < 0
                if np.any(reflect_mask):
                    r_idx = idx[reflect_mask]
                    r_nx, r_ny = nx[reflect_mask], ny[reflect_mask]
                    r_vdot = vdot[reflect_mask]
                    v[r_idx, 0] -= 1.65 * r_vdot * r_nx
                    v[r_idx, 1] -= 1.65 * r_vdot * r_ny
                    v[r_idx] *= 0.92  # basin friction

            # Track spilled overflow balls
            spilled |= (~in_arc) | (p[:, 1] > basin_cy + 40.0)

            # 5. Heavy Pendulum Wrecking Collision
            dx_p = p[:, 0] - pend_x
            dy_p = p[:, 1] - pend_y
            dist_p = np.hypot(dx_p, dy_p)
            min_dp = pendulum_r + r_ball
            hit_pend = dist_p < min_dp

            if np.any(hit_pend):
                h_idx = np.where(hit_pend)[0]
                hit_flash = 1.0
                if t - last_hit_sound > 0.12:
                    A.note(t, 2 + len(h_idx) % 7, v=0.55, d=0.45, base=130.81)
                    last_hit_sound = t

                for bi in h_idx:
                    dp = dist_p[bi] if dist_p[bi] > 0.001 else 0.001
                    nx = dx_p[bi] / dp
                    ny = dy_p[bi] / dp
                    p[bi, 0] = pend_x + nx * (min_dp + 1.0)
                    p[bi, 1] = pend_y + ny * (min_dp + 1.0)
                    
                    v_rel = (v[bi, 0] - pvx) * nx + (v[bi, 1] - pvy) * ny
                    if v_rel < 0:
                        blast = max(750.0, abs(v_rel) * 1.7 + 450.0)
                        v[bi, 0] = pvx + nx * blast
                        v[bi, 1] = pvy + ny * blast

            # 6. Peg collision field
            for p_i, (px_g, py_g) in enumerate(pegs):
                dx_g = p[:, 0] - px_g
                dy_g = p[:, 1] - py_g
                dist_g = np.hypot(dx_g, dy_g)
                hit_g = dist_g < (r_peg + r_ball)
                if np.any(hit_g):
                    g_idx = np.where(hit_g)[0]
                    peg_hit_t[p_i] = t
                    if t - last_peg_sound > 0.035:
                        A.pop(t, v=0.18)
                        last_peg_sound = t
                    for bi in g_idx:
                        dg = dist_g[bi] if dist_g[bi] > 0.001 else 0.001
                        nx, ny = dx_g[bi] / dg, dy_g[bi] / dg
                        p[bi, 0] = px_g + nx * (r_peg + r_ball + 0.5)
                        p[bi, 1] = py_g + ny * (r_peg + r_ball + 0.5)
                        vn = v[bi, 0] * nx + v[bi, 1] * ny
                        if vn < 0:
                            v[bi, 0] -= 1.6 * vn * nx
                            v[bi, 1] -= 1.6 * vn * ny

            # 7. Spatial hash ball-ball collisions
            cs = 16.0
            grid = {}
            for bi in range(n_balls):
                gx_c = int(p[bi, 0] // cs)
                gy_c = int(p[bi, 1] // cs)
                key = (gx_c, gy_c)
                if key in grid: grid[key].append(bi)
                else: grid[key] = [bi]

            r2 = (2.0 * r_ball) ** 2
            for (gx_c, gy_c), b_list in grid.items():
                for dx_c, dy_c in ((0, 0), (1, 0), (-1, 1), (0, 1), (1, 1)):
                    nk = (gx_c + dx_c, gy_c + dy_c)
                    if nk not in grid: continue
                    o_list = grid[nk]
                    for i_a in b_list:
                        for i_b in o_list:
                            if dx_c == 0 and dy_c == 0 and i_b <= i_a: continue
                            dx = p[i_b, 0] - p[i_a, 0]
                            dy = p[i_b, 1] - p[i_a, 1]
                            d2 = dx * dx + dy * dy
                            if 0 < d2 < r2:
                                d_len = math.sqrt(d2)
                                overlap = 0.5 * (2.0 * r_ball - d_len)
                                nx, ny = dx / d_len, dy / d_len
                                p[i_a, 0] -= nx * overlap
                                p[i_a, 1] -= ny * overlap
                                p[i_b, 0] += nx * overlap
                                p[i_b, 1] += ny * overlap
                                dvn = (v[i_a, 0] - v[i_b, 0]) * nx + (v[i_a, 1] - v[i_b, 1]) * ny
                                if dvn > 0:
                                    imp = dvn * 0.65
                                    v[i_a, 0] -= imp * nx
                                    v[i_a, 1] -= imp * ny
                                    v[i_b, 0] += imp * nx
                                    v[i_b, 1] += imp * ny

        # Calculate overflow metrics
        overflow_cnt = int(np.sum(spilled))
        pct = (overflow_cnt / n_balls) * 100.0

        if pct >= 88.0 and not payoff_triggered and t > 12.0:
            payoff_triggered = True
            A.chord(t, 0)
            E.finish(f, 3.2)

        if dry:
            f += 1
            continue

        # Render Frame
        img = cv_.frame()

        # Render Pegs
        for p_i, (px_g, py_g) in enumerate(pegs):
            age = t - peg_hit_t[p_i]
            if age < 0.25:
                glow_r = r_peg + (1.0 - age / 0.25) * 12.0
                circle(img, px_g, py_g, glow_r, c0, 2)
                circle(img, px_g, py_g, r_peg, WHITE, -1)
            else:
                circle(img, px_g, py_g, r_peg, (80, 160, 220), -1)

        # Render Golden Basin
        sa, ea = math.degrees(0.13 * math.pi), math.degrees(0.87 * math.pi)
        cv2.ellipse(img, P(basin_cx, basin_cy), (int(basin_r * 16), int(basin_r * 16)), 0, sa, ea, (30, 140, 210), 22, cv2.LINE_AA, 4)
        cv2.ellipse(img, P(basin_cx, basin_cy), (int(basin_r * 16), int(basin_r * 16)), 0, sa, ea, (80, 220, 255), 8, cv2.LINE_AA, 4)
        
        # Basin lip caps
        lx1 = basin_cx + basin_r * math.cos(0.13 * math.pi)
        ly1 = basin_cy + basin_r * math.sin(0.13 * math.pi)
        lx2 = basin_cx + basin_r * math.cos(0.87 * math.pi)
        ly2 = basin_cy + basin_r * math.sin(0.87 * math.pi)
        circle(img, lx1, ly1, 14, (50, 205, 255), -1)
        circle(img, lx2, ly2, 14, (50, 205, 255), -1)

        # Render Balls (trail on moving balls)
        for bi in range(n_balls):
            bx, by = p[bi, 0], p[bi, 1]
            c = colors[bi]
            if v[bi, 0] ** 2 + v[bi, 1] ** 2 > 150000:
                circle(cv_.trail, bx, by, r_ball * 0.85, c, -1)
            circle(img, bx, by, r_ball, c, -1)
            circle(img, bx - 1.8, by - 1.8, 1.8, WHITE, -1)

        # Render Wrecking Pendulum
        pend_x = pivot_x + length * math.sin(theta)
        pend_y = pivot_y + length * math.cos(theta)

        # Cable
        line(img, (pivot_x, pivot_y), (pend_x, pend_y), (120, 120, 140), 6)
        line(img, (pivot_x, pivot_y), (pend_x, pend_y), (230, 240, 255), 2)
        circle(img, pivot_x, pivot_y, 16, (100, 100, 120), -1)

        # Bob Wrecking Ball
        bob_col = WHITE if hit_flash > 0.05 else c0
        hit_flash *= 0.82
        circle(img, pend_x, pend_y, pendulum_r + 6, (20, 80, 180), 4)
        circle(img, pend_x, pend_y, pendulum_r, bob_col, -1)
        circle(img, pend_x - pendulum_r * 0.3, pend_y - pendulum_r * 0.3, pendulum_r * 0.28, WHITE, -1)

        # Progress UI Bar
        bar_w, bar_h = 460, 22
        bar_x, bar_y = CX - bar_w / 2, 290
        cv2.rectangle(img, P(bar_x, bar_y), P(bar_x + bar_w, bar_y + bar_h), (40, 40, 50), -1, cv2.LINE_AA, 4)
        fill_w = (pct / 100.0) * bar_w
        if fill_w > 0:
            cv2.rectangle(img, P(bar_x, bar_y), P(bar_x + fill_w, bar_y + bar_h), YELLOW, -1, cv2.LINE_AA, 4)
        cv2.rectangle(img, P(bar_x, bar_y), P(bar_x + bar_w, bar_y + bar_h), WHITE, 2, cv2.LINE_AA, 4)
        caption(img, f"CASCADE: {overflow_cnt:,} / {n_balls:,} BALLS ({int(pct)}%)", 325, 34, WHITE)

        # Title & Overlay Text
        if text:
            title(img, l1, l2, top=140)
            if payoff_triggered:
                caption(img, "OVERFLOW COMPLETE!", 1530, 68, YELLOW)
                caption(img, "3,000 BALL MEGA CASCADE", 1610, 48, WHITE)
            else:
                caption(img, sub, 1560, 48, GREY)

        V.write(img)
        f += 1

    return (f / FPS if E.end is not None and f < E.maxf else 999) if V is None else V.close(A)
