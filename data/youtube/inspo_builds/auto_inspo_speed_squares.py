from auto_bounce2 import *
"""Inspo in-20261125-6dp8 (Bounce Theory): 'SQUARES GET MORE SPEED WITH EVERY BOUNCE'.

Black screen, thin white square box. Two small bright squares start in the top corners and fly diagonally as mirror
twins (they bounce off the walls and off each other in the middle). Every bounce: +speed and a new neon colour, and they
stamp an outlined square every few pixels, so the trail builds striped chevron bands that weave into a kaleidoscope
(diamonds, X's, then a dense woven quilt) as they go faster and faster. One note per bounce climbing a scale until it
becomes a buzz; MAX SPEED flash, the quilt fades away and the squares sit back in the top corners (loops).

speed_squares(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 30 s).
"""

NEON = [(255, 40, 40), (255, 140, 0), (255, 230, 0), (140, 255, 0), (0, 255, 120), (0, 230, 255), (40, 70, 255),
        (150, 40, 255), (255, 40, 200), (255, 90, 120)]
SCALE = [0, 2, 4, 7, 9]


def _two_tone(c, words, hi, y, size):
    f = E._font(size); sp = f.measureText(" ")
    tot = sum(f.measureText(w) for w in words) + sp * (len(words) - 1); x = W / 2 - tot / 2
    for w in words:
        draw_text(c, w, x, y, size, (235, 30, 40) if w.upper() == hi.upper() else WHITE, stroke=0, align="left", shadow=False)
        x += f.measureText(w) + sp


def speed_squares(path, seed=1, text=True, dry=False, box=908.0, size=44.0, v0=420.0, inc=1.036, vmax=7200.0, angle=45.0,
                  mirror=2, gap=12.0, run=29.0, drift=0.10, l1="SQUARES GET MORE SPEED", l2="WITH EVERY BOUNCE", hi="SPEED", root=60):
    rng = np.random.default_rng(seed)
    bx0, by0 = (W - box) / 2, 470.0; half = box / 2 if mirror >= 2 else box; vhalf = box / 2 if mirror == 4 else box
    hs = size / 2
    # square A lives in [0, half] x [0, vhalf] (local); twins are mirrored copies
    x, y = hs + 2, hs + 2
    a = math.radians(angle); vx, vy = math.cos(a), math.sin(a); v = v0
    ci = int(rng.integers(len(NEON))); col = NEON[ci]; hue_t = 0.0
    trail = None if dry else skia.Surface(int(box), int(box))
    if trail is not None: trail.getCanvas().clear(skia.Color(0, 0, 0, 255))
    A = Audio(); V = Writer(path, dry); fr = Frame(); sub = 4
    bounces = 0; last_note = -1.0; travel = 0.0; since = 0.0; flash = None
    outro = 2.4; total = run + outro; nf = int(total * FPS)

    def twins(px, py):
        out = [(px, py), (box - px, py)] if mirror >= 2 else [(px, py)]
        if mirror == 4: out += [(px, box - py), (box - px, box - py)]
        return out

    def colour(k):
        base = NEON[ci]; return mix(base, (255, 255, 255), 0.25 * math.sin(k * 0.004) ** 2) if drift else base

    for f in range(nf):
        t = f / FPS
        if t < run:
            dt = 1 / (FPS * sub)
            stamps = []
            for _ in range(sub):
                ts = t + _ * dt
                x += vx * v * dt; y += vy * v * dt; d = v * dt; travel += d; since += d
                hit = False
                if x < hs: x = hs + (hs - x); vx = abs(vx); hit = True
                if x > half - hs: x = 2 * (half - hs) - x; vx = -abs(vx); hit = True
                if y < hs: y = hs + (hs - y); vy = abs(vy); hit = True
                if y > vhalf - hs: y = 2 * (vhalf - hs) - y; vy = -abs(vy); hit = True
                if hit:
                    bounces += 1; v = min(vmax, v * inc)
                    nci = int(rng.integers(len(NEON) - 1)); ci = nci if nci < ci else nci + 1; col = NEON[ci]
                    if ts - last_note > 0.045:
                        k = bounces % 15; A.note(ts, root + SCALE[k % 5] + 12 * (k // 5), 0.22, 0.25, "pluck")
                        A.tone(ts, 1800 + 40 * (k % 5), 0.05, 0.03, "tick"); last_note = ts
                while since >= gap:
                    since -= gap; stamps.append((x, y, col))
            if t + 1 / FPS >= run and flash is None:
                flash = t; A.tone(t, 0, 0.45, 1.6, "crash"); A.chord(t + 0.05, root, 0.26)
        if dry: V.write(None); continue
        tc = trail.getCanvas()
        for sx, sy, cl in stamps if t < run else []:
            for px, py in twins(sx, sy):
                r_ = skia.Rect(px - hs, py - hs, px + hs, py + hs)
                tc.drawRect(r_, fill_paint(mix(cl, (0, 0, 0), 0.55)))
                tc.drawRect(r_.makeInset(1.5, 1.5), stroke_paint(cl, 3, cap=False))
        c = fr.c; c.clear(rgb((0, 0, 0)))
        fade = 1.0
        if t >= run: fade = max(0.0, 1 - (t - run - 0.5) / 1.3)
        if fade > 0: c.drawImage(trail.makeImageSnapshot(), bx0, by0, skia.SamplingOptions(), fill_paint((255, 255, 255), int(255 * fade)))
        c.drawRect(skia.Rect(bx0 - 2, by0 - 2, bx0 + box + 2, by0 + box + 2), stroke_paint((235, 235, 235), 4, cap=False))
        if t < run: px_, py_, pc = x, y, col
        else: px_, py_, pc = hs + 2, hs + 2, (col if fade > 0 else NEON[0])
        for qx, qy in twins(px_, py_):
            r_ = skia.Rect(bx0 + qx - hs, by0 + qy - hs, bx0 + qx + hs, by0 + qy + hs)
            c.drawRect(r_.makeOutset(6, 6), fill_paint(pc, 90, blur=8)); c.drawRect(r_, fill_paint(mix(pc, (255, 255, 255), 0.15)))
        if flash is not None and 0 <= t - flash < 0.35:
            c.drawRect(skia.Rect(bx0, by0, bx0 + box, by0 + box), fill_paint((255, 255, 255), int(120 * (1 - (t - flash) / 0.35))))
        if text:
            _two_tone(c, l1.split(), hi, 215, 62); _two_tone(c, l2.split(), hi, 290, 62)
            if t < run: draw_text(c, f"SPEED ×{v / v0:.1f}", W / 2, 1440, 50, WHITE, stroke=0, shadow=False, a=170)
            elif t - run < 1.6: draw_text(c, "MAX SPEED!", W / 2, 1450, 60, (235, 30, 40), stroke=0, shadow=False)
        V.write(fr)
    return V.close(A)


def fit_speed_squares(start=1, lo=24, hi=36, **kw):
    return start, speed_squares(None, start, dry=True, **kw)


TEMPLATES = {"speed_squares": {"fn": speed_squares, "fit": fit_speed_squares, "inspo": "in-20261125-6dp8", "engine": "engine2",
                               "desc": "Mirror-twin neon squares speed up and change colour on every bounce, stamping striped trails that weave a kaleidoscope; note per bounce; MAX SPEED flash, fade, loop.",
                               "knobs": ["inc (speed per bounce)", "v0", "vmax", "angle", "mirror (1/2/4)", "size", "gap (stripe spacing)", "run", "root", "l1", "l2", "hi"],
                               "title": "Squares get more SPEED with every bounce 😵 #shorts #satisfying"}}
