from auto_bounce2 import *
"""Inspo in-20261213-2klu (Bounce Theory): 'BITE FORCE LADDER - who breaks the ULTIMATE OBJECT?' (built 2026-12-13 from the real reel).

Look (matched to the reel): a blurry bright kitchen backdrop, a big cartoon animal head on the left biting an object that sits
on a steel pedestal, a dark HUD with "STEP n/N", the object's name in big white letters and its "BREAKS AT ... KG" in red,
an animal name chip, a force bar with a kg readout that fills while the jaws crush, a column of object pills on the right
(red = unbroken, green = broken, gold = the ultimate object), a comic label on every result (JUST BARELY! / NEW RECORD! /
CRACKED! / SO CLOSE!!). The animals escalate from a human to a T. rex; the ultimate object is just out of reach.

Sound: whoosh as each animal slides in, jaw click, deep chomp + rising tick ramp while the force builds, a crack/crunch
with debris and a bright chime on success, a low buzz on the near miss.

bite_force(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 27 s).
Knobs: rounds (animals between the human and the T. rex, 3-6), per (seconds per round), l1/l2, final_ratio (T. rex force / ultimate).
"""
from auto_inspo_sfx import _put, _whoosh, _thump, _clunk, _tick, _bell, _sparkle, _chime, _click, _hiss, _pop, _plastic, _beep

W_, H_ = 1080, 1920
YB = 1060.0; OX = 650.0; SC = 1.3           # object bottom y / x of the bite point


def _ease(u): u = min(1.0, max(0.0, u)); return u * u * (3 - 2 * u)
def _el(c, x, y, rx, ry, col, a=255): c.drawOval(skia.Rect(x - rx, y - ry, x + rx, y + ry), fill_paint(col, a))
def _rr(c, x0, y0, x1, y1, r, col, a=255, shader=None):
    p = fill_paint(col, a)
    if shader is not None: p.setShader(shader)
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x0, y0, x1, y1), r, r), p)
def _pg(c, pts, col, a=255): c.drawPath(polyline(pts, True), fill_paint(col, a))


ANIM = {
    "human": dict(name="HUMAN", L=78, body=(236, 184, 146), low=(222, 168, 130), kg=70, ears="round", teeth="flat", mane=None, eye="human"),
    "dog": dict(name="DOG", L=170, body=(184, 128, 78), low=(162, 108, 62), kg=150, ears="floppy", teeth="small", mane=None, eye="dot"),
    "wolf": dict(name="WOLF", L=190, body=(134, 138, 148), low=(112, 116, 126), kg=235, ears="point", teeth="small", mane=None, eye="dot"),
    "hyena": dict(name="HYENA", L=160, body=(196, 154, 92), low=(170, 130, 76), kg=300, ears="round", teeth="small", mane=(90, 62, 38), eye="dot"),
    "lion": dict(name="LION", L=170, body=(220, 168, 78), low=(196, 146, 64), kg=400, ears="round", teeth="small", mane=(150, 84, 34), eye="dot"),
    "gorilla": dict(name="GORILLA", L=135, body=(70, 68, 76), low=(52, 50, 58), kg=700, ears="round", teeth="flat", mane=None, eye="brow"),
    "shark": dict(name="GREAT WHITE", L=300, body=(116, 134, 154), low=(236, 240, 244), kg=1500, ears=None, teeth="tri", mane=None, eye="dot", fin=True),
    "croc": dict(name="SALTWATER CROC", L=390, body=(96, 132, 66), low=(150, 168, 96), kg=1700, ears=None, teeth="small", mane=None, eye="top", bumps=True),
    "hippo": dict(name="HIPPO", L=250, body=(152, 122, 152), low=(176, 142, 170), kg=1800, ears="round", teeth="tusk", mane=None, eye="dot"),
    "trex": dict(name="T. REX", L=340, body=(78, 142, 88), low=(120, 170, 110), kg=6100, ears=None, teeth="tri", mane=None, eye="rex", bumps=True),
}
MID = ["dog", "wolf", "hyena", "lion", "gorilla", "shark", "croc", "hippo"]
OBJS = ["WALNUT", "COFFEE MUG", "GLASS BOTTLE", "BRICK", "LIGHT BULB", "BOWLING BALL", "SAFE"]
OBJ_H = dict(WALNUT=92, **{"COFFEE MUG": 104, "GLASS BOTTLE": 196, "BRICK": 86, "LIGHT BULB": 150, "BOWLING BALL": 170, "SAFE": 160, "OLD PHONE": 176})
OBJ_COL = {"WALNUT": (150, 104, 64), "COFFEE MUG": (240, 240, 236), "GLASS BOTTLE": (120, 210, 180), "BRICK": (190, 74, 52),
           "LIGHT BULB": (255, 240, 160), "BOWLING BALL": (50, 70, 190), "SAFE": (120, 130, 140), "OLD PHONE": (50, 54, 60)}


def _obj(c, name, ox, yb, dent=0.0):
    h = OBJ_H[name]; col = OBJ_COL[name]
    if name == "WALNUT":
        _el(c, ox, yb - h / 2, 62, h / 2, col); _el(c, ox - 12, yb - h / 2 - 12, 34, 22, mix(col, (255, 255, 255), 0.28), 160)
        c.drawArc(skia.Rect(ox - 50, yb - h + 6, ox + 50, yb - 4), 60, 60, False, stroke_paint(mix(col, (0, 0, 0), 0.4), 5))
        c.drawLine(ox, yb - h + 4, ox, yb - 6, stroke_paint(mix(col, (0, 0, 0), 0.45), 5))
    elif name == "COFFEE MUG":
        c.drawArc(skia.Rect(ox + 36, yb - 82, ox + 96, yb - 22), -90, 180, False, stroke_paint((236, 236, 232), 16))
        _rr(c, ox - 58, yb - h, ox + 58, yb, 14, col); _rr(c, ox - 58, yb - h, ox - 30, yb, 12, (255, 255, 255), 90)
        _el(c, ox, yb - h + 8, 52, 10, (90, 56, 36)); _rr(c, ox - 58, yb - 30, ox + 58, yb - 14, 3, (232, 90, 76), 220)
    elif name == "GLASS BOTTLE":
        _rr(c, ox - 52, yb - 120, ox + 52, yb, 16, col, 210); _rr(c, ox - 20, yb - h, ox + 20, yb - 100, 8, col, 210)
        _rr(c, ox - 22, yb - h - 8, ox + 22, yb - h + 8, 4, (200, 70, 60)); _rr(c, ox - 40, yb - 112, ox - 26, yb - 8, 6, (255, 255, 255), 130)
        _rr(c, ox - 34, yb - 70, ox + 34, yb - 30, 4, (245, 240, 220), 230)
    elif name == "BRICK":
        _rr(c, ox - 110, yb - h, ox + 110, yb, 6, col); c.drawRect(skia.Rect(ox - 110, yb - h, ox + 110, yb - h + 12), fill_paint((255, 255, 255), 40))
        for k in range(-1, 2): _el(c, ox + k * 62, yb - h / 2, 16, 12, mix(col, (0, 0, 0), 0.35))
    elif name == "LIGHT BULB":
        _rr(c, ox - 26, yb - 44, ox + 26, yb, 6, (150, 150, 158))
        for k in range(3): c.drawLine(ox - 26, yb - 38 + k * 12, ox + 26, yb - 38 + k * 12, stroke_paint((100, 100, 108), 3))
        _el(c, ox, yb - 94, 62, 62, col, 235); _el(c, ox - 20, yb - 116, 16, 10, (255, 255, 255), 200)
        c.drawPath(polyline([(ox - 12, yb - 48), (ox - 10, yb - 92), (ox + 10, yb - 92), (ox + 12, yb - 48)]), stroke_paint((120, 90, 40), 3))
    elif name == "BOWLING BALL":
        c.drawImageRect(sphere((50, 70, 190), 128, 0.9, 0.6), skia.Rect(ox - 85, yb - 170, ox + 85, yb), skia.SamplingOptions(skia.FilterMode.kLinear), None)
        for (dx, dy) in ((-14, -128), (16, -132), (2, -104)): _el(c, ox + dx, yb + dy, 9, 9, (10, 12, 40))
    elif name == "SAFE":
        _rr(c, ox - 90, yb - h, ox + 90, yb, 10, col, shader=skia.GradientShader.MakeLinear([(ox - 90, 0), (ox + 90, 0)], [rgb((150, 158, 168)), rgb((96, 104, 114))]))
        _rr(c, ox - 70, yb - h + 16, ox + 70, yb - 16, 6, (70, 78, 88), 120)
        _el(c, ox, yb - h / 2, 30, 30, (210, 212, 216)); _el(c, ox, yb - h / 2, 10, 10, (60, 60, 66)); c.drawLine(ox, yb - h / 2, ox + 18, yb - h / 2 - 16, stroke_paint((60, 60, 66), 5))
        for sx in (-84, 84):
            _rr(c, ox + sx - 5, yb - h + 26, ox + sx + 5, yb - h + 50, 3, (60, 60, 66)); _rr(c, ox + sx - 5, yb - 50, ox + sx + 5, yb - 26, 3, (60, 60, 66))
    elif name == "OLD PHONE":
        c.drawCircle(ox, yb - h / 2, 130, skia.Paint(Shader=skia.GradientShader.MakeRadial((ox, yb - h / 2), 130, [rgb((255, 200, 60), 110), rgb((255, 200, 60), 0)])))
        _rr(c, ox - 52, yb - h, ox + 52, yb, 14, (52, 56, 62)); _rr(c, ox - 40, yb - h + 14, ox + 40, yb - h + 54, 5, (130, 170, 120))
        for r_ in range(3):
            for k in range(3): _rr(c, ox - 36 + k * 26, yb - h + 68 + r_ * 24, ox - 16 + k * 26, yb - h + 86 + r_ * 24, 4, (190, 194, 200))
        c.drawLine(ox + 30, yb - h, ox + 30, yb - h - 46, stroke_paint((52, 56, 62), 8))
        c.drawPath(polyline([(ox + 4, yb - h + 20), (ox + 20, yb - h + 40), (ox + 10, yb - h + 52), (ox + 28, yb - h + 70)]), stroke_paint((255, 255, 255), 3, int(230 * dent)))
        c.drawRect(skia.Rect(ox - 52, yb - h, ox + 52, yb - h + 8), fill_paint((255, 255, 255), 20))
    # pedestal
    return h


def _pedestal(c, ox, ytop):
    _rr(c, ox - 70, ytop, ox + 70, ytop + 18, 6, (150, 154, 162))
    _rr(c, ox - 44, ytop + 18, ox + 44, YB + 90, 4, (110, 114, 122), shader=skia.GradientShader.MakeLinear([(ox - 44, 0), (ox + 44, 0)], [rgb((70, 74, 82)), rgb((178, 182, 190)), rgb((70, 74, 82))]))
    _rr(c, ox - 120, YB + 84, ox + 120, YB + 108, 8, (74, 78, 86))


def _head(c, kind, theta, hx, hy, tt):
    p = ANIM[kind]; L = p["L"]; body, low = p["body"], p["low"]
    c.save(); c.translate(hx, hy)
    if p["mane"]:
        for k in range(18):
            a = TAU * k / 18; _pg(c, [(math.cos(a - 0.2) * 150 - 20, math.sin(a - 0.2) * 150 - 50), (math.cos(a) * (205 if kind == "lion" else 175) - 20, math.sin(a) * (205 if kind == "lion" else 175) - 50),
                                   (math.cos(a + 0.2) * 150 - 20, math.sin(a + 0.2) * 150 - 50)], p["mane"])
        _el(c, -20, -50, 150, 150, mix(p["mane"], (0, 0, 0), 0.12))
    # ears
    if p["ears"] == "round": _el(c, -40, -190 if kind != "human" else -150, 44, 44, mix(body, (0, 0, 0), 0.2)); _el(c, -40, -190 if kind != "human" else -150, 24, 24, mix(body, (255, 180, 170), 0.4))
    elif p["ears"] == "point": _pg(c, [(-110, -120), (-90, -250), (-20, -150)], body); _pg(c, [(-96, -132), (-88, -214), (-48, -150)], (60, 56, 64))
    elif p["ears"] == "floppy": _el(c, -80, -100, 52, 110, mix(body, (0, 0, 0), 0.45)); _el(c, -80, -100, 38, 92, mix(body, (0, 0, 0), 0.32))
    # neck / body mass
    _el(c, -90, 20, 190, 120, mix(body, (0, 0, 0), 0.18))
    # mouth interior + lower jaw
    c.save(); c.rotate(math.degrees(theta))
    _pg(c, [(-14, -10), (L * 0.97, -14), (L * 0.95, 36 + L * 0.06), (L * 0.55, 66 + L * 0.06), (-14, 60)], low)
    _pg(c, [(-14, -12), (L * 0.97, -16), (L * 0.97, -2), (-14, 4)], (190, 60, 76))
    tk = p["teeth"]
    if tk != "flat":
        n = 12 if tk in ("small", "tri") else 3; w = (L * 0.7) / n; hh = {"small": 17, "tri": 30, "tusk": 22}.get(tk, 12) if tk != "tusk" else 46
        for k in range(n):
            x = L * 0.28 + k * w if tk != "tusk" else L * 0.45 + k * 36
            _pg(c, [(x, -12), (x + w * 0.9 if tk != "tusk" else x + 26, -12), (x + w * 0.45 if tk != "tusk" else x + 13, -12 - hh)], (250, 248, 238))
    else:
        for k in range(5): _rr(c, L * 0.18 + k * 13, -30, L * 0.18 + k * 13 + 11, -10, 2, (250, 248, 238))
    c.restore()
    # mouth dark wedge between jaws
    pts = [(0, -12), (L * 0.97, -14), (L * 0.97 * math.cos(theta), L * 0.97 * math.sin(theta) - 14 * math.cos(theta)), (0, 40)]
    # (drawn under the jaws visually by being drawn before the upper jaw)
    _pg(c, pts, (70, 18, 30), 230)
    # upper jaw + skull
    up = [(-70, -170), (L * 0.45, -128), (L, -82 if kind != "croc" else -70), (L, -26), (L * 0.5, -22), (-14, -20)]
    _pg(c, up, body)
    _pg(c, [(-70, -170), (L * 0.45, -128), (L, -84 if kind != "croc" else -72), (L, -66), (L * 0.45, -112), (-60, -150)], mix(body, (255, 255, 255), 0.18), 170)
    _el(c, -22, -88, 118, 108, body); _el(c, -40, -118, 70, 44, mix(body, (255, 255, 255), 0.16), 140)
    if p.get("bumps"):
        for k in range(8): _el(c, -30 + k * (L * 0.12), -150 + k * 7 if kind == "croc" else -170 + k * 8, 14, 10, mix(body, (0, 0, 0), 0.25))
    if p.get("fin"): _pg(c, [(-60, -180), (-110, -300), (20, -180)], mix(body, (0, 0, 0), 0.12))
    if p["teeth"] != "flat":
        n = 12 if p["teeth"] in ("small", "tri") else 4; w = (L * 0.7) / n; hh = {"small": 17, "tri": 32, "tusk": 22}.get(p["teeth"], 20)
        for k in range(n if p["teeth"] != "tusk" else 3):
            x = L * 0.28 + k * w if p["teeth"] != "tusk" else L * 0.5 + k * 40
            _pg(c, [(x, -24), (x + w * 0.9 if p["teeth"] != "tusk" else x + 26, -24), (x + w * 0.45 if p["teeth"] != "tusk" else x + 13, -24 + hh)], (250, 248, 238))
    else:
        for k in range(5): _rr(c, L * 0.18 + k * 13, -34, L * 0.18 + k * 13 + 11, -16, 2, (250, 248, 238))
    ek = p["eye"]
    if ek == "top": _el(c, L * 0.12, -150, 20, 18, (230, 200, 60)); _el(c, L * 0.12 + 3, -150, 6, 15, (10, 10, 10))
    elif ek == "rex": _el(c, L * 0.12 + 20, -110, 17, 17, (255, 150, 40)); _el(c, L * 0.12 + 22, -110, 6, 12, (10, 10, 10)); c.drawLine(L * 0.12, -138, L * 0.12 + 46, -122, stroke_paint((30, 50, 30), 8))
    else:
        ex, ey = L * 0.14 + 36, -108
        _el(c, ex, ey, 19, 19, (252, 252, 250)); _el(c, ex + 4, ey + 1, 9, 9, (20, 14, 12)); _el(c, ex + 1, ey - 3, 3, 3, (255, 255, 255))
        c.drawLine(ex - 26, ey - 26, ex + 24, ey - 14, stroke_paint(mix(body, (0, 0, 0), 0.6), 9))
    if kind == "human":
        c.drawPath(polyline([(-90, -150), (-70, -230), (40, -250), (90, -190), (40, -150)], True), fill_paint((54, 38, 28)))
        _el(c, 20, -52, 14, 12, mix(body, (0, 0, 0), 0.15))
    _el(c, L - 18, -66, 7, 5, (40, 28, 30))
    c.restore()


def _plan(seed, rounds, final_ratio):
    rng = np.random.default_rng(seed)
    mids = [MID[i] for i in sorted(rng.choice(len(MID), rounds, replace=False))]
    animals = ["human"] + sorted(mids, key=lambda k: ANIM[k]["kg"]) + ["trex"]
    objs = [OBJS[i] for i in sorted(rng.choice(len(OBJS), len(animals) - 1, replace=False))] + ["OLD PHONE"]
    out = []
    for i, (a, o) in enumerate(zip(animals, objs)):
        F = ANIM[a]["kg"] * float(rng.uniform(0.96, 1.08))
        if i == 0: need = 66; F = 70.0
        elif a == "trex": need = 6500; F = 6500 * final_ratio
        else: need = F * float(rng.uniform(0.70, 0.93))
        out.append(dict(a=a, o=o, F=int(round(F)), need=int(round(need)), ok=(F >= need)))
    return out


def bite_force(path, seed=1, text=True, dry=False, rounds=5, per=3.5, final_ratio=0.94,
               l1="BITE FORCE CHALLENGE", l2="WHO BREAKS THE ULTIMATE OBJECT?"):
    rng = np.random.default_rng(seed)
    rounds = int(min(6, max(3, rounds))); R = _plan(seed, rounds, final_ratio); N = len(R)
    LAB = ["JUST BARELY!", "NEW RECORD!", "CRACKED!", "NEW RECORD!", "CRACKED!", "NEW RECORD!", "CRACKED!"]
    t_in, t_open, t_chomp, t_crush, t_out = 0.40, 0.95, 1.12, 2.10, per
    total = 0.0 + N * per + 0.5
    A = Audio(); V = Writer(path, dry); fr = Frame()
    A.tone(0, E.midi(41), 0.13, total, "pad"); A.tone(0, E.midi(48), 0.08, total, "pad")
    # per-round timing and sound
    for i, r in enumerate(R):
        t0 = i * per
        h = OBJ_H[r["o"]]
        xb = ANIM[r["a"]]["L"] * 0.72; th_c = math.asin(min(0.9, (h + 8) / max(xb, 120)))
        r["th_c"] = th_c; r["th_o"] = th_c + 0.55
        # crack moment
        if r["ok"]:
            frac = r["need"] / r["F"]; u = frac ** (1 / 0.75)             # force(u) = F * u**0.75 (ease-out-ish)
            r["tc"] = t_chomp + 0.05 + (t_crush - t_chomp - 0.05) * min(0.9, max(0.35, u))
        else: r["tc"] = None
        _put(A, t0 + 0.02, _whoosh(0.45, 300, 1500, 0.4, seed=i), 0.3)
        _put(A, t0 + t_open, _click(2400, 0.05), 0.4); A.tone(t0 + t_open, 180 + 14 * i, 0.12, 0.3, "boing")
        _put(A, t0 + t_chomp, _clunk(95, 0.45), 0.55); _put(A, t0 + t_chomp, _thump(70, 0.3), 0.5)
        end = r["tc"] if r["ok"] else t_crush
        n = int((end - t_chomp) / 0.055)
        for k in range(n): _put(A, t0 + t_chomp + 0.04 + k * 0.055, _tick(900 + 1700 * (k / max(1, n)), 0.05), 0.20 + 0.12 * k / max(1, n))
        if r["ok"]:
            tc = t0 + r["tc"]
            A.tone(tc, 90, 0.6, 0.6, "crash"); _put(A, tc, _pop(220, 0.3, seed=i), 0.6)
            if r["o"] in ("GLASS BOTTLE", "LIGHT BULB", "COFFEE MUG"): _put(A, tc, _bell(2637, 0.9, 1.0), 0.22); _put(A, tc + 0.03, _sparkle(0.8, 3200, seed=i), 0.3)
            else: _put(A, tc, _clunk(180, 0.5), 0.45)
            _put(A, tc + 0.1, _hiss(0.5, 3000, seed=i), 0.12)
            A.note(tc + 0.15, 67 + 2 * i, 0.18, 0.8, "chime"); A.note(tc + 0.28, 74 + 2 * i, 0.15, 0.8, "chime")
        else:
            tf = t0 + t_crush + 0.05
            A.tone(tf, 120, 0.3, 0.5, "boing"); _put(A, tf, _thump(60, 0.4), 0.45); A.tone(tf + 0.15, 98, 0.22, 0.6, "boing")
    if PREV: total = min(total, PREV)
    for f in range(int(total * FPS)):
        t = f / FPS
        if dry: V.write(None); continue
        i = min(int(t // per), N - 1); r = R[i]; tau = t - i * per
        p = ANIM[r["a"]]; L = p["L"]; h = OBJ_H[r["o"]]
        # ----- backdrop: blurry bright kitchen
        fr.clear((246, 232, 204), (226, 206, 170)); c = fr.c
        for (bx, by, rr_, col) in ((120, 250, 220, (190, 130, 80)), (520, 160, 260, (214, 168, 110)), (930, 260, 230, (170, 108, 70)), (200, 1180, 190, (230, 90, 70)),
                                   (320, 1230, 150, (110, 190, 90)), (960, 1130, 190, (120, 80, 60))):
            c.drawCircle(bx, by, rr_, fill_paint(col, 90, blur=70))
        c.drawRect(skia.Rect(0, YB + 142, W, H), fill_paint((236, 232, 220), shader=skia.GradientShader.MakeLinear([(0, YB + 142), (0, H)], [rgb((238, 234, 224)), rgb((214, 208, 196))])))
        c.drawRect(skia.Rect(0, YB + 140, W, YB + 148), fill_paint((170, 160, 140), 140))
        # ----- phase values
        slide = 1 - _ease(tau / t_in)
        th_o = r["th_o"]; th_c = r["th_c"]
        cracked = r["ok"] and tau >= r["tc"]
        if tau < t_open - 0.3: theta = 0.04 + (th_o - 0.04) * _ease((tau - 0.15) / 0.5) * 0
        theta = 0.05
        if tau >= 0.35: theta = 0.05 + (th_o - 0.05) * _ease((tau - 0.35) / 0.55)
        if tau >= t_chomp: theta = th_o + (th_c - th_o) * _ease((tau - t_chomp) / 0.12)
        if cracked: theta = th_c + (0.07 - th_c) * _ease((tau - r["tc"]) / 0.12)
        if (not r["ok"]) and tau > t_crush + 0.05: theta = th_c + (th_o - th_c) * _ease((tau - t_crush - 0.05) / 0.3)
        crush = tau >= t_chomp + 0.12 and not cracked and (r["ok"] or tau < t_crush + 0.05)
        shake = (math.sin(t * 90) * 4 * min(1, (tau - t_chomp) / 0.5)) if crush else 0.0
        if cracked and tau - r["tc"] < 0.25: shake = math.sin(t * 120) * 10 * (1 - (tau - r["tc"]) / 0.25)
        hy = YB - h + 22
        hx = OX - L * 0.72 - 330 * slide
        c.save(); c.translate(OX, YB); c.scale(SC, SC); c.translate(-OX, -YB)
        # ----- pedestal + object
        _pedestal(c, OX, YB)
        dent = 0.0 if r["ok"] else min(1.0, max(0.0, (tau - t_chomp - 0.4) / 0.6))
        if not cracked: _obj(c, r["o"], OX + (shake * 0.4), YB, dent)
        # ----- debris
        if cracked:
            ca = tau - r["tc"]; rg = np.random.default_rng(i * 31 + 5)
            col = OBJ_COL[r["o"]]
            for k in range(34):
                a = rg.uniform(-math.pi * 0.95, -math.pi * 0.05); v = rg.uniform(250, 950)
                px = OX + math.cos(a) * v * ca * 0.8; py = YB - h / 2 + math.sin(a) * v * ca + 1800 * ca * ca
                if py > YB + 100: continue
                sz = rg.uniform(7, 22); rot = rg.uniform(0, TAU) + ca * rg.uniform(-9, 9)
                pts = [(px + math.cos(rot + q * 2.1) * sz * (1 if q else 1.6), py + math.sin(rot + q * 2.1) * sz) for q in range(3)]
                _pg(c, pts, mix(col, (255, 255, 255), rg.uniform(0, 0.3)), int(255 * max(0, 1 - ca / 1.4)))
            for k in range(6): _el(c, OX + rg.uniform(-120, 120) * (1 + ca), YB - h / 2 + rg.uniform(-70, 60) - ca * 70, 40 + 90 * ca, 40 + 80 * ca, (240, 232, 215), int(110 * max(0, 1 - ca / 0.7)))
            if ca < 0.09: c.drawRect(skia.Rect(0, 0, W, H), fill_paint((255, 255, 255), int(180 * (1 - ca / 0.09))))
        # ----- head
        c.save(); c.translate(shake * 0.4, shake * 0.2); _head(c, r["a"], theta, hx, hy, t); c.restore()
        c.restore()
        # ----- force readout
        fk = 0.0
        if tau >= t_chomp + 0.1:
            cap = (r["tc"] if r["ok"] else t_crush)
            uu = min(1.0, (tau - t_chomp - 0.1) / (cap - t_chomp - 0.1 + 1e-6))
            fk = r["F"] * (uu ** 0.75) if r["ok"] else r["F"] * (_ease(uu) ** 0.8)
            if cracked: fk = r["need"] + (r["F"] - r["need"]) * _ease((tau - r["tc"]) / 0.4)
            if not r["ok"] and tau >= t_crush: fk = r["F"]
        # ----- HUD
        if text:
            draw_text(c, l1, W / 2, 150, 54, WHITE, stroke=6); draw_text(c, l2, W / 2, 212, 42, YELLOW, stroke=6)
        _rr(c, 44, 262, 1036, 470, 24, (14, 14, 22), 235)
        ult = r["o"] == "OLD PHONE"
        draw_text(c, ("THE ULTIMATE OBJECT" if ult else f"STEP {i + 1}/{N}"), 80, 306, 28, (255, 190, 70) if ult else (255, 84, 90), stroke=0, align="left", shadow=False)
        draw_text(c, r["o"], 80, 388, 76, WHITE, stroke=0, align="left", shadow=False, maxw=600)
        draw_text(c, "BREAKS AT", 1000, 306, 26, GREY, stroke=0, shadow=False, align="left") if False else None
        wv = E._font(26).measureText("BREAKS AT"); draw_text(c, "BREAKS AT", 1000 - wv, 306, 26, GREY, stroke=0, align="left", shadow=False)
        kt = f"{r['need']:,} KG"; wk = E._font(70).measureText(kt); draw_text(c, kt, 1000 - wk, 388, 70, (255, 84, 90), stroke=0, align="left", shadow=False)
        chip = ANIM[r["a"]]["name"]; wc = E._font(32).measureText(chip) + 44
        _rr(c, 80, 410, 80 + wc, 452, 10, (245, 245, 245)); draw_text(c, chip, 80 + 22, 441, 32, (20, 20, 28), stroke=0, align="left", shadow=False)
        # ladder (right)
        for j in range(N):
            rj = R[j]; y = 1120 - j * 74
            done = (j < i) or (j == i and cracked); cur = (j == i)
            colp = (46, 160, 84) if done else ((120, 30, 40) if rj["o"] != "OLD PHONE" else (140, 100, 20))
            _rr(c, 930, y - 28, 1040, y + 28, 14, colp, 235)
            if cur: c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(930, y - 28, 1040, y + 28), 14, 14), stroke_paint((255, 255, 255), 4))
            _el(c, 958, y, 12, 12, OBJ_COL[rj["o"]] if rj["o"] != "OLD PHONE" else (255, 210, 70))
            draw_text(c, f"{rj['need']:,}", 978, y + 9, 22, WHITE, stroke=0, align="left", shadow=False, maxw=60)
        # bottom panel: bar
        _rr(c, 44, 1268, 886, 1440, 22, (14, 14, 22), 240)
        scale = max(r["need"], r["F"]) * 1.15
        kt2 = f"{int(fk):,}{'+' if (cracked and r['ok']) else ''} KG"
        draw_text(c, kt2, 80, 1352, 70, (255, 214, 70) if not cracked else (110, 235, 130), stroke=0, align="left", shadow=False)
        bx0, bx1, by = 80, 850, 1384
        _rr(c, bx0, by, bx1, by + 24, 12, (60, 22, 30))
        wfill = (bx1 - bx0) * min(1.0, fk / scale)
        if wfill > 4: _rr(c, bx0, by, bx0 + wfill, by + 24, 12, (110, 235, 130) if cracked else (255, 200, 50))
        tx = bx0 + (bx1 - bx0) * r["need"] / scale
        c.drawLine(tx, by - 10, tx, by + 34, stroke_paint((255, 255, 255), 4))
        # result label
        if cracked or ((not r["ok"]) and tau >= t_crush + 0.05):
            la = tau - (r["tc"] if r["ok"] else t_crush + 0.05)
            lab = LAB[min(i, len(LAB) - 1)] if r["ok"] else "SO CLOSE!!"
            if r["ok"] and i == 0: lab = "JUST BARELY!"
            elif r["ok"] and i > 0 and LAB[i % len(LAB)] == "JUST BARELY!": lab = "CRACKED!"
            sc = 1 + 0.4 * math.exp(-la * 9); cx_, cy_ = 540, 600 + (0 if True else 0)
            c.save(); c.translate(cx_, cy_); c.rotate(-5 if r["ok"] else 4); c.scale(sc, sc)
            draw_text(c, lab, 0, 0, 96, (255, 214, 60) if r["ok"] else (255, 84, 90), stroke=14, maxw=760); c.restore()
        V.write(fr)
    return V.close(A)
