from auto_bounce2 import *
"""Inspo in-20261219-vllc (Bounce Theory): 'EVERY FIT SPLITS INTO 4... WAIT FOR THE LAST ONE' (recursive triangle subdivision).

Deep navy screen, a big glowing neon wireframe triangle with a smaller filled triangle growing inside it. When the inner
triangle fills its parent it locks (snap), and the parent splits into 4 (3 upright corners + 1 inverted centre, Sierpinski
style); every new cell grows its own inner triangle, fills, locks and splits again: 1 -> 4 -> 16 -> 64 -> 256 -> 1,024
triangles. Zones keep their colour (top purple, bottom-left pink, bottom-right cyan, centre gold). Rising pitch while growing,
mechanical snap on every lock, chime burst on every split, bass impact + white bloom flash on the last tier.
Counter ("1 TRIANGLE" ... "1,024 TRIANGLES") under the triangle.

triangle_split(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 18 s).
knobs: tiers (4-6 -> final count 4**tiers), speed (time multiplier), flip (point down), hue (rotates the 4 zone colours),
shuffle (randomise which zone gets which colour), l1/l2 (header), bg.
"""

ZONES = [(168, 85, 247), (236, 72, 153), (6, 182, 212), (245, 158, 11)]     # top purple, bottom-left pink, bottom-right cyan, centre gold
TEAL = (45, 212, 191)


def _ss(x): x = min(max(float(x), 0.0), 1.0); return x * x * (3 - 2 * x)


def _split(tri):
    a, b, c = tri; mab, mbc, mca = (a + b) / 2, (b + c) / 2, (c + a) / 2
    return [np.array([a, mab, mca]), np.array([mab, b, mbc]), np.array([mca, mbc, c]), np.array([mab, mbc, mca])]


def triangle_split(path, seed=1, text=True, dry=False, tiers=5, speed=1.0, flip=False, hue=0.0, shuffle=False,
                   l1="EVERY FIT SPLITS INTO 4...", l2="WAIT FOR THE LAST ONE", bg=(7, 9, 19)):
    rng = np.random.default_rng(seed)
    zc = list(ZONES)
    if shuffle: zc = [zc[i] for i in rng.permutation(4)]
    if hue:
        zc = [tuple(int(x) for x in hsv((__import__("colorsys").rgb_to_hsv(*(q / 255 for q in col))[0] + hue) % 1, 0.78, 1.0)) for col in zc]
    cx, cy, bw, th = 540.0, 960.0, 880.0, 762.0
    sg = -1 if flip else 1
    top = np.array([cx, cy - sg * th / 2]); bl = np.array([cx - bw / 2, cy + sg * th / 2]); br = np.array([cx + bw / 2, cy + sg * th / 2])
    root = np.array([top, bl, br])
    levels = [[(root, -1)]]                      # (triangle, zone)
    for n in range(tiers):
        nxt = []
        for tri, z in levels[-1]:
            ch = _split(tri)
            for q, s in enumerate(ch): nxt.append((s, z if z >= 0 else q))
        levels.append(nxt)
    D = [2.4, 2.5, 2.3, 2.2, 2.0, 2.0, 1.9][:tiers + 1]; D = [x / speed for x in D]
    SPLIT = 0.4 / speed; END = 3.0 / speed
    starts = []; t_ = 0.0
    for n in range(tiers + 1):
        starts.append(t_); t_ += D[n] + (SPLIT if n < tiers else 0.0)
    t_fin = starts[-1] + D[-1]                    # last tier locks here
    total = t_fin + END
    A = Audio(); V = Writer(path, dry); fr = Frame()
    A.tone(0, E.midi(38), 0.1, total, "pad"); A.tone(0, E.midi(45), 0.06, total, "pad")
    tail = np.zeros(int(total * E.SR) + E.SR, np.float32)
    for n in range(tiers + 1):
        t0 = starts[n]; d = D[n]; ns = int(d * E.SR); u = np.arange(ns) / ns
        f = (220 * 2 ** (n * 0.33)) * (1 + 1.4 * u ** 1.5)
        ph = np.cumsum(f) / E.SR * TAU; env = np.minimum(1, u * 40) * np.minimum(1, (1 - u) * 12)
        i0 = int(t0 * E.SR); tail[i0:i0 + ns] += ((np.sin(ph) + 0.3 * np.sin(2 * ph)) * 0.10 * env).astype(np.float32)
        tl = t0 + d
        A.tone(tl, 1400, 0.3, 0.06, "clack"); A.tone(tl, 120, 0.3, 0.2, "thud"); A.tone(tl, 3000, 0.08, 0.03, "tick")
        if n < tiers:
            for q, m in enumerate((72, 76, 79, 84, 88)[:3 + min(2, n)]): A.note(tl + 0.06 + 0.055 * q, m + n, 0.15, 0.9, "chime")
    A.clip(0, tail[:int(total * E.SR)], E.SR, 1.0)
    A.tone(t_fin, 45, 0.7, 1.8, "thud"); A.tone(t_fin, 0, 0.5, 2.6, "crash"); A.chord(t_fin + 0.05, 48, 0.3)
    nf = int(total * FPS)
    if dry:
        for _ in range(nf): V.write(None)
        return V.close(A)
    # cached per-level geometry
    def cell_paths(n):
        return [(skia.Path().moveTo(*t[0]).lineTo(*t[1]).lineTo(*t[2]).close(), t, z) for t, z in levels[n]]
    cache = {}
    for f in range(nf):
        t = f / FPS; c = fr.c
        fr.clear(bg, (10, 8, 26))
        c.drawCircle(cx, cy, 700, fill_paint((90, 60, 200), 22, blur=120))
        n = 0
        for i in range(tiers + 1):
            if t >= starts[i]: n = i
        tl = t - starts[n]; prog = min(1.0, tl / D[n]); locked = tl >= D[n]
        sc = 0.2 + 0.8 * _ss(prog) if prog < 1 else 1.0
        if prog > 0.92 and prog < 1: sc = min(1.0, sc * (1 + 0.03 * math.sin((prog - 0.92) / 0.08 * math.pi)))
        since_split = tl if n > 0 else 9.0
        pulse = max(0.0, 1 - since_split / 0.5)
        cells = cache.get(n) or cache.setdefault(n, cell_paths(n))
        lw = max(1.1, 4.2 * 0.62 ** n)
        flash = 0.0
        if t >= t_fin: flash = max(0.0, 1 - (t - t_fin) / 0.4)
        # glow layer
        for P_, tri, z in cells:
            col = TEAL if z < 0 else zc[z]
            cen = tri.mean(0); inner = cen + (tri - cen) * sc
            ip = skia.Path(); ip.moveTo(*inner[0]); ip.lineTo(*inner[1]); ip.lineTo(*inner[2]); ip.close()
            c.drawPath(ip, fill_paint(col, int(95 + 60 * (1.0 if locked else prog))))
            if n <= 3: c.drawPath(ip, stroke_paint(col, lw * 1.6, 70, blur=5))
            c.drawPath(ip, stroke_paint(mix(col, (255, 255, 255), 0.35), max(1.0, lw * 0.7), 220, cap=False))
        for P_, tri, z in cells:
            col = TEAL if z < 0 else zc[z]
            if n <= 3: c.drawPath(P_, stroke_paint(col, lw * 4.0, 55, blur=10))
            c.drawPath(P_, stroke_paint(mix(col, (255, 255, 255), 0.2 + 0.7 * pulse), lw * (1 + 0.8 * pulse), 255, cap=False))
        if n == tiers and t >= t_fin:
            c.drawPath(skia.Path().moveTo(*top).lineTo(*bl).lineTo(*br).close(), fill_paint((255, 255, 255), int(70 * max(0, flash))))
        if flash > 0:
            c.drawRect(skia.Rect(0, 0, W, H), fill_paint((255, 255, 255), int(235 * flash ** 1.4)))
            draw_sprite(c, glow_dot((255, 255, 255), a=255), cx, cy, 1100 * (1 - flash * 0.5))
        if text:
            draw_text(c, l1, W / 2, 245, 56, WHITE, stroke=0, shadow=False)
            draw_text(c, l2, W / 2, 318, 56, (255, 224, 40), stroke=0, shadow=False)
            cnt = 4 ** n; lab = "TRIANGLE" if cnt == 1 else "TRIANGLES"
            pop = 1 + 0.22 * pulse
            c.save(); c.translate(W / 2, 1495); c.scale(pop, pop); c.translate(-W / 2, -1495)
            draw_text(c, f"{cnt:,}", W / 2, 1495, 92, WHITE, stroke=0, shadow=False)
            c.restore()
            draw_text(c, lab, W / 2, 1555, 34, (210, 210, 230), stroke=0, shadow=False, bold=False)
        V.write(fr)
    return V.close(A)


def fit_triangle_split(start=1, lo=18, hi=38, **kw):
    return start, triangle_split(None, start, dry=True, **kw)


TEMPLATES = {"triangle_split": {"fn": triangle_split, "fit": fit_triangle_split, "inspo": "in-20261219-vllc", "engine": "engine2",
                                "desc": "Neon triangle grows a smaller one inside, locks, splits into 4 (Sierpinski), every cell repeats: 1 -> 4 -> 16 -> 64 -> 256 -> 1,024; rising tone, snap on lock, chime burst on split, bass hit + white bloom on the last tier.",
                                "knobs": ["tiers (4-6)", "speed", "flip", "hue", "shuffle (random zone colours)", "l1", "l2", "bg"],
                                "title": "Every fit splits into 4… wait for the last one 🔺 #shorts #satisfying"}}
