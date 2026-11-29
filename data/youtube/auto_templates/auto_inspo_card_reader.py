from auto_bounce2 import *
"""Inspo in-20261125-psvg (Bounce Theory): inside an ATM card reader.

Top-down cutaway of a grey metal ATM reader. A hand pushes a debit card into the slot (beep), brass gears and rubber
rollers pull it along the track (gear whir), it stops against the contact block, gold spring pins drop onto the chip
(sparks + buzz), data pulses race along the glowing PCB traces and up the ribbon cable to the green LED screen
("READING CHIP" -> "CONTACTING BANK" -> "APPROVED", chime), then the rollers reverse and push the card back out (loops).
Step captions explain what really happens (rollers, pins, one-time chip code, bank check).

card_reader(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 22 s).
"""

CARD_COLS = [(25, 90, 210), (20, 20, 28), (150, 30, 60), (10, 120, 110), (110, 40, 180), (200, 120, 20)]
CARD_NAMES = ["DEBIT", "PLATINUM", "CASH CARD", "STUDENT", "GOLD", "TRAVEL"]
STEPS = ["1. ROLLERS GRAB THE CARD", "2. GOLD PINS PRESS THE CHIP", "3. CHIP MAKES A ONE-TIME CODE", "4. BANK CHECKS THE CODE"]


def _ease(u): u = min(1.0, max(0.0, u)); return u * u * (3 - 2 * u)


def _gear(c, x, y, r, teeth, ang, col=(205, 160, 60)):
    p = skia.Path(); n = teeth * 2
    for k in range(n * 2 + 1):
        a = ang + TAU * k / (n * 2); rr = r if (k // 2) % 2 == 0 else r * 0.84
        (p.moveTo if k == 0 else p.lineTo)(x + rr * math.cos(a), y + rr * math.sin(a))
    p.close()
    c.save(); c.translate(5, 8); c.drawPath(p, fill_paint((0, 0, 0), 90, blur=6)); c.restore()
    sh = skia.GradientShader.MakeRadial((x - r * 0.3, y - r * 0.3), r * 1.4, [rgb(mix(col, (255, 255, 255), 0.45)), rgb(col), rgb(mix(col, (0, 0, 0), 0.45))])
    c.drawPath(p, fill_paint(col, shader=sh)); c.drawPath(p, stroke_paint(mix(col, (0, 0, 0), 0.5), 2))
    c.drawCircle(x, y, r * 0.55, stroke_paint(mix(col, (0, 0, 0), 0.35), 3))
    for k in range(4):
        a = ang + k * TAU / 4; c.drawLine(x, y, x + r * 0.55 * math.cos(a), y + r * 0.55 * math.sin(a), stroke_paint(mix(col, (0, 0, 0), 0.3), 6))
    c.drawCircle(x, y, r * 0.16, fill_paint((60, 60, 66))); c.drawCircle(x, y, r * 0.16, stroke_paint((150, 150, 160), 2))


def _card(c, x, y, L, Hc, col, name, digits):
    """Card with its top-left at (x, y). Returns the chip centre."""
    r = skia.Rect(x, y, x + L, y + Hc)
    c.drawRoundRect(r.makeOffset(6, 10), 18, 18, fill_paint((0, 0, 0), 110, blur=10))
    sh = skia.GradientShader.MakeLinear([(x, y), (x + L, y + Hc)], [rgb(mix(col, (255, 255, 255), 0.25)), rgb(col), rgb(mix(col, (0, 0, 0), 0.4))])
    c.drawRoundRect(r, 18, 18, fill_paint(col, shader=sh))
    c.save(); c.clipRRect(skia.RRect.MakeRectXY(r, 18, 18), True)
    for k in range(5):
        c.drawCircle(x + L * 0.95, y + Hc * 1.1, 90 + k * 34, stroke_paint((255, 255, 255), 2, 28))
    c.restore()
    c.drawRoundRect(r, 18, 18, stroke_paint(mix(col, (255, 255, 255), 0.4), 2, 160))
    chx, chy, cw, chh = x + 46, y + 72, 58, 46
    csh = skia.GradientShader.MakeLinear([(chx, chy), (chx + cw, chy + chh)], [rgb((255, 230, 140)), rgb((215, 165, 50)), rgb((250, 210, 110))])
    c.drawRoundRect(skia.Rect(chx, chy, chx + cw, chy + chh), 8, 8, fill_paint((220, 170, 60), shader=csh))
    for yy in (chy + chh / 3, chy + chh * 2 / 3): c.drawLine(chx, yy, chx + cw, yy, stroke_paint((150, 105, 30), 1.6))
    c.drawLine(chx + cw / 2, chy, chx + cw / 2, chy + chh, stroke_paint((150, 105, 30), 1.6))
    w_ = E.text_w(name, 26); draw_text(c, name, x + L - 18 - w_, y + 44, 26, (255, 255, 255), stroke=0, shadow=False, align="left")
    draw_text(c, "••••  ••••  " + digits, x + 30, y + Hc - 30, 26, (235, 235, 245), stroke=0, shadow=False, align="left")
    return chx + cw / 2, chy + chh / 2


def _hand(c, x, y, a=255):
    skin, line = (232, 183, 150), (150, 100, 75)
    c.drawRoundRect(skia.Rect(x - 230, y - 70, x + 10, y + 95), 70, 70, fill_paint(skin, a))
    c.drawRoundRect(skia.Rect(x - 230, y - 70, x + 10, y + 95), 70, 70, stroke_paint(line, 3, a))
    c.drawRoundRect(skia.Rect(x - 40, y - 95, x + 50, y - 40), 28, 28, fill_paint(skin, a))      # thumb on top of the card
    c.drawRoundRect(skia.Rect(x - 40, y - 95, x + 50, y - 40), 28, 28, stroke_paint(line, 3, a))
    c.drawRoundRect(skia.Rect(x + 18, y - 88, x + 44, y - 50), 10, 10, fill_paint((250, 215, 200), a))


def card_reader(path, seed=1, text=True, dry=False, card=None, name=None, speed=150.0, outcome="approved", read_secs=6.5,
                l1="HOW AN ATM READS YOUR CARD", l2="INSIDE THE MACHINE", steps=True):
    rng = np.random.default_rng(seed)
    col = tuple(card) if card else CARD_COLS[int(rng.integers(len(CARD_COLS)))]
    name = name or CARD_NAMES[int(rng.integers(len(CARD_NAMES)))]; digits = f"{int(rng.integers(1000, 9999))}"
    ok = outcome != "declined"
    L, Hc, ty = 340.0, 214.0, 900.0; top = ty - Hc / 2
    X_IN, X_STOP = 140.0, 660.0                       # card left edge after the push / when it hits the stop
    T_GRAB = 2.0; T_STOP = T_GRAB + (X_STOP - X_IN) / speed; T_PIN = T_STOP + 0.4; T_TOUCH = T_PIN + 0.35
    T_DATA = T_TOUCH + 0.5; T_BANK = T_DATA + read_secs; T_RES = T_BANK + 2.6; T_EJ = T_RES + 2.6; total = T_EJ + 2.2
    rollers = [330.0, 560.0, 960.0]; pin_x = X_STOP + 75
    gears = [(330, 655, 62, 12, 1), (443, 610, 48, 9, -1), (560, 655, 62, 12, 1), (960, 655, 62, 12, 1), (790, 620, 40, 8, -1)]
    A = Audio(); V = Writer(path, dry); fr = Frame()
    A.tone(0, E.midi(40), 0.08, total, "pad")
    A.tone(1.55, 1760, 0.3, 0.15, "pluck"); A.tone(1.75, 1760, 0.3, 0.15, "pluck")
    for t0, t1 in ((T_GRAB, T_STOP), (T_EJ, T_EJ + 2.0)):           # gear whir: fast clicks + motor hum
        A.tone(t0, 95, 0.16, t1 - t0, "pad"); tt = t0
        while tt < t1: A.tone(tt, 900 + 80 * math.sin(tt * 7), 0.06, 0.05, "tick"); tt += 0.055
        A.tone(t0, 300, 0.1, t1 - t0, "whoosh")
    A.tone(T_STOP, 120, 0.45, 0.3, "thud"); A.tone(T_STOP, 520, 0.25, 0.1, "clack")
    A.tone(T_PIN, 700, 0.2, 0.1, "clack"); A.tone(T_TOUCH, 420, 0.35, 0.1, "clack")
    for k in range(30): A.tone(T_TOUCH + k / 60, rng.uniform(1800, 4200), 0.1, 0.04, "tick")
    A.tone(T_TOUCH, 0, 0.25, 0.2, "pop")
    tt = T_DATA
    while tt < T_BANK: A.tone(tt, float(rng.choice([1760, 2093, 2349, 2637])), 0.09, 0.07, "pluck"); tt += rng.uniform(0.12, 0.22)
    for k in range(3): A.tone(T_BANK + 0.6 + k * 0.6, 1200, 0.15, 0.1, "tick")
    if ok: A.chord(T_RES, 72, 0.24); A.tone(T_RES, 0, 0.12, 1.0, "crash")
    else:
        for k in range(3): A.tone(T_RES + k * 0.22, 180, 0.35, 0.18, "boing")
    A.tone(T_EJ - 0.2, 700, 0.2, 0.1, "clack")
    nf = int(total * FPS); sparks = []
    bgsh = skia.GradientShader.MakeLinear([(0, 0), (0, H)], [rgb((22, 24, 30)), rgb((8, 9, 12))])
    housing = skia.Rect(190, 560, 1050, 1350)
    hsh = skia.GradientShader.MakeLinear([(0, 560), (0, 1350)], [rgb((78, 82, 92)), rgb((44, 47, 54))])
    traces = [[(pin_x, 1075), (pin_x, 1140), (480, 1140), (480, 1195)], [(pin_x + 20, 1075), (pin_x + 20, 1160), (990, 1160), (1000, 1160)],
              [(pin_x - 20, 1075), (pin_x - 20, 1240), (560, 1240)], [(400, 1290), (260, 1290), (260, 1110)],
              [(1000, 1160), (1025, 1160), (1025, 540), (880, 540), (880, 520)]]
    for f in range(nf):
        t = f / FPS
        # card position (left edge)
        if t < 1.6: cx_ = -20 + (X_IN + 20) * _ease(t / 1.5)
        elif t < T_GRAB: cx_ = X_IN
        elif t < T_STOP: cx_ = X_IN + speed * (t - T_GRAB)
        elif t < T_EJ: cx_ = X_STOP
        else: cx_ = X_STOP + (-20 - X_STOP) * _ease((t - T_EJ) / 1.9)
        moving = (T_GRAB <= t < T_STOP) or (T_EJ <= t < T_EJ + 1.9)
        if dry: V.write(None); continue
        c = fr.c; c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=bgsh))
        # screen
        scr = skia.Rect(200, 345, 880, 520)
        c.drawRoundRect(scr.makeOutset(16, 16), 26, 26, fill_paint((60, 64, 72))); c.drawRoundRect(scr.makeOutset(16, 16), 26, 26, stroke_paint((110, 115, 125), 3))
        good = (40, 255, 120); bad = (255, 70, 70)
        if t < 1.6: msg, mcol = ("INSERT CARD" if int(t * 2) % 2 == 0 else ""), good
        elif t < T_TOUCH: msg, mcol = "READING CARD...", good
        elif t < T_DATA: msg, mcol = "CHIP DETECTED", good
        elif t < T_BANK: msg, mcol = "READING CHIP", good
        elif t < T_RES: msg, mcol = "CONTACTING BANK" + "." * (1 + int(t * 3) % 3), good
        elif t < T_EJ: msg, mcol = ("APPROVED" if ok else "CARD DECLINED"), (good if ok else bad)
        else: msg, mcol = "PLEASE TAKE CARD", good
        glow_on = T_RES <= t < T_EJ
        c.drawRoundRect(scr, 14, 14, fill_paint((4, 22, 12) if ok or not glow_on else (30, 6, 6)))
        if glow_on: c.drawRoundRect(scr, 14, 14, fill_paint(mcol, 40, blur=20))
        for yy in range(int(scr.top()) + 4, int(scr.bottom()), 6): c.drawLine(scr.left(), yy, scr.right(), yy, stroke_paint((0, 0, 0), 2, 60, cap=False))
        if msg:
            draw_text(c, msg, W / 2, (450 if T_DATA <= t < T_BANK else 460) if not glow_on else 470, 64 if not glow_on else 78, mcol, stroke=0, shadow=False, maxw=640)
            c.save(); draw_text(c, msg, W / 2, (450 if T_DATA <= t < T_BANK else 460) if not glow_on else 470, 64 if not glow_on else 78, mcol, stroke=0, shadow=False, a=90, maxw=640); c.restore()
        if T_DATA <= t < T_BANK:
            u = (t - T_DATA) / read_secs
            c.drawRoundRect(skia.Rect(300, 484, 780, 500), 8, 8, stroke_paint(good, 2, 160)); c.drawRoundRect(skia.Rect(300, 484, 300 + 480 * u, 500), 8, 8, fill_paint(good))
        # housing
        c.drawRoundRect(housing.makeOffset(0, 14), 34, 34, fill_paint((0, 0, 0), 150, blur=20))
        c.drawRoundRect(housing, 34, 34, fill_paint((60, 64, 72), shader=hsh)); c.drawRoundRect(housing, 34, 34, stroke_paint((120, 125, 135), 3))
        for rx, ry in ((220, 590), (1020, 590), (220, 1320), (1020, 1320)):
            c.drawCircle(rx, ry, 9, fill_paint((150, 155, 165))); c.drawCircle(rx, ry, 9, stroke_paint((40, 40, 45), 2))
        # track rails + slot
        c.drawRect(skia.Rect(190, top - 26, 1040, top - 10), fill_paint((150, 155, 165))); c.drawRect(skia.Rect(190, top + Hc + 10, 1040, top + Hc + 26), fill_paint((150, 155, 165)))
        c.drawRect(skia.Rect(190, top - 10, 1040, top + Hc + 10), fill_paint((28, 30, 34)))
        c.drawRect(skia.Rect(X_STOP + L + 4, top - 6, X_STOP + L + 34, top + Hc + 6), fill_paint((170, 40, 40)))
        c.drawRect(skia.Rect(178, top - 40, 202, top + Hc + 40), fill_paint((20, 20, 24)))
        # PCB
        pcb = skia.Rect(230, 1070, 1010, 1320)
        c.drawRoundRect(pcb, 14, 14, fill_paint((14, 92, 52))); c.drawRoundRect(pcb, 14, 14, stroke_paint((40, 150, 90), 3))
        live = T_TOUCH <= t < T_RES + 1.0
        for tr in traces: c.drawPath(polyline(tr), stroke_paint((210, 170, 70), 5, 200))
        if live:
            for k, tr in enumerate(traces):
                seg = np.array(tr, float); lens = np.hypot(*np.diff(seg, axis=0).T); tot_ = lens.sum()
                for q in range(3):
                    u = ((t - T_TOUCH) * 0.9 + q / 3 + k * 0.17) % 1.0; d = u * tot_; j = 0
                    while j < len(lens) - 1 and d > lens[j]: d -= lens[j]; j += 1
                    p = seg[j] + (seg[j + 1] - seg[j]) * (d / max(lens[j], 1e-6))
                    draw_sprite(c, glow_dot((120, 255, 170), a=230), p[0], p[1], 22); c.drawCircle(p[0], p[1], 4, fill_paint((230, 255, 240)))
            c.drawPath(polyline(traces[0]), stroke_paint((120, 255, 170), 9, 40, blur=6))
        c.drawRoundRect(skia.Rect(400, 1195, 560, 1300), 8, 8, fill_paint((25, 25, 30))); draw_text(c, "CPU", 480, 1258, 30, (150, 150, 160), stroke=0, shadow=False)
        for k in range(5):
            on = (t >= T_RES and ok) or (live and (int(t * 8) + k) % 3 == 0)
            lc = (60, 255, 120) if on else (90, 20, 20) if not (t >= T_RES and not ok) else (255, 50, 50)
            if on: draw_sprite(c, glow_dot(lc, a=200), 760 + k * 55, 1285, 26)
            c.drawCircle(760 + k * 55, 1285, 11, fill_paint(lc))
        # card (+ hand)
        chip = _card(c, cx_, top, L, Hc, col, name, digits)
        if t < 2.4:
            hx = cx_ + 120 - max(0, t - 1.6) * 600
            _hand(c, hx, ty + 10, int(255 * (1 - max(0, t - 1.9) / 0.5)))
        # rollers
        ang = 0.0 if not moving else t * 18 * (1 if t < T_EJ else -1)
        for rx in rollers:
            rr = skia.Rect(rx - 20, top - 34, rx + 20, top + Hc + 34)
            c.drawRoundRect(rr.makeOffset(4, 6), 12, 12, fill_paint((0, 0, 0), 120, blur=6))
            rsh = skia.GradientShader.MakeLinear([(rx - 20, 0), (rx + 20, 0)], [rgb((20, 20, 22)), rgb((80, 80, 88)), rgb((20, 20, 22))])
            c.drawRoundRect(rr, 12, 12, fill_paint((40, 40, 44), shader=rsh))
            ph = (ang * 14) % 18
            for yy in np.arange(rr.top() + ph, rr.bottom(), 18): c.drawLine(rx - 18, yy, rx + 18, yy, stroke_paint((10, 10, 12), 3, cap=False))
            for yy in (rr.top() - 6, rr.bottom() + 6): c.drawCircle(rx, yy, 10, fill_paint((215, 170, 70)))
        # gears + belt
        gang = 0.0
        if T_GRAB <= t < T_STOP: gang = (t - T_GRAB) * 3.2
        elif t >= T_STOP: gang = (T_STOP - T_GRAB) * 3.2
        if t >= T_EJ: gang -= min(t - T_EJ, 1.9) * 3.2
        c.drawLine(560, 655 - 30, 960, 655 - 30, stroke_paint((30, 30, 34), 12)); c.drawLine(560, 655 + 30, 960, 655 + 30, stroke_paint((30, 30, 34), 12))
        for gx, gy, gr, gt, gd in gears:
            _gear(c, gx, gy, gr, gt, gd * gang * (66 / gr), (205, 160, 60) if gr > 45 else (190, 190, 200))
        # pin block
        drop = 0.0 if t < T_PIN else _ease((t - T_PIN) / (T_TOUCH - T_PIN))
        if t >= T_EJ - 0.3: drop = 1 - _ease((t - T_EJ + 0.3) / 0.3)
        bx, by = pin_x, chip[1] if T_STOP <= t < T_EJ else ty - 15
        s_ = 1.25 - 0.25 * drop; off = 26 * (1 - drop)
        c.drawRoundRect(skia.Rect(bx - 70 + off, by - 62 + off * 1.4, bx + 70 + off, by + 62 + off * 1.4), 12, 12, fill_paint((0, 0, 0), 150, blur=12))
        c.save(); c.translate(bx, by); c.scale(s_, s_)
        c.drawRoundRect(skia.Rect(-68, -60, 68, 60), 12, 12, fill_paint((70, 70, 78))); c.drawRoundRect(skia.Rect(-68, -60, 68, 60), 12, 12, stroke_paint((140, 140, 150), 3))
        for k in range(8):
            px_, py_ = -22 + 44 * (k % 2), -36 + 24 * (k // 2)
            c.drawCircle(px_, py_, 9, fill_paint((230, 185, 70))); c.drawCircle(px_ - 2, py_ - 2, 3.5, fill_paint((255, 240, 180)))
        c.restore()
        draw_text(c, "CONTACT PINS", bx, by - 84, 26, (210, 210, 220), stroke=4, shadow=False)
        # sparks
        if T_TOUCH <= t < T_TOUCH + 0.7 and f % 2 == 0:
            for _ in range(6): sparks.append([bx + rng.uniform(-30, 30), by + rng.uniform(-40, 40), rng.uniform(-500, 500), rng.uniform(-500, 300), t])
        if T_TOUCH <= t < T_TOUCH + 0.6:
            for k in range(3):
                pts = [(bx - 22 + 44 * (k % 2), by - 36 + 24 * k)]
                for j in range(5): pts.append((pts[-1][0] + rng.uniform(-14, 14), pts[-1][1] + rng.uniform(4, 12)))
                c.drawPath(polyline(pts), stroke_paint((180, 230, 255), 6, 90, blur=4)); c.drawPath(polyline(pts), stroke_paint((240, 250, 255), 2))
        for sp_ in sparks:
            u = t - sp_[4]
            if u < 0.5:
                x_, y_ = sp_[0] + sp_[2] * u, sp_[1] + sp_[3] * u + 600 * u * u
                draw_sprite(c, glow_dot((255, 220, 120), a=int(220 * (1 - u / 0.5))), x_, y_, 12); c.drawCircle(x_, y_, 2.5, fill_paint((255, 255, 220)))
        sparks[:] = [s for s in sparks if t - s[4] < 0.5]
        if text:
            title(c, l1, l2, 170, 74)
            if steps:
                k = 0 if t < T_TOUCH else 1 if t < T_DATA else 2 if t < T_BANK else 3
                if 2.0 <= t < T_EJ:
                    lab = STEPS[k] if not (k == 3 and t >= T_RES) else ("APPROVED IN SECONDS" if ok else "NO CODE MATCH = DECLINED")
                    tw = E.text_w(lab, 50)
                    c.drawRoundRect(skia.Rect(W / 2 - tw / 2 - 30, 1372, W / 2 + tw / 2 + 30, 1446), 37, 37, fill_paint((0, 0, 0), 200))
                    draw_text(c, lab, W / 2, 1428, 50, YELLOW if t >= T_RES else WHITE, stroke=0, shadow=False)
        V.write(fr)
    return V.close(A)


def fit_card_reader(start=1, lo=18, hi=34, **kw):
    return start, card_reader(None, start, dry=True, **kw)


TEMPLATES = {"card_reader": {"fn": card_reader, "fit": fit_card_reader, "inspo": "in-20261125-psvg", "engine": "engine2",
                             "desc": "Top-down ATM card-reader cutaway: hand inserts card, gears + rollers pull it in, gold pins drop on the chip (sparks), data races along PCB traces, screen APPROVED (or DECLINED), card ejects (loop).",
                             "knobs": ["card (RGB)", "name", "speed", "outcome (approved/declined)", "read_secs", "steps", "l1", "l2"],
                             "title": "What happens inside an ATM when you insert your card 💳 #shorts #satisfying"}}
