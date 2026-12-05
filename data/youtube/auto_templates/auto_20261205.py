"""Auto-built Bounce Theory template (2026-12-05), no Claude: written by Gemini from the YouTube board idea
youtube-inspo-in-20261125-psvg: 'Bounce Theory: How an ATM reads your card'. Passed autobuild.py safety + test render (19.0 s). """
from sims import *

def _draw_rounded_rect(img, pt1, pt2, color, radius=12, thickness=-1):
    x1, y1 = int(pt1[0]), int(pt1[1])
    x2, y2 = int(pt2[0]), int(pt2[1])
    r = min(radius, abs(x2 - x1) // 2, abs(y2 - y1) // 2)
    if r <= 0:
        cv2.rectangle(img, (x1, y1), (x2, y2), color, thickness)
        return
    if thickness == -1:
        cv2.rectangle(img, (x1 + r, y1), (x2 - r, y2), color, -1)
        cv2.rectangle(img, (x1, y1 + r), (x2, y2 - r), color, -1)
        cv2.circle(img, (x1 + r, y1 + r), r, color, -1)
        cv2.circle(img, (x2 - r, y1 + r), r, color, -1)
        cv2.circle(img, (x1 + r, y2 - r), r, color, -1)
        cv2.circle(img, (x2 - r, y2 - r), r, color, -1)
    else:
        cv2.line(img, (x1 + r, y1), (x2 - r, y1), color, thickness)
        cv2.line(img, (x1 + r, y2), (x2 - r, y2), color, thickness)
        cv2.line(img, (x1, y1 + r), (x1, y2 - r), color, thickness)
        cv2.line(img, (x2, y1 + r), (x2, y2 - r), color, thickness)
        cv2.ellipse(img, (x1 + r, y1 + r), (r, r), 180, 0, 90, color, thickness)
        cv2.ellipse(img, (x2 - r, y1 + r), (r, r), 270, 0, 90, color, thickness)
        cv2.ellipse(img, (x1 + r, y2 - r), (r, r), 90, 0, 90, color, thickness)
        cv2.ellipse(img, (x2 - r, y2 - r), (r, r), 0, 0, 90, color, thickness)

def auto_how_atm_reads_your_card(
    path,
    seed=1,
    text=True,
    dry=False,
    speed=150.0,
    read_secs=7.5,
    num_bits=3,
    c0=(60, 205, 255),
    c1=(45, 40, 35),
    c2=(110, 220, 70),
    l1="HOW AN ATM READS",
    l2="YOUR CARD CHIP",
    sub="EMV Microchip Handshake..."
):
    rng = np.random.default_rng(seed)
    A = Audio()
    V = None if dry else Video(path)
    cv_ = Canvas(0.86)
    E = Ender(40)

    card_names = [
        "TITANIUM NOIR", "SAPPHIRE ELITE", "OBSIDIAN BLACK",
        "NEO GOLD CARD", "CHRONO VAULT", "QUANTUM PLATINUM"
    ]
    card_title = card_names[seed % len(card_names)]
    is_approved = (seed % 6 != 0)

    bx1, by1 = 170.0, 560.0
    bx2, by2 = 910.0, 1260.0
    cy_box = (by1 + by2) / 2.0

    pad_xs = np.array([290.0, 290.0, 290.0, 290.0, 790.0, 790.0, 790.0, 790.0])
    pad_ys = np.array([660.0, 810.0, 960.0, 1110.0, 660.0, 810.0, 960.0, 1110.0])
    pad_r = 46.0
    pad_labels = ["VCC", "RST", "CLK", "GND", "VPP", "I/O", "RFU", "CRYPT"]
    pad_cols = [
        (65, 85, 245), (60, 205, 255), (225, 220, 60), (170, 170, 170),
        (235, 95, 170), (110, 220, 70), (245, 160, 50), (60, 205, 255)
    ]
    pad_charge = np.zeros(8, dtype=np.float32)
    pad_hit_t = np.full(8, -10.0, dtype=np.float32)

    core_r = 58.0
    core_ang = 0.0

    num_bits = max(2, min(5, int(num_bits)))
    bp = np.zeros((num_bits, 2), dtype=np.float32)
    bv = np.zeros((num_bits, 2), dtype=np.float32)
    br = 16.0
    active_bits = False

    for k in range(num_bits):
        ang_k = k * (TAU / num_bits) + rng.uniform(-0.2, 0.2)
        bp[k] = [CX, cy_box]
        bv[k] = [math.cos(ang_k) * 650.0, math.sin(ang_k) * 650.0]

    parts = []
    card_y = -300.0
    card_target_y = 350.0
    latched = False
    payoff_done = False

    last_sound_t = -1.0
    f = 0

    while not E.done(f):
        t = f / FPS

        # Card insertion animation
        if card_y < card_target_y:
            card_y = min(card_target_y, card_y + speed * (1.0 / FPS))
            if card_y >= card_target_y and not latched:
                latched = True
                A.pop(t, 0.4)
                A.note(t + 0.15, 8, 0.35, 0.25)

        read_started = (t >= 2.4)
        if read_started and not active_bits:
            active_bits = True
            for k in range(num_bits):
                bp[k] = [CX + rng.uniform(-10, 10), cy_box + rng.uniform(-10, 10)]

        # Physics sub-stepping
        for _ in range(SUB):
            core_ang += 1.8 * DT
            if active_bits and t < 15.0:
                # Background trickle ensures guaranteed finish near 14.5s
                pad_charge = np.minimum(1.0, pad_charge + (0.075 / read_secs) * DT)

                for k in range(num_bits):
                    bp[k] += bv[k] * DT

                    # Outer chamber bounds
                    if bp[k][0] - br < bx1:
                        bp[k][0] = bx1 + br; bv[k][0] = -bv[k][0]
                    elif bp[k][0] + br > bx2:
                        bp[k][0] = bx2 - br; bv[k][0] = -bv[k][0]
                    if bp[k][1] - br < by1:
                        bp[k][1] = by1 + br; bv[k][1] = -bv[k][1]
                    elif bp[k][1] + br > by2:
                        bp[k][1] = by2 - br; bv[k][1] = -bv[k][1]

                    # Pads collisions
                    for i in range(8):
                        dx = bp[k][0] - pad_xs[i]
                        dy = bp[k][1] - pad_ys[i]
                        dist = math.hypot(dx, dy)
                        min_d = pad_r + br
                        if dist < min_d and dist > 1e-4:
                            nx, ny = dx / dist, dy / dist
                            bp[k][0] = pad_xs[i] + nx * min_d
                            bp[k][1] = pad_ys[i] + ny * min_d
                            vn = bv[k][0] * nx + bv[k][1] * ny
                            if vn < 0:
                                bv[k][0] -= 2.0 * vn * nx
                                bv[k][1] -= 2.0 * vn * ny
                                pad_charge[i] = min(1.0, pad_charge[i] + 0.12)
                                pad_hit_t[i] = t
                                burst(parts, pad_xs[i], pad_ys[i], pad_cols[i], 12, 340, rng)
                                if t - last_sound_t > 0.05:
                                    A.note(t, 4 + (i % 6) * 2, 0.32, 0.2)
                                    last_sound_t = t

                    # Center core collision
                    dx = bp[k][0] - CX
                    dy = bp[k][1] - cy_box
                    dist = math.hypot(dx, dy)
                    min_d = core_r + br
                    if dist < min_d and dist > 1e-4:
                        nx, ny = dx / dist, dy / dist
                        bp[k][0] = CX + nx * min_d
                        bp[k][1] = cy_box + ny * min_d
                        vn = bv[k][0] * nx + bv[k][1] * ny
                        if vn < 0:
                            bv[k][0] -= 2.0 * vn * nx
                            bv[k][1] -= 2.0 * vn * ny
                            burst(parts, CX + nx * core_r, cy_box + ny * core_r, c0, 8, 260, rng)
                            if t - last_sound_t > 0.05:
                                A.pop(t, 0.22)
                                last_sound_t = t

                    # Speed regulation
                    sp = math.hypot(bv[k][0], bv[k][1])
                    if sp < 550.0:
                        bv[k] *= 550.0 / max(1e-4, sp)
                    elif sp > 920.0:
                        bv[k] *= 920.0 / sp

                # Bit-to-bit interaction
                for j in range(num_bits):
                    for m in range(j + 1, num_bits):
                        dx = bp[m][0] - bp[j][0]
                        dy = bp[m][1] - bp[j][1]
                        d = math.hypot(dx, dy)
                        if 0 < d < 2.0 * br:
                            nx, ny = dx / d, dy / d
                            overlap = 2.0 * br - d
                            bp[j] -= np.array([nx, ny], dtype=np.float32) * (overlap * 0.5)
                            bp[m] += np.array([nx, ny], dtype=np.float32) * (overlap * 0.5)
                            vn = (bv[j][0] - bv[m][0]) * nx + (bv[j][1] - bv[m][1]) * ny
                            if vn > 0:
                                bv[j] -= vn * np.array([nx, ny], dtype=np.float32)
                                bv[m] += vn * np.array([nx, ny], dtype=np.float32)

        # Trigger payoff outcome
        if t >= 15.0 and not payoff_done:
            payoff_done = True
            if is_approved:
                A.chord(t, 7, 0.4)
                burst(parts, CX, cy_box, c2, 70, 720, rng)
                burst(parts, CX, cy_box, c0, 45, 520, rng)
            else:
                A.tone(t, 130.0, 0.45, 0.8, kind="pop")
                A.note(t + 0.15, 1, 0.4, 0.6)
                burst(parts, CX, cy_box, (70, 70, 240), 65, 680, rng)
            E.finish(f, 4.0)

        if dry:
            f += 1
            continue

        img = cv_.frame()

        # ATM Slot housing
        cv2.rectangle(img, (140, 240), (940, 390), (30, 26, 24), -1)
        cv2.rectangle(img, (180, 310), (900, 350), (10, 8, 7), -1)
        cv2.rectangle(img, (180, 310), (900, 350), (70, 65, 60), 3)

        # Inserted card
        card_w, card_h = 600, 380
        cx1, cy1_c = int(CX - card_w / 2), int(card_y - card_h / 2)
        cx2, cy2_c = int(CX + card_w / 2), int(card_y + card_h / 2)
        _draw_rounded_rect(img, (cx1, cy1_c), (cx2, cy2_c), c1, radius=24, thickness=-1)
        _draw_rounded_rect(img, (cx1, cy1_c), (cx2, cy2_c), (90, 85, 80), radius=24, thickness=3)

        # Card chip graphic on the card body
        chip_x, chip_y = cx1 + 90, cy1_c + 120
        _draw_rounded_rect(img, (chip_x, chip_y), (chip_x + 90, chip_y + 70), (50, 180, 230), radius=8, thickness=-1)
        cv2.rectangle(img, (chip_x + 30, chip_y), (chip_x + 60, chip_y + 70), (30, 140, 180), 2)
        cv2.line(img, (chip_x, chip_y + 35), (chip_x + 90, chip_y + 35), (30, 140, 180), 2)

        # Microchip Chamber background
        _draw_rounded_rect(img, (bx1, by1), (bx2, by2), (24, 18, 16), radius=28, thickness=-1)
        _draw_rounded_rect(img, (bx1, by1), (bx2, by2), (75, 65, 55), radius=28, thickness=4)

        # Internal circuit traces
        for i in range(8):
            cv2.line(img, P(pad_xs[i], pad_ys[i]), P(CX, cy_box), (42, 35, 30), 2)
            charge_frac = pad_charge[i]
            if charge_frac > 0.05:
                lx = pad_xs[i] + (CX - pad_xs[i]) * charge_frac
                ly = pad_ys[i] + (cy_box - pad_ys[i]) * charge_frac
                cv2.line(img, P(pad_xs[i], pad_ys[i]), P(lx, ly), pad_cols[i], 3)

        # 8 EMV Contact pads
        for i in range(8):
            px, py = pad_xs[i], pad_ys[i]
            hit_flash = max(0.0, 1.0 - (t - pad_hit_t[i]) * 4.0)
            col_inner = (
                int(pad_cols[i][0] * (0.3 + 0.7 * pad_charge[i]) + hit_flash * 100),
                int(pad_cols[i][1] * (0.3 + 0.7 * pad_charge[i]) + hit_flash * 100),
                int(pad_cols[i][2] * (0.3 + 0.7 * pad_charge[i]) + hit_flash * 100),
            )
            circle(img, px, py, pad_r, col_inner, -1)
            circle(img, px, py, pad_r, (230, 230, 230) if hit_flash > 0.2 else pad_cols[i], 3)
            ring(img, px, py, pad_r + 6, pad_cols[i], 4, a0=-math.pi / 2, gap=max(0.1, TAU * (1.0 - pad_charge[i])))
            caption(img, pad_labels[i], int(py - 16), size=28, col=WHITE)

        # Center Cryptographic Core
        core_flash = (math.sin(t * 12.0) * 0.5 + 0.5) if payoff_done else 0.0
        core_col = c2 if (payoff_done and is_approved) else ((75, 75, 240) if (payoff_done and not is_approved) else c0)
        circle(img, CX, cy_box, core_r + core_flash * 12.0, core_col, 5)
        circle(img, CX, cy_box, core_r * 0.75, (38, 28, 22), -1)

        # Rotor blades inside core
        for b in range(4):
            ba = core_ang + b * (TAU / 4)
            rx = CX + math.cos(ba) * (core_r * 0.65)
            ry = cy_box + math.sin(ba) * (core_r * 0.65)
            cv2.line(img, P(CX, cy_box), P(rx, ry), core_col, 3)
        circle(img, CX, cy_box, 14, WHITE, -1)

        # Bouncing data bits
        if active_bits and not payoff_done:
            for k in range(num_bits):
                circle(cv_.trail, bp[k][0], bp[k][1], br * 0.85, (100, 180, 255))
                circle(img, bp[k][0], bp[k][1], br + 3, WHITE, 2)
                circle(img, bp[k][0], bp[k][1], br, (80, 220, 255), -1)

        step_parts(img, parts)

        # Text and status overlays
        if text:
            title(img, l1, l2)
            pct = int(min(100, np.mean(pad_charge) * 100))

            if not payoff_done:
                caption(img, f"CHIP AUTHENTICATION: {pct}%", 1520, 56, WHITE)
                if pct < 30:
                    status_str = "ALIGNING CONTACT PINS..."
                elif pct < 65:
                    status_str = "READING EMV CHIP CRYPTOGRAM..."
                elif pct < 95:
                    status_str = "VERIFYING PIN HASH & LIMITS..."
                else:
                    status_str = "FINALIZING CARD HANDSHAKE..."
                caption(img, status_str, 1600, 44, c0)
            else:
                if is_approved:
                    caption(img, "TRANSACTION APPROVED", 1520, 66, c2)
                    caption(img, "$500 DISPENSED · TAKE CARD", 1610, 48, WHITE)
                else:
                    caption(img, "TRANSACTION DECLINED", 1520, 66, (75, 75, 240))
                    caption(img, "INSUFFICIENT FUNDS · CARD RETURNED", 1610, 46, WHITE)

        V.write(img)
        f += 1

    return (f / FPS if E.end is not None and f < E.maxf else 999) if V is None else V.close(A)
