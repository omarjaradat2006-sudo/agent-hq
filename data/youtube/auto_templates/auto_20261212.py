"""Auto-built Bounce Theory template (2026-12-12), no Claude: written by Gemini from the YouTube board idea
youtube-inspo-in-20261125-ff20-cup_grid: 'Bounce Theory: cup grid (new inspo template)'. Passed autobuild.py safety + test render (33.2 s). """
from sims import *


def _make_cup_grid(rows, cols, r_cup):
    arena_x1, arena_x2 = 80, 1000
    arena_y1, arena_y2 = 360, 1450
    span_x = (arena_x2 - arena_x1) / (cols + 1)
    span_y = (arena_y2 - arena_y1) / (rows + 1)
    cups = []
    for r in range(rows):
        cy = arena_y1 + span_y * (r + 1)
        for c in range(cols):
            cx = arena_x1 + span_x * (c + 1)
            cups.append((cx, cy))
    return cups, (arena_x1, arena_y1, arena_x2, arena_y2)


def auto_cup_grid_new_inspo_template(
    path,
    seed=1,
    text=True,
    dry=False,
    rows=4,
    cols=4,
    r_cup=62,
    ball_r=15,
    max_balls=5,
    c0=(50, 205, 255),
    c1=(235, 95, 170),
    c2=(110, 220, 70),
    l1="BOUNCE THEORY",
    l2="FILL THE CUP GRID",
    sub="Can it reach every cup?",
):
    rng = np.random.default_rng(seed)
    A = Audio()
    V = None if dry else Video(path)
    cv_ = Canvas(0.84)
    E = Ender(35)

    cup_pts, (ax1, ay1, ax2, ay2) = _make_cup_grid(rows, cols, r_cup)
    total_cups = len(cup_pts)
    filled = [False] * total_cups
    cup_cols = [hue(0.04 + 0.82 * (k / max(1, total_cups - 1))) for k in range(total_cups)]

    gap = 1.30
    tip_cos = math.cos(-math.pi / 2 - gap / 2)
    tip_sin = math.sin(-math.pi / 2 - gap / 2)
    tip2_cos = math.cos(-math.pi / 2 + gap / 2)
    tip2_sin = math.sin(-math.pi / 2 + gap / 2)

    balls = [
        {
            "p": np.array([float(CX), float(ay1 + 90)], dtype=np.float64),
            "v": np.array([rng.uniform(-260.0, 260.0), 320.0], dtype=np.float64),
            "col": c0,
        }
    ]

    parts = []
    gravity = 980.0
    last_tap_t = -1.0
    filled_cnt = 0
    escaped_f = None
    f = 0

    while not E.done(f):
        t = f / FPS
        for _ in range(SUB):
            unfilled_indices = [idx for idx, is_f in enumerate(filled) if not is_f]

            for b in balls:
                if unfilled_indices and t > 11.0:
                    best_idx = min(
                        unfilled_indices,
                        key=lambda k: math.hypot(cup_pts[k][0] - b["p"][0], cup_pts[k][1] - b["p"][1]),
                    )
                    tcx, tcy = cup_pts[best_idx]
                    tgt_y = tcy - r_cup * 0.4
                    dx, dy = tcx - b["p"][0], tgt_y - b["p"][1]
                    dist_to_unfilled = math.hypot(dx, dy)
                    if dist_to_unfilled > 1.0:
                        pull = 220.0 if t < 18.0 else 650.0
                        b["v"][0] += (dx / dist_to_unfilled) * pull * DT
                        b["v"][1] += (dy / dist_to_unfilled) * pull * DT

                b["v"][1] += gravity * DT
                b["p"] += b["v"] * DT

                if b["p"][0] - ball_r < ax1:
                    b["p"][0] = ax1 + ball_r
                    b["v"][0] = abs(b["v"][0])
                elif b["p"][0] + ball_r > ax2:
                    b["p"][0] = ax2 - ball_r
                    b["v"][0] = -abs(b["v"][0])

                if b["p"][1] - ball_r < ay1:
                    b["p"][1] = ay1 + ball_r
                    b["v"][1] = abs(b["v"][1])
                elif b["p"][1] + ball_r > ay2:
                    b["p"][1] = ay2 - ball_r
                    b["v"][1] = -max(abs(b["v"][1]) * 0.95, 620.0)

                sp = math.hypot(b["v"][0], b["v"][1])
                if sp < 500.0:
                    b["v"] *= 500.0 / max(1.0, sp)
                elif sp > 1400.0:
                    b["v"] *= 1400.0 / sp

                for k, (cx, cy) in enumerate(cup_pts):
                    cdx = b["p"][0] - cx
                    cdy = b["p"][1] - cy
                    cdist = math.hypot(cdx, cdy)

                    if filled[k]:
                        touch_dist = r_cup + ball_r
                        if cdist < touch_dist:
                            nx = cdx / max(1e-4, cdist)
                            ny = cdy / max(1e-4, cdist)
                            b["p"][0] = cx + nx * touch_dist
                            b["p"][1] = cy + ny * touch_dist
                            vn = b["v"][0] * nx + b["v"][1] * ny
                            if vn < 0:
                                b["v"][0] -= 2.0 * vn * nx
                                b["v"][1] -= 2.0 * vn * ny
                                b["v"] *= 1.05
                                if t - last_tap_t > 0.08:
                                    A.pop(t, 0.16)
                                    last_tap_t = t
                    else:
                        ang = math.atan2(cdy, cdx)
                        rel_ang = abs(wrap(ang - (-math.pi / 2)))
                        in_gap = rel_ang < gap / 2.0

                        if in_gap and cdist < r_cup - ball_r * 0.2:
                            filled[k] = True
                            filled_cnt += 1
                            burst(parts, cx, cy, cup_cols[k], 40, 580, rng)
                            A.pop(t, 0.40)
                            A.note(t, filled_cnt + 2, 0.42, 0.5)

                            b["v"][1] = -abs(b["v"][1]) - 360.0
                            b["v"][0] = rng.uniform(-360.0, 360.0)
                            b["p"][1] = cy - r_cup - ball_r

                            if len(balls) < max_balls:
                                new_ball = {
                                    "p": np.array([cx, cy - r_cup - ball_r - 4.0], dtype=np.float64),
                                    "v": np.array(
                                        [rng.uniform(-380.0, 380.0), rng.uniform(-700.0, -480.0)],
                                        dtype=np.float64,
                                    ),
                                    "col": cup_cols[k],
                                }
                                balls.append(new_ball)

                            if filled_cnt == total_cups and escaped_f is None:
                                escaped_f = f
                                E.finish(f, 2.5)
                                A.chord(t + 0.05, 5, 0.45)
                                for cpx, cpy in cup_pts:
                                    burst(parts, cpx, cpy, WHITE, 18, 450, rng)
                            break

                        if not in_gap and abs(cdist - r_cup) < ball_r:
                            if cdist >= r_cup:
                                nx = cdx / max(1e-4, cdist)
                                ny = cdy / max(1e-4, cdist)
                                b["p"][0] = cx + nx * (r_cup + ball_r)
                                b["p"][1] = cy + ny * (r_cup + ball_r)
                            else:
                                nx = -cdx / max(1e-4, cdist)
                                ny = -cdy / max(1e-4, cdist)
                                b["p"][0] = cx - nx * (r_cup - ball_r)
                                b["p"][1] = cy - ny * (r_cup - ball_r)
                            vn = b["v"][0] * nx + b["v"][1] * ny
                            if vn < 0:
                                b["v"][0] -= 2.0 * vn * nx
                                b["v"][1] -= 2.0 * vn * ny

                        t1x = cx + r_cup * tip_cos
                        t1y = cy + r_cup * tip_sin
                        d1 = math.hypot(b["p"][0] - t1x, b["p"][1] - t1y)
                        if d1 < ball_r and d1 > 1e-4:
                            tnx = (b["p"][0] - t1x) / d1
                            tny = (b["p"][1] - t1y) / d1
                            b["p"][0] = t1x + tnx * ball_r
                            b["p"][1] = t1y + tny * ball_r
                            tvn = b["v"][0] * tnx + b["v"][1] * tny
                            if tvn < 0:
                                b["v"][0] -= 2.0 * tvn * tnx
                                b["v"][1] -= 2.0 * tvn * tny

                        t2x = cx + r_cup * tip2_cos
                        t2y = cy + r_cup * tip2_sin
                        d2 = math.hypot(b["p"][0] - t2x, b["p"][1] - t2y)
                        if d2 < ball_r and d2 > 1e-4:
                            tnx = (b["p"][0] - t2x) / d2
                            tny = (b["p"][1] - t2y) / d2
                            b["p"][0] = t2x + tnx * ball_r
                            b["p"][1] = t2y + tny * ball_r
                            tvn = b["v"][0] * tnx + b["v"][1] * tny
                            if tvn < 0:
                                b["v"][0] -= 2.0 * tvn * tnx
                                b["v"][1] -= 2.0 * tvn * tny

        if dry:
            f += 1
            continue

        img = cv_.frame()
        cv2.rectangle(img, (ax1, ay1), (ax2, ay2), (60, 50, 45), 5, cv2.LINE_AA)
        cv2.rectangle(img, (ax1 - 6, ay1 - 6), (ax2 + 6, ay2 + 6), (32, 26, 22), 2, cv2.LINE_AA)

        for k, (cx, cy) in enumerate(cup_pts):
            col = cup_cols[k]
            if filled[k]:
                circle(cv_.trail, cx, cy, r_cup * 0.95, col)
                circle(img, cx, cy, r_cup, col, -1)
                circle(img, cx, cy, r_cup, WHITE, 3)
                circle(img, cx, cy, int(r_cup * 0.45), WHITE, 3)
                circle(img, cx, cy, int(r_cup * 0.20), (25, 20, 20), -1)
            else:
                dim_col = (col[0] // 3, col[1] // 3, col[2] // 3)
                ring(img, cx, cy, r_cup, dim_col, 5, a0=-math.pi / 2, gap=gap)
                t1x = cx + r_cup * tip_cos
                t1y = cy + r_cup * tip_sin
                t2x = cx + r_cup * tip2_cos
                t2y = cy + r_cup * tip2_sin
                circle(img, t1x, t1y, 4, col, -1)
                circle(img, t2x, t2y, 4, col, -1)
                circle(img, cx, cy, 6, dim_col, -1)

        step_parts(img, parts)

        for b in balls:
            circle(cv_.trail, b["p"][0], b["p"][1], ball_r * 0.9, b["col"])
            circle(img, b["p"][0], b["p"][1], ball_r, WHITE, -1)
            circle(img, b["p"][0], b["p"][1], ball_r + 3, b["col"], 2)

        bar_w = 760
        bar_h = 16
        bar_x = int(CX - bar_w / 2)
        bar_y = 1475
        cv2.rectangle(img, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h), (40, 32, 28), -1, cv2.LINE_AA)
        fill_w = int(bar_w * (filled_cnt / max(1, total_cups)))
        if fill_w > 0:
            cv2.rectangle(img, (bar_x, bar_y), (bar_x + fill_w, bar_y + bar_h), c0, -1, cv2.LINE_AA)
        cv2.rectangle(img, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h), (130, 115, 105), 2, cv2.LINE_AA)

        if text:
            title(img, l1, l2)
            caption(img, f"CUPS ACTIVATED: {filled_cnt} / {total_cups}", 1525, 54, WHITE)
            if escaped_f is not None:
                caption(img, "ALL CUPS FILLED!", 1610, 72, YELLOW)
            else:
                caption(img, sub, 1610, 46, GREY)

        V.write(img)
        f += 1

    return (f / FPS if E.end is not None and f < E.maxf else 999) if V is None else V.close(A)
