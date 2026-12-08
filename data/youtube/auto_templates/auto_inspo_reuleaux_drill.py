from auto_bounce2 import *
"""Inspo in-20261207-01b8 (Bounce Theory): 'Spinning bit, square hole. Almost. How does it reach the corners?'

Navy stage, a brushed gunmetal plate with a square hole and a steel Reuleaux-triangle bit spinning inside it. Then the
explainer, all drawn live and exact:
  1. EQUILATERAL TRIANGLE (sides s) -> ARCS OF RADIUS s centred on the opposite corners -> REULEAUX TRIANGLE
  2. jaws: WIDTH BETWEEN THE JAWS 1.000000 s for the Reuleaux bit vs a PLAIN TRIANGLE whose width changes (live)
  3. WIDTH s IN EVERY DIRECTION, so it always fits a square of width s
  4. in the hole: the centre runs backwards round 4 elliptic arcs (BIT TURNS 1/3 -> CENTRE LAPS 1)
  5. zoom into a corner: NEVER CUT, the corners stay slightly round
  6. 98.77% of the square gets cut, area = (2*sqrt3 + pi/6 - 3) s^2, 1.23% never cut: 4 tiny corners  (loops to the hook)
Cyan construction lines, orange numbers, red for what fails. Soft pad, drill whirr, chimes on each step.

reuleaux_drill(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 31 s).
"""

RD_NAVY, RD_CYAN, RD_ORANGE, RD_RED = (17, 22, 37), (56, 189, 248), (245, 158, 11), (239, 68, 68)


def _rd_shape(s, n=90):
    """Reuleaux triangle of width s, centroid at 0: boundary points (3n,2) and vertices (3,2)."""
    R = s / math.sqrt(3); V = np.array([[R * math.cos(a), R * math.sin(a)] for a in (-math.pi / 2, math.pi / 6, 5 * math.pi / 6)])
    pts = []
    for i in range(3):
        c = V[i]; a = V[(i + 1) % 3]; b = V[(i + 2) % 3]
        a0 = math.atan2(a[1] - c[1], a[0] - c[0]); a1 = math.atan2(b[1] - c[1], b[0] - c[0])
        d = (a1 - a0 + math.pi) % TAU - math.pi
        for k in range(n): u = a0 + d * k / n; pts.append([c[0] + s * math.cos(u), c[1] + s * math.sin(u)])
    return np.array(pts), V


def _rd_rot(P, th):
    c, s_ = math.cos(th), math.sin(th); return P @ np.array([[c, s_], [-s_, c]])


def _rd_path(P):
    p = skia.Path(); p.addPoly([skia.Point(float(x), float(y)) for x, y in P], True); return p


RD_LOOKS = [((78, 86, 102), (176, 192, 214)), ((96, 80, 66), (214, 190, 150)), ((60, 66, 78), (200, 206, 216)), ((70, 84, 90), (170, 210, 214))]


def reuleaux_drill(path, seed=1, text=True, dry=False, s=600.0, spin=0.9, scene_secs=None, plate=None, bit=None,
                   l1="Spinning bit, square hole. Almost.", l2="How does it reach the corners?", hue_cyan=RD_CYAN):
    rng = np.random.default_rng(seed)
    lk = RD_LOOKS[(seed - 1) % len(RD_LOOKS)]; plate = plate or lk[0]; bit = bit or lk[1]
    if seed % 2 == 0: spin = -spin
    cx, cy = W / 2, 740.0; half = s / 2
    P0, V0 = _rd_shape(s)
    sc = scene_secs or [3.2, 5.4, 6.0, 2.8, 5.2, 4.2, 5.6]   # hook, build, jaws, every-dir, centre path, corner zoom, result
    T0 = np.r_[0, np.cumsum(sc)]; total = float(T0[-1])
    if PREV: total = min(total, PREV)

    def fit(th):
        P = _rd_rot(P0, th); mn, mx = P.min(0), P.max(0); off = -(mn + mx) / 2
        return P + off, off
    # swept region at 4x: which part of the square does the bit ever cover?
    k4 = 4; S4 = int(s * k4); surf = skia.Surface(S4, S4); cv = surf.getCanvas(); cv.clear(skia.Color(0, 0, 0, 255))
    wp = skia.Paint(AntiAlias=True); wp.setColor(skia.Color(255, 255, 255, 255))
    for th in np.linspace(0, TAU / 3, 1400, endpoint=False):
        P, _ = fit(th); cv.drawPath(_rd_path((P + half) * k4), wp)
    m = surf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[:, :, 0].astype(np.float32) / 255
    cut_frac = float(m.mean())
    unc = 1 - m; rgba = np.zeros((S4, S4, 4), np.uint8); rgba[..., 0] = 239; rgba[..., 1] = 68; rgba[..., 2] = 68; rgba[..., 3] = (unc * 255).astype(np.uint8)
    corner_img = skia.Image.fromarray(np.ascontiguousarray(rgba), colorType=skia.kRGBA_8888_ColorType)
    # centre path (one lap per 1/3 turn of the bit)
    cpath = np.array([fit(th)[1] for th in np.linspace(0, TAU / 3, 240)])
    A = Audio(); V = Writer(path, dry); fr = Frame(); nf = int(total * FPS)
    A.tone(0, E.midi(38), 0.07, total, "pad"); A.tone(0, E.midi(45), 0.05, total, "pad"); A.tone(0, E.midi(50), 0.03, total, "pad")
    # drill whirr while the bit spins in the hole
    for a_, b_ in ((T0[0], T0[1]), (T0[4], T0[5]), (T0[6], T0[7])):
        n_ = int((b_ - a_) * 44100); tt = np.arange(n_) / 44100
        w = (0.5 * np.sin(TAU * 110 * tt + 3 * np.sin(TAU * 3 * spin * tt)) + 0.25 * np.sin(TAU * 220 * tt)) * np.minimum(1, np.minimum(tt, (b_ - a_) - tt) * 4)
        A.clip(a_, (w * 0.05).astype(np.float32), 44100)
    for tt in [T0[1], T0[1] + 1.6, T0[1] + 3.6, T0[2], T0[2] + 3.0, T0[3], T0[4], T0[5], T0[5] + 1.6]:
        A.note(tt, 76 + int(rng.integers(0, 3)) * 2, 0.16, 0.8, "chime")
    A.tone(T0[5], 0, 0.15, 0.6, "whoosh"); A.tone(T0[6] - 0.2, 0, 0.15, 0.6, "whoosh")
    A.chord(T0[6] + 0.3, 64, 0.26)
    for q, n_ in enumerate([0, 4, 7, 12]): A.note(T0[6] + 0.45 + q * 0.09, 76 + n_, 0.14, 0.6, "chime")
    # brushed plate texture
    tex = None
    if not dry:
        PW = int(s + 180); yy, xx = np.mgrid[0:PW, 0:PW].astype(np.float32)
        n1 = rng.random((PW, 1)).astype(np.float32) * 0.5 + rng.random((PW, PW)).astype(np.float32) * 0.15
        base = np.array(plate, np.float32)[None, None] * (0.85 + 0.3 * n1[..., None]) * (1.05 - 0.15 * (xx + yy)[..., None] / (2 * PW))
        tex = skia.Image.fromarray(np.ascontiguousarray(np.dstack([np.clip(base, 0, 255).astype(np.uint8), np.full((PW, PW), 255, np.uint8)])), colorType=skia.kRGBA_8888_ColorType)

    def draw_plate(c, a=255):
        PW = s + 180; x0, y0 = cx - PW / 2, cy - PW / 2
        c.drawRoundRect(skia.Rect(x0 + 10, y0 + 18, x0 + PW + 10, y0 + PW + 18), 18, 18, fill_paint((0, 0, 0), int(0.5 * a), blur=18))
        c.save(); c.clipRRect(skia.RRect.MakeRectXY(skia.Rect(x0, y0, x0 + PW, y0 + PW), 18, 18), True)
        pa = skia.Paint(); pa.setAlphaf(a / 255); c.drawImage(tex, x0, y0, skia.SamplingOptions(), pa); c.restore()
        c.drawRect(skia.Rect(cx - half, cy - half, cx + half, cy + half), fill_paint((12, 14, 22), a))
        c.drawRect(skia.Rect(cx - half, cy - half, cx + half, cy + half), stroke_paint((0, 0, 0), 14, int(a * 0.5), blur=8))
        c.drawRect(skia.Rect(cx - half, cy - half, cx + half, cy + half), stroke_paint((150, 158, 175), 2, int(a * 0.6)))

    def draw_bit(c, P, Vt, ctr, a=255, spokes=True):
        pth = _rd_path(P)
        c.drawPath(pth, fill_paint((0, 0, 0), int(a * 0.45), blur=10))
        c.drawPath(pth, fill_paint(bit, a, shader=skia.GradientShader.MakeLinear([(ctr[0] - s / 2, ctr[1] - s / 2), (ctr[0] + s / 2, ctr[1] + s / 2)], [rgb(mix(bit, (255, 255, 255), 0.45)), rgb(bit), rgb(mix(bit, (40, 50, 70), 0.45))])))
        c.drawPath(pth, stroke_paint((230, 236, 245), 2, int(a * 0.8)))
        if spokes:
            for v in Vt: c.drawLine(ctr[0], ctr[1], v[0], v[1], stroke_paint((120, 132, 152), 3, a))
            for v in Vt: c.drawCircle(v[0], v[1], 5, fill_paint(RD_ORANGE, a))
        c.drawCircle(ctr[0], ctr[1], 18, fill_paint((140, 150, 168), a)); c.drawCircle(ctr[0], ctr[1], 18, stroke_paint((230, 236, 245), 2, a)); c.drawCircle(ctr[0] - 4, ctr[1] - 5, 5, fill_paint((255, 255, 255), int(a * 0.8)))

    def bit_in_hole(c, th, a=255, trail=None):
        P, off = fit(th); Vt = _rd_rot(V0, th) + off + (cx, cy); draw_bit(c, P + (cx, cy), Vt, off + (cx, cy), a)
        return off

    def caption(c, big, small=None, col=RD_CYAN, y=1190, a=255, size=40):
        draw_text(c, big, W / 2, y, size, col, stroke=0, shadow=False, a=a)
        if small: draw_text(c, small, W / 2, y + 44, 30, (176, 186, 205), stroke=0, shadow=False, a=a)

    for f in range(nf):
        t = f / FPS
        if dry: V.write(None); continue
        c = fr.c; fr.clear(RD_NAVY, (10, 13, 24))
        sc_i = int(np.searchsorted(T0, t, side="right") - 1); u = t - T0[sc_i]; D = sc[min(sc_i, len(sc) - 1)]
        fade_in = min(1.0, u / 0.35); fade_out = min(1.0, (D - u) / 0.35); al = int(255 * min(fade_in, fade_out))
        th_spin = -spin * t
        if sc_i == 0 or sc_i == 6:
            draw_plate(c); bit_in_hole(c, th_spin)
            if sc_i == 6:
                c.save(); c.translate(cx - half, cy - half); c.scale(1 / k4, 1 / k4)
                gl = skia.Paint(); gl.setImageFilter(skia.ImageFilters.Blur(40, 40)); gl.setAlphaf(0.5 + 0.3 * math.sin(t * 4))
                c.drawImage(corner_img, 0, 0, skia.SamplingOptions(), gl); c.drawImage(corner_img, 0, 0, skia.SamplingOptions())
                c.restore()
                if text:
                    k = min(1.0, u / 0.4); pct = 100 * cut_frac
                    draw_text(c, f"{pct * k + 0 * (1 - k):.2f}%", W / 2, 1222, 96, RD_ORANGE, stroke=0, shadow=False)
                    draw_text(c, "of the square gets cut", W / 2, 1268, 34, (220, 226, 236), stroke=0, shadow=False)
                    draw_text(c, "area = (2√3 + π/6 − 3)·s²", W / 2, 1322, 36, WHITE, stroke=0, shadow=False, a=int(255 * min(1, max(0, (u - 0.8) / 0.4))))
                    draw_text(c, f"{100 - pct:.2f}% never cut: 4 tiny corners", W / 2, 1372, 30, RD_RED, stroke=0, shadow=False, a=int(255 * min(1, max(0, (u - 1.6) / 0.4))))
        elif sc_i == 1:      # construction
            draw_plate(c, 90)
            Vt = V0 + (cx, cy + 20); P = P0 + (cx, cy + 20)
            k1 = min(1.0, u / 1.4); k2 = min(1.0, max(0.0, (u - 1.6) / 1.8)); k3 = min(1.0, max(0.0, (u - 3.6) / 0.8))
            if k3 > 0: draw_bit(c, P, Vt, (cx, cy + 20), int(255 * k3), spokes=False)
            for i in range(3):
                a, b = Vt[i], Vt[(i + 1) % 3]; e = a + (b - a) * min(1.0, max(0.0, k1 * 3 - i))
                c.drawLine(a[0], a[1], e[0], e[1], stroke_paint(hue_cyan, 4))
            for i in range(3):
                if k2 <= 0: break
                ctr_ = Vt[i]; a, b = Vt[(i + 1) % 3], Vt[(i + 2) % 3]
                a0 = math.degrees(math.atan2(a[1] - ctr_[1], a[0] - ctr_[0])); a1 = math.degrees(math.atan2(b[1] - ctr_[1], b[0] - ctr_[0]))
                sw = (a1 - a0 + 180) % 360 - 180; kk = min(1.0, max(0.0, k2 * 3 - i))
                if kk <= 0: continue
                arc = skia.Path(); arc.addArc(skia.Rect(ctr_[0] - s, ctr_[1] - s, ctr_[0] + s, ctr_[1] + s), a0, sw * kk); c.drawPath(arc, stroke_paint(hue_cyan, 4))
                if kk < 1:
                    ang = math.radians(a0 + sw * kk); c.drawLine(ctr_[0], ctr_[1], ctr_[0] + s * math.cos(ang), ctr_[1] + s * math.sin(ang), stroke_paint(hue_cyan, 2, 140))
            for v in Vt: c.drawCircle(v[0], v[1], 7, fill_paint(hue_cyan))
            if k1 > 0.3: draw_text(c, "s", (Vt[1][0] + Vt[2][0]) / 2, Vt[1][1] + 40, 34, hue_cyan, stroke=0, shadow=False)
            if text:
                if u < 1.6: caption(c, "EQUILATERAL TRIANGLE", "three sides of length s", a=al)
                elif u < 3.6: caption(c, "ARCS OF RADIUS s", "each centred on the opposite corner")
                else: caption(c, "REULEAUX TRIANGLE", "a triangle with round sides")
        elif sc_i == 2:      # jaws
            plain = u > D * 0.55; th = -0.8 * u
            ctr = np.array([cx, cy])
            if not plain:
                P = _rd_rot(P0, th) + ctr; Vt = _rd_rot(V0, th) + ctr; draw_bit(c, P, Vt, ctr)
                ys = P[:, 1]; col = hue_cyan
            else:
                Vt = _rd_rot(V0, th) + ctr; tri = _rd_path(Vt)
                c.drawPath(tri, fill_paint((60, 70, 90))); c.drawPath(tri, stroke_paint(RD_RED, 3))
                ys = Vt[:, 1]; col = RD_RED
            top, bot = ys.min(), ys.max()
            for yy in (top, bot):
                c.drawRect(skia.Rect(cx - 330, yy - (26 if yy == top else 0), cx + 330, yy + (0 if yy == top else 26)), fill_paint((120, 128, 145)))
                c.drawLine(cx - 330, yy, cx + 330, yy, stroke_paint(col, 3))
            if text:
                wv = (bot - top) / s
                if not plain:
                    caption(c, "WIDTH BETWEEN THE JAWS", None, col=(220, 226, 236), y=1170, size=34)
                    draw_text(c, "1.000000 s", W / 2, 1258, 80, hue_cyan, stroke=0, shadow=False)   # exact: constant width
                else:
                    caption(c, "PLAIN TRIANGLE: WIDTH CHANGES", None, col=RD_RED, y=1170, size=34)
                    draw_text(c, f"{wv:.6f} s", W / 2, 1258, 80, RD_RED, stroke=0, shadow=False)
        elif sc_i == 3:      # every direction
            th = -0.9 * u; P, off = fit(th); ctr = off + (cx, cy)
            c.drawRect(skia.Rect(cx - half, cy - half, cx + half, cy + half), stroke_paint(hue_cyan, 3))
            for yy in (cy - half, cy + half): c.drawLine(cx - half - 60, yy, cx + half + 60, yy, stroke_paint(hue_cyan, 2, 150))
            for xx in (cx - half, cx + half): c.drawLine(xx, cy - half - 60, xx, cy + half + 60, stroke_paint(hue_cyan, 2, 150))
            draw_bit(c, P + (cx, cy), _rd_rot(V0, th) + ctr, ctr)
            if text: caption(c, "WIDTH s IN EVERY DIRECTION", "so it always fits a square of width s", a=al)
        elif sc_i == 4:      # centre path
            draw_plate(c); th = -spin * 1.0 * u * 0.9
            off = bit_in_hole(c, th)
            n_done = int(min(1.0, abs(th) / (TAU / 3)) * (len(cpath) - 1)) + 1
            pts = cpath[:n_done] * 4.0 + (cx, cy)          # magnified x4 so the tiny path is visible
            c.drawCircle(cx, cy, 3, fill_paint((255, 255, 255), 120))
            if len(pts) > 1:
                pp = skia.Path(); pp.moveTo(*pts[0])
                for x, y in pts[1:]: pp.lineTo(x, y)
                c.drawPath(pp, stroke_paint((230, 220, 70), 5))
            full = cpath * 4.0 + (cx, cy); fp_ = skia.Path(); fp_.addPoly([skia.Point(float(x), float(y)) for x, y in full], True)
            c.drawPath(fp_, stroke_paint((230, 220, 70), 2, 70))
            c.drawCircle(*(off * 4.0 + (cx, cy)), 9, fill_paint((230, 220, 70)))
            c.drawRoundRect(skia.Rect(cx + 120, cy + 150, cx + 190, cy + 190), 10, 10, fill_paint((20, 24, 36), 220)); draw_text(c, "x4", cx + 155, cy + 182, 28, WHITE, stroke=0, shadow=False)
            if text:
                turns = abs(th) / TAU; laps = abs(th) / (TAU / 3)
                draw_text(c, "BIT TURNS", W / 2 - 200, 1170, 30, (220, 226, 236), stroke=0, shadow=False)
                draw_text(c, "CENTRE LAPS", W / 2 + 200, 1170, 30, (230, 220, 70), stroke=0, shadow=False)
                draw_text(c, f"{turns:.2f}", W / 2 - 200, 1250, 72, WHITE, stroke=0, shadow=False)
                draw_text(c, f"{laps:.2f}", W / 2 + 200, 1250, 72, (230, 220, 70), stroke=0, shadow=False)
                draw_text(c, "backwards, on 4 elliptic arcs", W / 2, 1310, 32, (230, 220, 70), stroke=0, shadow=False)
        elif sc_i == 5:      # corner zoom
            zk = _rd_ease(min(1.0, u / 1.2)) * (1 - _rd_ease(min(1.0, max(0.0, (u - D + 0.9) / 0.9))))
            Z = 1 + 3.6 * zk; px, py = cx + half, cy - half
            c.save(); c.translate(px + (cx - px) * (1 - zk) - px * 0, 0)
            c.restore()
            c.save(); c.translate(cx, cy); c.scale(Z, Z); c.translate(-(cx + (px - cx) * zk * 0.92), -(cy + (py - cy) * zk * 0.92))
            draw_plate(c); bit_in_hole(c, -spin * (T0[5] + u * 0.5))
            c.save(); c.translate(cx - half, cy - half); c.scale(1 / k4, 1 / k4); c.drawImage(corner_img, 0, 0, skia.SamplingOptions(skia.FilterMode.kLinear)); c.restore()
            c.restore()
            if text and zk > 0.6:
                a_ = int(255 * min(1.0, (zk - 0.6) / 0.3))
                c.drawRoundRect(skia.Rect(W / 2 + 120, 430, W / 2 + 330, 482), 26, 26, fill_paint(RD_RED, a_)); draw_text(c, "NEVER CUT", W / 2 + 225, 468, 30, WHITE, stroke=0, shadow=False, a=a_)
                caption(c, "THE CORNERS: SLIGHTLY ROUND", "a corner of the bit can't reach them", col=RD_RED, a=a_)
        if text:
            _rd_title(c, l1, 150, {"square": RD_ORANGE}); _rd_title(c, l2, 208, {"corners": RD_RED})
        V.write(fr)
    return V.close(A)


def _rd_ease(x):
    return x * x * (3 - 2 * x)


def _rd_title(c, line, y, hi, size=50):
    f = E._font(size); words = line.split(" "); sp = f.measureText(" ")
    tot = sum(f.measureText(w) for w in words) + sp * (len(words) - 1); x = W / 2 - tot / 2
    for w in words:
        key = w.strip(".,?!").lower(); col = hi.get(key, WHITE)
        draw_text(c, w, x, y, size, col, stroke=0, shadow=True, align="left"); x += f.measureText(w) + sp


TEMPLATES = {"reuleaux_drill": {"fn": reuleaux_drill, "fit": None, "inspo": "in-20261207-01b8", "engine": "engine2",
                                "desc": "Exact explainer: Reuleaux-triangle bit spinning in a square hole in a brushed metal plate. Builds the shape (triangle -> arcs of radius s), jaws show constant width 1.000000 s vs a plain triangle's changing width, centre runs backwards on 4 elliptic arcs (counters), corner zoom NEVER CUT, result 98.77% cut, area = (2sqrt3 + pi/6 - 3)s^2. Navy/gunmetal/cyan/orange. Pad, drill whirr, chimes.",
                                "knobs": ["s (hole size)", "spin", "scene_secs (7 scene lengths)", "plate (rgb)", "bit (rgb)", "hue_cyan", "l1", "l2"],
                                "title": "How does a spinning bit drill a SQUARE hole? 🔺 #shorts #math"}}
