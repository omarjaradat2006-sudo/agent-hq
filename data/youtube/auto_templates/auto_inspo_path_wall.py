from auto_bounce2 import *
"""Inspo in-20261205-5wdi (Bounce Theory): 'EVERY PATH BECOMES A WALL'.

Black screen, thin white circle with a short red wall down the middle. A white dot flies in straight lines; the line it
draws is just a faint trace until it bounces, then that whole segment turns into a solid neon wall (red, orange, yellow,
green, cyan, blue, purple, pink...). It bounces off the circle AND its own old walls, so the room it lives in keeps
shrinking: 'SPACE LEFT' (the area of its own cell, measured) drops from 100% towards 0.0% while the 8-bit blips speed
up, until it zigzags into a corner -> 'TRAPPED BY ITSELF', buzzer + burst. The walls fade and the dot restarts (loop).

path_wall(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 20-30 s).
"""
from scipy import ndimage

PW_GRID = 420


def _pw_blip(f, d=0.07, duty=0.5):
    n = int(d * 44100); t = np.arange(n) / 44100
    sq = np.where((t * f) % 1.0 < duty, 1.0, -1.0) * np.exp(-t * 28) * np.minimum(1, t * 2000)
    return (sq * 0.5).astype(np.float32)


def _pw_hit(p, d, walls, cx, cy, R, eps=0.5):
    """Nearest hit of the ray p + s*d with the circle or a wall segment -> (s, normal)."""
    ox, oy = p[0] - cx, p[1] - cy
    b = ox * d[0] + oy * d[1]; cc = ox * ox + oy * oy - R * R
    s_best = -b + math.sqrt(max(0.0, b * b - cc)); q = p + d * s_best; nrm = np.array([cx - q[0], cy - q[1]]) / R
    if walls:
        Wl = np.array(walls); a = Wl[:, :2]; e = Wl[:, 2:] - a
        den = d[0] * e[:, 1] - d[1] * e[:, 0]
        ap = a - p
        with np.errstate(divide="ignore", invalid="ignore"):
            s = (ap[:, 0] * e[:, 1] - ap[:, 1] * e[:, 0]) / den
            u = (ap[:, 0] * d[1] - ap[:, 1] * d[0]) / den
        ok = (np.abs(den) > 1e-9) & (s > eps) & (u >= -1e-6) & (u <= 1 + 1e-6) & (s < s_best)
        if ok.any():
            j = int(np.argmin(np.where(ok, s, np.inf))); s_best = float(s[j])
            n = np.array([-e[j, 1], e[j, 0]]); n /= np.linalg.norm(n) + 1e-12
            if n @ d > 0: n = -n
            nrm = n
    return s_best, nrm


def _pw_area(walls, p, d, cx, cy, R):
    g = PW_GRID; sc = g / (2 * R + 4)
    yy, xx = np.mgrid[0:g, 0:g]; X = (xx + 0.5) / sc - R - 2; Y = (yy + 0.5) / sc - R - 2
    free = X * X + Y * Y < R * R
    for x0, y0, x1, y1 in walls:
        n = int(max(abs(x1 - x0), abs(y1 - y0)) * sc * 1.5) + 2
        xs = ((np.linspace(x0, x1, n) - cx + R + 2) * sc).astype(int); ys = ((np.linspace(y0, y1, n) - cy + R + 2) * sc).astype(int)
        free[np.clip(ys, 0, g - 1), np.clip(xs, 0, g - 1)] = False
    lab, _ = ndimage.label(free)
    l = 0
    for k in (2, 4, 7, 11, 16):
        q = p + d * (k / sc); i, j = int((q[1] - cy + R + 2) * sc), int((q[0] - cx + R + 2) * sc)
        l = lab[min(max(i, 0), g - 1), min(max(j, 0), g - 1)]
        if l: break
    if l == 0: return 0.0
    return float((lab == l).sum()) / float((X * X + Y * Y < R * R).sum())


def path_wall(path, seed=1, text=True, dry=False, R=430.0, v0=320.0, accel=0.03, hue0=0.0, hue_step=0.075, center_wall=0.55,
              end_area=0.0003, max_secs=27.0, alpha=None, l1="EVERY PATH", l2="BECOMES A WALL", trapped="TRAPPED BY ITSELF", outro=3.8):
    rng = np.random.default_rng(seed)
    cx, cy = W / 2, 880.0
    walls = [(cx, cy - R * center_wall, cx, cy + R * 0.12)]; cols = [hsv(hue0, 0.9, 1.0)]
    ph = math.pi / 2 + rng.uniform(-0.35, 0.35); al = math.radians(alpha if alpha else rng.uniform(26, 40)) * rng.choice([-1, 1])
    p = np.array([cx + (R - 1) * math.cos(ph), cy + (R - 1) * math.sin(ph)])
    a0 = ph + math.pi / 2 + al if al > 0 else ph - math.pi / 2 + al; d = np.array([math.cos(a0), math.sin(a0)])
    if d @ (np.array([cx, cy]) - p) < 0: d = -d
    seg0 = p.copy(); area = 1.0; shown = 1.0; v = v0
    A = Audio(); V = Writer(path, dry); fr = Frame()
    A.tone(0, E.midi(40), 0.08, max_secs + outro + 2, "pad")
    s_hit, nrm = _pw_hit(p, d, walls, cx, cy, R)
    trapped_t = None; f = 0; flash = []; sparks = []; bounces = 0; last_blip = -1
    while True:
        t = f / FPS
        if PREV and t > PREV: break
        if trapped_t is None:
            step = v / FPS; v = v0 * (1 + accel * t)
            n_b = 0
            while step > 0 and trapped_t is None:
                if s_hit <= step:
                    p = p + d * s_hit; step -= s_hit
                    walls.append((seg0[0], seg0[1], p[0], p[1])); bounces += 1
                    cols.append(hsv(hue0 + hue_step * bounces, 0.9, 1.0))
                    d = d - 2 * (d @ nrm) * nrm; d /= np.linalg.norm(d)
                    seg0 = p.copy(); flash.append((p.copy(), t))
                    area = _pw_area(walls, p, d, cx, cy, R)
                    if t - last_blip > 0.035:
                        A.clip(t, _pw_blip(520 * 2 ** (min(3.0, -math.log10(max(area, 1e-4))) * 0.55)), 44100, 0.55); last_blip = t
                    n_b += 1
                    s_hit, nrm = _pw_hit(p, d, walls, cx, cy, R)
                    if area < end_area or n_b > 40 or t > max_secs: trapped_t = t
                else:
                    p = p + d * step; s_hit -= step; step = 0
            if trapped_t is not None:
                area = 0.0; A.tone(t, 0, 0.6, 1.6, "crash")
                bz = np.arange(int(0.7 * 44100)) / 44100; buzz = (np.where((bz * 110) % 1 < 0.5, 1.0, -1.0) * np.exp(-bz * 3) * 0.35).astype(np.float32)
                A.clip(t, buzz, 44100, 0.9)
                for k in range(60):
                    an = rng.uniform(0, TAU); sp_ = rng.uniform(150, 900)
                    sparks.append([p[0], p[1], sp_ * math.cos(an), sp_ * math.sin(an), hsv(rng.uniform(0, 1), 0.7, 1.0)])
        shown += (area - shown) * 0.25
        for s_ in sparks: s_[0] += s_[2] / FPS; s_[1] += s_[3] / FPS; s_[2] *= 0.96; s_[3] *= 0.96
        if dry: V.write(None)
        else:
            c = fr.c; fr.clear((0, 0, 0))
            u = (t - trapped_t) if trapped_t is not None else -1
            fade = 1.0 if u < outro - 0.8 else max(0.0, 1 - (u - (outro - 0.8)) / 0.6)
            c.drawCircle(cx, cy, R, stroke_paint((255, 255, 255), 10, 40, blur=8))
            c.drawCircle(cx, cy, R, stroke_paint((235, 235, 240), 3))
            for (x0, y0, x1, y1), col in zip(walls, cols):
                c.drawLine(x0, y0, x1, y1, stroke_paint(col, 12, int(70 * fade), blur=7))
                c.drawLine(x0, y0, x1, y1, stroke_paint(col, 3.5, int(255 * fade)))
            if trapped_t is None:
                c.drawLine(seg0[0], seg0[1], p[0], p[1], stroke_paint((200, 200, 210), 2, 150))
                for q, tf in flash:
                    k = (t - tf) / 0.2
                    if 0 <= k < 1: c.drawCircle(q[0], q[1], 8 + 26 * k, stroke_paint((255, 255, 255), 2, int(200 * (1 - k))))
                flash = [fl for fl in flash if t - fl[1] < 0.2]
                draw_sprite(c, glow_dot((255, 255, 255), a=170), p[0], p[1], 30)
                c.drawCircle(p[0], p[1], 10, fill_paint((255, 255, 255)))
            for x_, y_, _, _, col in sparks:
                if u < 1.6: c.drawCircle(x_, y_, 4, fill_paint(col, int(255 * max(0, 1 - u / 1.6))))
            if text:
                title(c, l1, None, 205, 80); draw_text(c, l2, W / 2, 205 + 92, 80, WHITE)
                pct = shown * 100
                s = f"{pct:.0f}%" if pct >= 9.95 else f"{pct:.1f}%"
                lab = "SPACE LEFT: "; f_ = E._font(66); w1 = f_.measureText(lab); w2 = f_.measureText(s); x0 = W / 2 - (w1 + w2) / 2
                col = mix((255, 80, 90), (90, 255, 140), min(1.0, shown ** 0.5))
                draw_text(c, lab, x0, cy + R + 140, 66, WHITE, align="left"); draw_text(c, s, x0 + w1, cy + R + 140, 66, col, align="left")
                if trapped_t is not None: draw_text(c, trapped, W / 2, cy + R + 230, 70, (255, 80, 100), a=int(255 * min(1, u / 0.2)))
            V.write(fr)
        f += 1
        if trapped_t is not None and t - trapped_t > outro: break
    return V.close(A)


def fit_path_wall(start=1, lo=18, hi=34, **kw):
    for s in range(start, start + 40):
        d = path_wall(None, s, dry=True, **kw)
        if lo <= d <= hi: return s, d
    return start, d


TEMPLATES = {"path_wall": {"fn": path_wall, "fit": fit_path_wall, "inspo": "in-20261205-5wdi", "engine": "engine2",
                           "desc": "A dot bounces in a circle; every straight path it draws becomes a neon wall after the bounce, so its own room shrinks (SPACE LEFT measured live) until it is trapped; 8-bit blips speed up; buzzer + burst; loops.",
                           "knobs": ["R", "v0", "accel", "hue0", "hue_step", "center_wall", "end_area", "max_secs", "l1", "l2", "trapped"],
                           "title": "Every path becomes a wall… until it traps itself 😳 #shorts #satisfying"}}
