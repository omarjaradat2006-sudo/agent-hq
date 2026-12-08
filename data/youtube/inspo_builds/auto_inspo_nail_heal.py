from auto_bounce2 import *
"""Inspo in-20261205-10p8 (Bounce Theory, fact): 'What happens when you smash your nail?'

Chunky pixel art (drawn on a 180x320 canvas, blown up 6x with nearest-neighbour). A hand rests on a wooden desk, a
hammer comes down on one fingernail: flash, shake, red burst. Close-up: the blood blister spreads and throbs. Slice to a
cross-section of the fingertip (nail, nail bed, bone, fat, vessels) and fast-forward the healing with a timer:
1 MIN a tiny vessel tears, 10 MIN blood is trapped, 15 MIN platelets plug the leak, DAY 2 it turns dark, DAY 6
macrophages eat old cells, WEEK 2 the root makes new nail, WEEK 5 the stain rides out with it. Back on top: WEEK 8 it
reaches the tip, WEEK 9 snip, WEEK 12 good as new. Zoom back out to the hand and the raised hammer (loops).
Chiptune bed, blips on every label, thud + crash on the hit, heartbeat thumps, pops, chomps, snip, healed chord.

nail_heal(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 29.6 s at speed 1).
"""

LW, LH, PX = 180, 320, 6
_NH_SKINS = [(242, 196, 166), (226, 172, 136), (196, 140, 104), (160, 108, 78), (246, 206, 180)]
_NH_WOODS = [(196, 138, 80), (176, 116, 64), (214, 166, 104), (150, 98, 58)]
_NH_FONT = {
    "A": ".###.#...##...#######...##...##...#", "B": "####.#...##...#####.#...##...#####.", "C": ".###.#...##....#....#....#...#.###.",
    "D": "####.#...##...##...##...##...#####.", "E": "######....#....####.#....#....#####", "F": "######....#....####.#....#....#....",
    "G": ".###.#...##....#.####...##...#.####", "H": "#...##...##...#######...##...##...#", "I": ".###...#....#....#....#....#...###.",
    "J": "..###...#....#....#....#.#..#..##..", "K": "#...##..#.#.#..##...#.#..#..#.#...#", "L": "#....#....#....#....#....#....#####",
    "M": "#...###.###.#.##.#.##...##...##...#", "N": "#...##...###..##.#.##..###...##...#", "O": ".###.#...##...##...##...##...#.###.",
    "P": "####.#...##...#####.#....#....#....", "Q": ".###.#...##...##...##.#.##..#..##.#", "R": "####.#...##...#####.#.#..#..#.#...#",
    "S": ".#####....#.....###.....#....#####.", "T": "#####..#....#....#....#....#....#..", "U": "#...##...##...##...##...##...#.###.",
    "V": "#...##...##...##...##...#.#.#...#..", "W": "#...##...##...##.#.##.#.##.#.#.#.#.", "X": "#...##...#.#.#...#...#.#.#...##...#",
    "Y": "#...##...#.#.#...#....#....#....#..", "Z": "#####....#...#...#...#...#....#####",
    "0": ".###.#...##..###.#.###..##...#.###.", "1": "..#...##....#....#....#....#...###.", "2": ".###.#...#....#...#...#...#...#####",
    "3": "####.....#....#.###.....#....#####.", "4": "...#...##..#.#.#..#.#####...#....#.", "5": "######....####.....#....##...#.###.",
    "6": "..##..#...#....####.#...##...#.###.", "7": "#####....#...#...#...#....#....#...", "8": ".###.#...##...#.###.#...##...#.###.",
    "9": ".###.#...##...#.####....#...#..##..", ".": "..........................##...##..", ",": ".....................##....#...#...",
    "!": "..#....#....#....#....#.........#..", "?": ".###.#...#....#...#...#.........#..", ":": "......##...##.........##...##......",
    "-": "................###................", "'": "..#....#...#.......................", "/": "....#....#...#...#...#...#....#....",
    "%": "##..###..#...#...#...#...#..###..##", ">": "#.....#.....#.....#...#...#...#....", " ": "." * 35,
}
_NH_TXT = {}


def _nh_c(col, a=255): return skia.Color(int(col[0]), int(col[1]), int(col[2]), int(a))


def _nh_p(col, a=255, stroke=0.0):
    p = skia.Paint(AntiAlias=False, Color=_nh_c(col, a))
    if stroke: p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(stroke)
    return p


def _nh_k(col, k): return tuple(min(255, max(0, int(v * k))) for v in col)


def _nh_text_img(s, px, col, edge=(24, 14, 18)):
    key = (s, px, col, edge)
    if key in _NH_TXT: return _NH_TXT[key]
    s = s.upper(); n = len(s); gw = 6 * n + 1; gh = 9
    S = skia.Surface(gw * px, gh * px); c = S.getCanvas(); c.clear(skia.ColorTRANSPARENT)
    on = []
    for k, ch in enumerate(s):
        g = _NH_FONT.get(ch, _NH_FONT[" "]).ljust(35, ".")
        for r in range(7):
            for q in range(5):
                if g[r * 5 + q] == "#": on.append((1 + k * 6 + q, 1 + r))
    pe, pc = _nh_p(edge), _nh_p(col)
    for (x, y) in on:
        c.drawRect(skia.Rect((x - 1) * px, (y - 1) * px, (x + 2) * px, (y + 2) * px), pe)
    for (x, y) in on:
        c.drawRect(skia.Rect(x * px, y * px, (x + 1) * px, (y + 1) * px), pc)
    img = S.makeImageSnapshot(); _NH_TXT[key] = img; return img


def _nh_text(c, s, x, y, px, col=(255, 255, 255), a=255, center=True):
    img = _nh_text_img(s, px, tuple(col))
    x0 = x - img.width() / 2 if center else x
    p = skia.Paint(); p.setAlphaf(a / 255)
    c.drawImage(img, int(x0 // px * px), int(y // px * px), skia.SamplingOptions(skia.FilterMode.kNearest), p)
    return img.width()


def _nh_wrap(s, maxc):
    out, cur = [], ""
    for w in s.split():
        if len(cur) + len(w) + (1 if cur else 0) > maxc: out.append(cur); cur = w
        else: cur = (cur + " " + w) if cur else w
    if cur: out.append(cur)
    return out


def _nh_ease(x): x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)


def _nh_lerp(a, b, k): return tuple(a[i] + (b[i] - a[i]) * k for i in range(len(a)))


def _nh_sq(f, d, v=0.5, duty=0.5, decay=9.0):
    n = int(d * 44100); t = np.arange(n) / 44100
    return (np.where((t * f) % 1 < duty, 1.0, -1.0) * np.exp(-t * decay) * np.minimum(1, t * 3000) * np.minimum(1, (d - t) * 400) * v).astype(np.float32)


def _nh_brackets(p, x0, y0, x1, y1, col, w, L):
    pp = _nh_p(col)
    for (x, y, sx, sy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        p.drawRect(skia.Rect(min(x, x + sx * L), min(y, y + sy * w), max(x, x + sx * L), max(y, y + sy * w)), pp)
        p.drawRect(skia.Rect(min(x, x + sx * w), min(y, y + sy * L), max(x, x + sx * w), max(y, y + sy * L)), pp)


def nail_heal(path, seed=1, text=True, dry=False, skin=None, wood=None, finger=None, speed=1.0, bpm=100,
              l1="WHAT HAPPENS WHEN", l2="YOU SMASH YOUR NAIL", bruise=(74, 18, 56), beats=None):
    rng = np.random.default_rng(seed)
    skin = tuple(skin) if skin else _NH_SKINS[int(rng.integers(0, len(_NH_SKINS)))]
    wood = tuple(wood) if wood else _NH_WOODS[int(rng.integers(0, len(_NH_WOODS)))]
    fi = int(finger) if finger is not None else int(rng.integers(0, 3))
    END = 29.6; total = END * speed
    if PREV: total = min(total, PREV)
    HIT, XS0, XS1, TOP1, CLIP, SNIP, HEAL, OUT = 1.4, 6.0, 6.8, 20.3, 23.9, 24.6, 25.4, 27.0
    if beats is None:
        beats = [(2.0, "1 MIN", "A BLOOD BLISTER FORMS"), (4.0, "10 MIN", "IT THROBS WITH EVERY HEARTBEAT"),
                 (XS0, "", "WHAT'S GOING ON INSIDE?"),
                 (XS1, "1 MIN", "A TINY VESSEL TEARS"), (8.6, "10 MIN", "BLOOD IS TRAPPED UNDER THE NAIL"),
                 (10.4, "15 MIN", "PLATELETS PLUG THE LEAK"), (12.2, "DAY 2", "TRAPPED BLOOD TURNS DARK"),
                 (13.9, "DAY 6", "MACROPHAGES EAT OLD CELLS"), (15.9, "WEEK 2", "THE ROOT BUILDS NEW NAIL"),
                 (17.9, "WEEK 5", "THE NEW NAIL PUSHES IT OUT"), (TOP1 + 0.5, "WEEK 5", "HALFWAY THERE"),
                 (22.4, "WEEK 8", "IT REACHES THE TIP"), (CLIP, "WEEK 9", "SNIP!"), (HEAL, "WEEK 12", "GOOD AS NEW"), (OUT, "", "")]
    bstart = [b[0] for b in beats]
    # ---- hand geometry (world = the 180x320 wide shot)
    fingers = [(50.0, 122.0, 21.0), (77.0, 106.0, 23.0), (104.0, 116.0, 21.0), (129.0, 140.0, 18.0)]
    cx, ftop, fw = fingers[fi]; nw = 0.72 * fw; nh = 0.95 * nw; ny0 = ftop + 3.0; nyc = ny0 + nh / 2
    rngd = np.random.default_rng(1000 + seed)
    grain = [(float(rngd.uniform(-120, 300)), float(rngd.uniform(-160, 480)), float(rngd.uniform(14, 60)), int(rngd.integers(0, 2))) for _ in range(150)]
    knots = [(float(rngd.uniform(-40, 220)), float(rngd.uniform(-60, 420)), float(rngd.uniform(2, 4))) for _ in range(5)]
    tools = [(float(rngd.uniform(8, 26)), float(rngd.uniform(150, 190)), float(rngd.uniform(-1, 1))) for _ in range(2)] + [(160.0, 236.0, 0.6)]
    blobs = [(float(rngd.normal(0, 0.32)), float(rngd.normal(0, 0.28)), float(rngd.uniform(0.45, 0.8))) for _ in range(11)]
    NC = 80; cu = rngd.uniform(0, 1, NC); cv = rngd.uniform(-1, 1, NC); ceat = np.full(NC, 1e9)
    eat_ix = rngd.permutation(NC)[:int(NC * 0.5)]; ceat[eat_ix] = np.sort(rngd.uniform(14.3, 16.6, len(eat_ix)))
    plate = [(float(rngd.uniform(-1, 1)), float(rngd.uniform(-1, 1))) for _ in range(16)]
    fat = [(x + (6 if (int(y) // 12) % 2 else 0), y) for y in np.arange(40, 340, 12.0) for x in np.arange(40, 170, 12.0)]
    bone_dots = [(float(rngd.uniform(76, 128)), float(rngd.uniform(120, 330))) for _ in range(120)]
    sparkles = [(float(rngd.uniform(-1.3, 1.3)), float(rngd.uniform(-1.2, 1.0)), float(rngd.uniform(0, 1))) for _ in range(7)]
    # ---- audio (pre-pass, story times -> real seconds via speed)
    A = Audio(); T = lambda x: x * speed
    beat = 60.0 / bpm / 2; arp = [69, 72, 76, 72, 67, 71, 74, 71, 65, 69, 72, 69, 64, 68, 71, 76]
    for i in range(int(total / beat)):
        A.clip(i * beat, _nh_sq(E.midi(arp[i % len(arp)]), beat * 0.85, 0.05, 0.25), 44100)
        if i % 4 == 0: A.clip(i * beat, _nh_sq(E.midi(arp[(i // 4 * 4) % len(arp)] - 24), beat * 1.8, 0.05, 0.5, 3.0), 44100)
    A.clip(T(0.1), _nh_sq(E.midi(84), 0.09, 0.12, 0.25), 44100); A.clip(T(0.2), _nh_sq(E.midi(91), 0.12, 0.12, 0.25), 44100)
    A.tone(T(0.5), 900, 0.10, 0.4, "whoosh"); A.tone(T(HIT - 0.42), 1400, 0.16, 0.42, "whoosh")
    A.tone(T(HIT), 70, 0.5, 0.5, "thud"); A.tone(T(HIT), 0, 0.22, 0.7, "crash"); A.tone(T(HIT), 520, 0.2, 0.08, "clack")
    for k, m in enumerate((79, 74, 67)): A.clip(T(HIT + 0.12 + 0.09 * k), _nh_sq(E.midi(m), 0.1, 0.12, 0.5), 44100)
    for k in range(14): A.tone(T(1.7 + k * 0.13), 380 + 30 * k, 0.05, 0.05, "pop")
    for tb in list(np.arange(4.1, 5.9, 0.78)) + list(np.arange(8.7, 10.3, 0.78)):
        A.tone(T(tb), 52, 0.26, 0.25, "thud"); A.tone(T(tb + 0.2), 48, 0.17, 0.2, "thud")
    for (tb, tm, cap) in beats:
        if cap: A.clip(T(tb), _nh_sq(E.midi(88), 0.06, 0.1, 0.25), 44100); A.clip(T(tb + 0.07), _nh_sq(E.midi(93), 0.09, 0.1, 0.25), 44100)
    for tw in (XS0, TOP1, OUT): A.tone(T(tw), 700, 0.14, 0.6, "whoosh")
    last = -1
    for i in range(NC):
        ta = XS1 + 0.2 + i * (3.4 / NC)
        if ta - last > 0.07: A.tone(T(ta), float(rngd.uniform(500, 900)), 0.05, 0.04, "pop"); last = ta
    for k in range(9): A.tone(T(10.5 + k * 0.19), E.midi(84 + (k % 3) * 3), 0.06, 0.2, "pluck")
    A.tone(T(12.2), E.midi(45), 0.12, 1.6, "pad")
    last = -1
    for te in np.sort(ceat[ceat < 1e8]):
        if te - last > 0.1: A.clip(T(te), _nh_sq(float(rngd.uniform(150, 220)), 0.06, 0.09, 0.5, 20), 44100); last = te
    for k in range(12): A.clip(T(16.0 + k * 0.36), _nh_sq(E.midi(60 + k), 0.12, 0.07, 0.25), 44100)
    A.tone(T(CLIP), 1200, 0.1, 0.5, "whoosh"); A.tone(T(SNIP), 2400, 0.22, 0.06, "clack"); A.tone(T(SNIP), 3000, 0.12, 0.05, "tick")
    A.tone(T(SNIP + 0.05), 1600, 0.08, 0.5, "whoosh"); A.chord(T(HEAL + 0.1), 72, 0.16)
    for k in range(5): A.tone(T(HEAL + 0.2 + k * 0.12), E.midi(96 - k * 2), 0.06, 0.3, "chime")
    A.clip(T(END - 1.0), _nh_sq(E.midi(84), 0.09, 0.12, 0.25), 44100)
    V = Writer(path, dry); fr = Frame(); nf = int(total * FPS)
    S = skia.Surface(LW, LH); p = S.getCanvas(); S2 = skia.Surface(LW, LH); p2 = S2.getCanvas()
    nearest = skia.SamplingOptions(skia.FilterMode.kNearest)

    # ---- state curves (story time st)
    def pocket_w(st):
        if st < XS1: return 0.0
        if st < 13.9: return 9.0 * _nh_ease((st - XS1) / 3.0)
        return 9.0 - 5.0 * _nh_ease((st - 13.9) / 4.0)

    def growth(st):  # cross-section nail shift (low-res px)
        return 58.0 * _nh_ease((st - 15.9) / (TOP1 - 15.9)) if st > 15.9 else 0.0

    def top_shift(st):  # top-view stain shift (world px)
        s5 = 0.45 * nh; s8 = (nyc - ftop) + 0.5 * nh
        if st < 22.4: return s5
        return s5 + (s8 - s5) * _nh_ease((st - 22.4) / 1.2)

    def cam(st):
        wide = (90.0, 200.0, 1.0); close = (cx, nyc + 6.0, 4.2)
        if st < 1.6: return wide
        if st < 2.6: k = _nh_ease((st - 1.6) / 1.0); return _nh_lerp(wide, close, k)
        if st < OUT: return close
        k = _nh_ease((st - OUT) / 1.4); return _nh_lerp(close, wide, k)

    def draw_world(p, st, z):
        p.drawRect(skia.Rect(-400, -400, 600, 800), _nh_p(wood))
        for yy in np.arange(-184, 500, 46.0):
            p.drawRect(skia.Rect(-400, yy, 600, yy + 1.6), _nh_p(_nh_k(wood, 0.62)))
            p.drawRect(skia.Rect(-400, yy + 1.6, 600, yy + 2.6), _nh_p(_nh_k(wood, 1.12)))
        for (gx, gy, gl, dk) in grain:
            p.drawRect(skia.Rect(gx, gy, gx + gl, gy + 0.9), _nh_p(_nh_k(wood, 0.84 if dk else 1.08)))
        for (kx, ky, kr) in knots:
            p.drawOval(skia.Rect(kx - kr * 1.8, ky - kr, kx + kr * 1.8, ky + kr), _nh_p(_nh_k(wood, 0.7)))
        for (tx, ty, ta) in tools:  # nails / screws lying on the desk
            p.drawRect(skia.Rect(tx - 1.2, ty, tx + 1.2, ty + 14), _nh_p((104, 108, 118)))
            p.drawCircle(tx, ty, 4.6, _nh_p((70, 74, 84))); p.drawCircle(tx, ty, 3.6, _nh_p((150, 156, 168)))
            p.drawCircle(tx - 1.2, ty - 1.2, 1.2, _nh_p((226, 230, 236)))
        ow = max(0.6, 1.3 / z); out = _nh_k(skin, 0.68)
        # palm + thumb
        p.save(); p.translate(28, 280); p.rotate(-34)
        rr = skia.RRect.MakeRectXY(skia.Rect(-12, -40, 12, 40), 12, 12)
        p.drawRRect(rr, _nh_p(skin)); p.drawRRect(rr, _nh_p(out, stroke=ow))
        p.drawRRect(skia.RRect.MakeRectXY(skia.Rect(-7, -36, 7, -22), 6, 6), _nh_p(_nh_lerp(skin, (250, 220, 214), 0.5)))
        p.restore()
        palm = skia.RRect.MakeRectXY(skia.Rect(36, 228, 148, 420), 26, 26)
        p.drawRRect(palm, _nh_p(skin)); p.drawRRect(palm, _nh_p(out, stroke=ow))
        for (fx, ft, fwi) in fingers:
            r_ = skia.RRect.MakeRectXY(skia.Rect(fx - fwi / 2, ft, fx + fwi / 2, 262), fwi / 2, fwi / 2)
            p.drawRRect(r_, _nh_p(skin))
            p.save(); p.clipRRect(r_)
            p.drawRect(skia.Rect(fx + fwi * 0.26, ft, fx + fwi / 2, 262), _nh_p(_nh_k(skin, 0.9)))
            p.drawRect(skia.Rect(fx - fwi / 2, ft, fx - fwi * 0.36, 262), _nh_p(_nh_k(skin, 1.05)))
            p.restore(); p.drawRRect(r_, _nh_p(out, stroke=ow))
            L = 262 - ft
            for q in (0.46, 0.5, 0.74):
                yy = ft + q * L; p.drawRect(skia.Rect(fx - fwi * 0.26, yy, fx + fwi * 0.22, yy + max(0.6, 0.9 / z)), _nh_p(_nh_k(skin, 0.8)))
            nwi = 0.72 * fwi; nhi = 0.95 * nwi; n0 = ft + 3.0
            draw_nail(p, st, fx, n0, nwi, nhi, ft, (fx, ft) == (cx, ftop), z)

    def draw_nail(p, st, fx, n0, nwi, nhi, ft, hurt, z):
        nail_c = _nh_lerp(skin, (250, 214, 214), 0.55); free_c = (250, 244, 236)
        shift = top_shift(st) if (hurt and st >= TOP1) else 0.0
        fe = 1.7 + shift
        snipped = hurt and st >= SNIP
        if snipped: fe = 1.5 + 1.2 * _nh_ease((st - SNIP - 2.0) / 1.5) * 0  # fresh short free edge
        top = n0 - fe
        rr = skia.RRect.MakeRectXY(skia.Rect(fx - nwi / 2, top, fx + nwi / 2, n0 + nhi), nwi * 0.34, nwi * 0.34)
        p.drawRRect(rr, _nh_p(nail_c))
        p.save(); p.clipRRect(rr)
        p.drawRect(skia.Rect(fx - nwi / 2, top, fx + nwi / 2, ft + 2.0), _nh_p(free_c))
        p.drawOval(skia.Rect(fx - nwi * 0.3, n0 + nhi * 0.78, fx + nwi * 0.3, n0 + nhi * 1.2), _nh_p(_nh_lerp(nail_c, (255, 255, 255), 0.45)))
        p.drawRect(skia.Rect(fx - nwi * 0.36, n0 + 1, fx - nwi * 0.26, n0 + nhi * 0.8), _nh_p(_nh_lerp(nail_c, (255, 255, 255), 0.5)))
        if hurt and st >= HIT and not snipped:
            k = _nh_ease((st - HIT) / 3.8); dark = _nh_ease((st - HIT - 0.3) / 4.2)
            if st >= TOP1: k, dark = 1.0, 1.0
            col = _nh_lerp((196, 30, 44), bruise, dark); core = _nh_lerp((150, 16, 34), _nh_k(bruise, 0.6), dark)
            pulse = 1.0 + (0.07 * max(0.0, math.sin((st - 4.0) * TAU / 0.78)) ** 6 if 4.0 < st < 6.0 else 0.0)
            R = nwi * (0.18 + 0.26 * k) * pulse * (0.62 if st >= TOP1 else 1.0)
            bx, by = fx, n0 + nhi * 0.46 - shift
            for (ox, oy, rs) in blobs: p.drawCircle(bx + ox * R * 1.4, by + oy * R * 1.4, R * rs, _nh_p(col))
            for (ox, oy, rs) in blobs[:5]: p.drawCircle(bx + ox * R * 0.8, by + oy * R * 0.8, R * rs * 0.6, _nh_p(core))
        p.restore()
        p.drawRRect(rr, _nh_p(_nh_k(skin, 0.7), stroke=max(0.5, 1.0 / z)))
        if hurt and CLIP <= st < SNIP + 1.2:
            draw_clipper(p, st, fx, ft, nwi, n0)

    def draw_clipper(p, st, fx, ft, nwi, n0):
        if st < SNIP:
            k = _nh_ease((st - CLIP) / 0.55); ox, oy = (1 - k) * 40, -(1 - k) * 30
            p.save(); p.translate(ox, oy)
            body = skia.Path(); cy_ = ft + 0.5
            body.moveTo(fx - nwi * 0.75, cy_ - 2); body.lineTo(fx + 30, cy_ - 9); body.lineTo(fx + 34, cy_ - 2); body.lineTo(fx + 30, cy_ + 5); body.lineTo(fx - nwi * 0.75, cy_ + 1); body.close()
            p.drawPath(body, _nh_p((168, 174, 186))); p.drawPath(body, _nh_p((70, 74, 84), stroke=0.5))
            p.drawRect(skia.Rect(fx - nwi * 0.75, cy_ - 0.6, fx + 20, cy_ + 0.2), _nh_p((90, 94, 104)))
            p.drawCircle(fx + 24, cy_ - 2, 1.6, _nh_p((90, 94, 104))); p.drawRect(skia.Rect(fx + 2, cy_ - 6, fx + 30, cy_ - 4.8), _nh_p((226, 230, 236)))
            p.restore()
        else:  # the snipped piece flies off, clipper backs away
            k = (st - SNIP) / 1.2
            p.save(); p.translate(fx + 26 * k, ft - 2 - 40 * k + 50 * k * k); p.rotate(300 * k)
            a = int(255 * max(0.0, 1 - k)); sh = top_shift(SNIP)
            piece = skia.RRect.MakeRectXY(skia.Rect(-nwi / 2, -sh - 1.5, nwi / 2, 1.0), nwi * 0.34, nwi * 0.34)
            p.drawRRect(piece, _nh_p((250, 244, 236), a))
            p.drawCircle(0, -sh * 0.55, nwi * 0.22, _nh_p(bruise, a)); p.restore()

    def draw_hammer(p, st):
        H0 = (cx + 44.0, ftop - 62.0, 25.0); Hw = (cx + 52.0, ftop - 74.0, 29.0); H1 = (cx, nyc, nw * 0.62); Hoff = (cx + 120.0, ftop - 150.0, 34.0)
        if HIT + 0.9 < st < OUT + 0.4: return
        if st >= OUT + 0.4: hx, hy, r = _nh_lerp(Hoff, H0, _nh_ease((st - OUT - 0.4) / (END - OUT - 0.9)))
        elif st < 0.4: hx, hy, r = H0
        elif st < HIT - 0.45: hx, hy, r = _nh_lerp(H0, Hw, _nh_ease((st - 0.4) / (HIT - 0.85)))
        elif st < HIT: k = ((st - (HIT - 0.45)) / 0.45) ** 2; hx, hy, r = _nh_lerp(Hw, H1, k)
        elif st < HIT + 0.15: hx, hy, r = H1
        else: k = _nh_ease((st - HIT - 0.15) / 0.75); hx, hy, r = _nh_lerp(H1, Hoff, k)
        hgt = (r - H1[2]) / (H0[2] - H1[2] + 1e-6)
        p.drawOval(skia.Rect(hx - r + 6 * hgt, hy - r * 0.8 + 10 * hgt, hx + r + 6 * hgt, hy + r * 0.8 + 10 * hgt), _nh_p((0, 0, 0), int(70 - 30 * hgt)))
        ang = math.radians(-38); L = 150
        hp = skia.Path(); ux, uy = math.cos(ang), math.sin(ang); vx, vy = -uy, ux; hw_ = r * 0.32
        hp.moveTo(hx + vx * hw_, hy + vy * hw_); hp.lineTo(hx + ux * L + vx * hw_, hy + uy * L + vy * hw_)
        hp.lineTo(hx + ux * L - vx * hw_, hy + uy * L - vy * hw_); hp.lineTo(hx - vx * hw_, hy - vy * hw_); hp.close()
        p.drawPath(hp, _nh_p((150, 96, 52))); p.drawPath(hp, _nh_p((92, 56, 30), stroke=1.0))
        p.drawLine(hx + ux * r, hy + uy * r, hx + ux * L, hy + uy * L, _nh_p((186, 128, 74), stroke=r * 0.12))
        p.drawCircle(hx, hy, r, _nh_p((70, 74, 86))); p.drawCircle(hx, hy, r * 0.9, _nh_p((146, 152, 164)))
        p.drawCircle(hx, hy, r * 0.72, _nh_p((170, 176, 188))); p.drawCircle(hx - r * 0.34, hy - r * 0.34, r * 0.24, _nh_p((236, 240, 246)))

    def draw_xs(p, st):
        p.clear(_nh_c((8, 8, 12)))
        g = growth(st); w = pocket_w(st); pyc = 180.0 - g
        z = 1.0 + 0.12 * _nh_ease((st - XS1) / 2.0) - 0.12 * _nh_ease((st - 15.4) / 1.5)
        p.save(); p.translate(LW / 2, LH / 2); p.scale(z, z); p.translate(-98, -146)
        outer = skia.Path(); outer.moveTo(52, 400); outer.lineTo(52, 110); outer.arcTo(skia.Rect(52, 61, 150, 159), 180, 180, False); outer.lineTo(150, 400); outer.close()
        p.drawPath(outer, _nh_p((236, 166, 156)))
        inner = skia.Path(); inner.moveTo(57, 400); inner.lineTo(57, 110); inner.arcTo(skia.Rect(57, 66, 145, 154), 180, 180, False); inner.lineTo(145, 400); inner.close()
        p.drawPath(inner, _nh_p((206, 92, 104)))
        fatp = skia.Path(); fatp.moveTo(63, 400); fatp.lineTo(63, 112); fatp.arcTo(skia.Rect(63, 72, 139, 148), 180, 180, False); fatp.lineTo(139, 400); fatp.close()
        p.drawPath(fatp, _nh_p((238, 198, 104)))
        p.save(); p.clipPath(fatp)
        for (fx_, fy_) in fat: p.drawCircle(fx_, fy_, 5.2, _nh_p((212, 164, 74), stroke=1.0))
        p.restore()
        bone = skia.Path(); bone.moveTo(80, 400); bone.lineTo(84, 300); bone.lineTo(88, 250); bone.lineTo(84, 190); bone.lineTo(80, 150)
        bone.arcTo(skia.Rect(80, 112, 124, 168), 180, 180, False); bone.lineTo(120, 190); bone.lineTo(116, 250); bone.lineTo(120, 300); bone.lineTo(124, 400); bone.close()
        p.drawPath(bone, _nh_p((242, 234, 210)))
        p.save(); p.clipPath(bone)
        for (dx, dy) in bone_dots: p.drawRect(skia.Rect(dx, dy, dx + 1.6, dy + 1.6), _nh_p((222, 202, 150)))
        p.restore(); p.drawPath(bone, _nh_p((252, 248, 238), stroke=1.2))
        vp = skia.Path(); vp.moveTo(67, 400); vp.lineTo(67, 150); vp.cubicTo(67, 84, 135, 84, 135, 150); vp.lineTo(135, 400)
        p.drawPath(vp, _nh_p((150, 18, 36), stroke=2.2))
        for k in range(7):
            yy = 200 + k * 24; p.drawLine(67, yy, 60, yy - 8, _nh_p((170, 26, 44), stroke=1.2))
        # nail bed (pushed right by the pocket)
        p.drawRect(skia.Rect(52 + w, 100, 60 + w * 0.4, 290), _nh_p((198, 50, 64)))
        # pocket + red cells (ride up with the nail)
        if w > 0.2:
            p.drawOval(skia.Rect(51, pyc - 42, 52 + w + 1.5, pyc + 42), _nh_p(_nh_lerp((150, 20, 36), _nh_k(bruise, 0.7), _nh_ease((st - 12.2) / 1.6))))
        nvis = int(np.clip((st - XS1 - 0.2) / 3.4, 0, 1) * NC)
        dark = _nh_ease((st - 12.2) / 1.6)
        ccol = _nh_lerp((214, 36, 52), bruise, dark); chi = _nh_lerp((250, 110, 120), _nh_k(bruise, 1.6), dark)
        for i in range(nvis):
            e = st - ceat[i]
            if e > 0.25: continue
            sc = 1.0 if e < 0 else 1 - e / 0.25
            span = max(1.0, w - 2.0); x = 52.5 + cu[i] * span; y = pyc + cv[i] * 38 * math.sqrt(max(0.05, 1 - (2 * cu[i] - 1) ** 2))
            p.drawRect(skia.Rect(x - 1.4 * sc, y - 1.4 * sc, x + 1.4 * sc, y + 1.4 * sc), _nh_p(ccol))
            p.drawRect(skia.Rect(x - 1.4 * sc, y - 1.4 * sc, x - 0.4 * sc, y - 0.4 * sc), _nh_p(chi))
        # the leak: spurting cells from the torn vessel
        if XS1 <= st < 10.4:
            for k in range(6):
                u = ((st * 1.7 + k / 6) % 1.0); x = 66 - u * 10; y = 182 + math.sin(k * 2.1) * 4 * u
                p.drawRect(skia.Rect(x - 1, y - 1, x + 1, y + 1), _nh_p((220, 40, 56)))
        if st >= 10.4:  # platelet plug
            k = _nh_ease((st - 10.4) / 1.4)
            for q in range(12):
                a0 = q * 2.39; sx_, sy_ = 70 + 14 * math.cos(a0), 182 + 30 * math.sin(a0)
                x = sx_ + (61 + (q % 3) * 1.6 - sx_) * k; y = sy_ + (178 + (q // 3) * 2.2 - sy_) * k
                p.drawRect(skia.Rect(x - 1, y - 1, x + 1.2, y + 1.2), _nh_p((168, 120, 220)))
        if 13.9 <= st < 17.4:  # macrophages
            a = min(1.0, (st - 13.9) / 0.4, (17.4 - st) / 0.4)
            for q in range(3):
                ph = st * 1.6 + q * 2.1; x = 58 + w + 2 + 2.5 * math.sin(ph * 1.3); y = pyc - 26 + q * 26 + 8 * math.sin(ph)
                p.drawCircle(x, y, 5.0, _nh_p((240, 158, 58), int(255 * a))); p.drawCircle(x + 1.0, y - 0.8, 1.8, _nh_p((120, 60, 20), int(255 * a)))
                p.drawRect(skia.Rect(x - 3.4, y + 1.0, x - 2.2, y + 2.2), _nh_p((255, 214, 120), int(255 * a)))
        # nail plate: old nail rides up, new nail from the root
        tipy = 92.0 - g; root = 288.0
        p.drawRect(skia.Rect(45, tipy, 51.5, root - g), _nh_p((240, 214, 210)))
        if g > 0: p.drawRect(skia.Rect(45, root - g, 51.5, root), _nh_p((252, 228, 232)))
        p.drawRect(skia.Rect(45, tipy, 46.2, root), _nh_p((255, 246, 244)))
        p.drawRect(skia.Rect(50.6, tipy, 51.5, root), _nh_p((206, 170, 170)))
        if w > 0.2 and st >= 13.9:  # the stain baked into the underside of the nail
            p.drawRect(skia.Rect(49.6, pyc - 30, 51.5, pyc + 30), _nh_p(_nh_k(bruise, 0.9)))
        # matrix (root) + cuticle fold
        mcol = (236, 110, 150) if 15.9 <= st < 18.0 and int(st * 4) % 2 == 0 else (222, 96, 126)
        p.drawRect(skia.Rect(46, 282, 58, 300), _nh_p(mcol))
        fold = skia.RRect.MakeRectXY(skia.Rect(36, 262, 53, 330), 7, 7); p.drawRRect(fold, _nh_p((236, 166, 156)))
        p.drawRect(skia.Rect(36, 270, 41, 400), _nh_p((236, 166, 156)))
        # callout brackets on the feature this beat is about
        bi = int(np.searchsorted(bstart, st, side="right") - 1)
        box = {3: (54, 168, 74, 194), 4: (47, pyc - 46, 64, pyc + 46), 5: (55, 168, 73, 192), 6: (47, pyc - 46, 64, pyc + 46),
               7: (50, pyc - 36, 72, pyc + 36), 8: (42, 276, 62, 306), 9: (44, pyc - 36, 58, pyc + 36)}.get(bi)
        if box and int(st * 3) % 2 == 0: _nh_brackets(p, *box, (255, 255, 255), 1.0, 4.0)
        p.restore()

    def draw_top(p, st, shake=(0.0, 0.0)):
        ccx, ccy, z = cam(st)
        p.clear(_nh_c(wood)); p.save(); p.translate(LW / 2 + shake[0], LH / 2 + shake[1]); p.scale(z, z); p.translate(-ccx, -ccy)
        draw_world(p, st, z); draw_hammer(p, st)
        if HIT <= st < HIT + 0.9:
            k = (st - HIT) / 0.9
            for q in range(8):
                a = q * TAU / 8 + 0.2; r0 = nw * (0.9 + 0.5 * k); r1 = r0 + nw * 0.45
                if int((st - HIT) * 12) % 3 != 2:
                    p.drawLine(cx + r0 * math.cos(a), nyc + r0 * math.sin(a), cx + r1 * math.cos(a), nyc + r1 * math.sin(a), _nh_p((236, 60, 72), stroke=2.2))
        if 2.0 <= st < 4.0 and int(st * 3) % 2 == 0:
            _nh_brackets(p, cx - nw * 0.75, ny0 - 3, cx + nw * 0.75, ny0 + nh + 3, (255, 255, 255), 0.4, 2.0)
        if HEAL <= st < OUT + 0.6:
            for (ox, oy, ph) in sparkles:
                v = math.sin((st - HEAL) * 5 + ph * TAU)
                if v > 0.2:
                    x, y = cx + ox * nw, nyc + oy * nh; s_ = 1.6 * v
                    p.drawRect(skia.Rect(x - 0.4, y - s_, x + 0.4, y + s_), _nh_p((255, 255, 255)))
                    p.drawRect(skia.Rect(x - s_, y - 0.4, x + s_, y + 0.4), _nh_p((255, 255, 255)))
        p.restore()
        if HIT <= st < HIT + 0.07: p.drawRect(skia.Rect(0, 0, LW, LH), _nh_p((255, 255, 255), 170))

    for f in range(nf):
        t = f / FPS; st = t / speed
        if dry: V.write(None); continue
        shake = (0.0, 0.0)
        if HIT <= st < HIT + 0.35:
            k = 1 - (st - HIT) / 0.35; shake = (3.5 * k * math.sin(st * 90), 3.0 * k * math.cos(st * 77))
        if st < XS0 or st >= TOP1 + 0.5:
            draw_top(p, st, shake)
        elif st < XS1 - 0.3:  # pixel wipe into the slice
            draw_top(p, st); draw_xs(p2, XS1); k = (st - XS0) / 0.5
            p.save(); p.clipRect(skia.Rect(0, 0, LW, LH * _nh_ease(k))); p.drawImage(S2.makeImageSnapshot(), 0, 0); p.restore()
            p.drawRect(skia.Rect(0, LH * _nh_ease(k), LW, LH * _nh_ease(k) + 2), _nh_p((255, 255, 255)))
        elif st < TOP1:
            draw_xs(p, st)
        else:
            draw_xs(p, TOP1 - 0.01); draw_top(p2, st); k = (st - TOP1) / 0.5
            p.save(); p.clipRect(skia.Rect(0, LH * (1 - _nh_ease(k)), LW, LH)); p.drawImage(S2.makeImageSnapshot(), 0, 0); p.restore()
            y_ = LH * (1 - _nh_ease(k)); p.drawRect(skia.Rect(0, y_ - 2, LW, y_), _nh_p((255, 255, 255)))
        c = fr.c
        c.drawImageRect(S.makeImageSnapshot(), skia.Rect(0, 0, W, H), nearest)
        if text:
            bi = int(np.searchsorted(bstart, st, side="right") - 1)
            if st < HIT - 0.15 or st > END - 1.0:
                a = 255 if st < HIT - 0.15 else int(255 * min(1.0, (st - (END - 1.0)) / 0.3))
                _nh_text(c, l1, W / 2, 168, 8, (255, 255, 255), a); _nh_text(c, l2, W / 2, 252, 8, (255, 214, 64), a)
            elif bi >= 0 and beats[bi][2]:
                tb, tm, cap = beats[bi]; u = st - tb
                if tm:
                    _nh_text(c, ">> " + tm, 48, 132, 6, (255, 255, 255), 255, center=False)
                    if int(st * 2) % 2 == 0: c.drawRect(skia.Rect(30, 144, 42, 168), fill_paint((236, 60, 72)))
                n_ch = int(len(cap) * min(1.0, u / 0.45)); shown = cap[:n_ch]
                lines = _nh_wrap(shown, 26) if shown else []
                full = _nh_wrap(cap, 26)
                for q, ln in enumerate(lines):
                    _nh_text(c, ln, W / 2, 222 + q * 60, 6, (255, 228, 120) if cap == "SNIP!" else (255, 255, 255), 255)
                if cap == "GOOD AS NEW" and u > 0.3:
                    _nh_text(c, "HEALED", W / 2, 222 + 60 * len(full) + 20, 8, (120, 236, 140), 255)
        V.write(fr)
    return V.close(A)


TEMPLATES = {"nail_heal": {"fn": nail_heal, "fit": None, "inspo": "in-20261205-10p8", "engine": "engine2",
                           "desc": "Chunky pixel-art explainer (180x320 canvas scaled 6x). Hammer smashes a fingernail on a wooden desk, blood blister spreads and throbs, slice to a fingertip cross-section and fast-forward the healing with a timer (vessel tears, trapped blood, platelets, dark clot, macrophages, new nail from the root, stain rides out), back on top: reaches the tip, snip, healed. Zooms out to the raised hammer so it loops. Chiptune bed, blips, thud+crash, heartbeat, pops, chomps, snip, chord.",
                           "knobs": ["skin (rgb)", "wood (rgb)", "finger (0-2)", "speed (1.0 = 29.6 s)", "bpm", "l1", "l2", "bruise (rgb)", "beats [(t, timer, caption)]"],
                           "title": "What happens when you smash your nail 🔨 #shorts #science"}}
