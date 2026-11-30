from auto_bounce2 import *
"""auto_inspo_mech: drawing kit for the 'how it works' mechanism cutaways (ATM card reader v2 + the how-it-works series).

Style (from the ATM reel): dark machine interior, brushed steel plates with screws, brass spoked gears, black toothed
timing belts, steel rollers, green PCBs with traces/chips/JST plugs, a green OLED screen, coloured LEDs with glow,
coil springs, wires; a camera that pans and pushes in on the key moment; small callout labels; a step pill at the
bottom; a glowing payoff message. All helpers start with "_" (the template catalog only lists public functions).
"""
import functools

STEEL = (168, 172, 180); STEEL_D = (96, 100, 110); BRASS = (206, 160, 72); COPPER = (200, 120, 70); PCB_G = (18, 110, 60)
OLED = (60, 255, 130); BLACK_M = (30, 31, 35); RUBBER = (26, 26, 28); GOLD = (230, 180, 70)


def _ease(u): u = min(1.0, max(0.0, u)); return u * u * (3 - 2 * u)
def _eout(u): u = min(1.0, max(0.0, u)); return 1 - (1 - u) ** 3
def _lerp(a, b, u): return a + (b - a) * u


# ---------------------------------------------------------------- camera
class _Cam:
    """Keyframed 2D camera: keys = [(t, cx, cy, zoom), ...]; eased between keys. Draw the world inside with()."""
    def __init__(self, keys): self.k = sorted(keys)

    def at(self, t):
        k = self.k
        if t <= k[0][0]: return k[0][1:]
        for a, b in zip(k, k[1:]):
            if a[0] <= t <= b[0]:
                u = _ease((t - a[0]) / max(1e-6, b[0] - a[0]))
                return (_lerp(a[1], b[1], u), _lerp(a[2], b[2], u), math.exp(_lerp(math.log(a[3]), math.log(b[3]), u)))
        return k[-1][1:]

    def push(self, c, t, shake=0.0, rng=None):
        cx, cy, z = self.at(t); c.save(); c.translate(W / 2, H / 2 - 60); c.scale(z, z)
        dx = dy = 0.0
        if shake and rng is not None: dx, dy = rng.normal(0, shake, 2)
        c.translate(-cx + dx, -cy + dy)
        return z


# ---------------------------------------------------------------- materials
def _metal_sh(x0, y0, x1, y1, col=STEEL, a=255):
    return skia.GradientShader.MakeLinear([(x0, y0), (x1, y1)], [rgb(mix(col, (255, 255, 255), 0.35), a), rgb(col, a), rgb(mix(col, (0, 0, 0), 0.3), a),
                                                                   rgb(mix(col, (255, 255, 255), 0.15), a), rgb(mix(col, (0, 0, 0), 0.4), a)], [0, 0.25, 0.55, 0.75, 1])


def _screw(c, x, y, r=8, ang=0.6):
    c.drawCircle(x + 1.5, y + 2.5, r, fill_paint((0, 0, 0), 120, blur=2))
    c.drawCircle(x, y, r, fill_paint(STEEL, shader=skia.GradientShader.MakeRadial((x - r * 0.4, y - r * 0.4), r * 1.6, [rgb((235, 238, 242)), rgb(STEEL), rgb(STEEL_D)])))
    dx, dy = math.cos(ang) * r * 0.65, math.sin(ang) * r * 0.65
    c.drawLine(x - dx, y - dy, x + dx, y + dy, stroke_paint((60, 62, 70), max(1.5, r * 0.25)))


def _plate(c, r, col=STEEL, rad=10, screws=True, holes=0, seed=0, a=255):
    """Brushed metal plate (skia.Rect) with bevel, optional screws and lightening holes."""
    c.drawRoundRect(r.makeOffset(4, 8), rad, rad, fill_paint((0, 0, 0), int(110 * a / 255), blur=10))
    c.drawRoundRect(r, rad, rad, fill_paint(col, a, shader=_metal_sh(r.left(), r.top(), r.right(), r.bottom(), col, a)))
    rng = np.random.default_rng(seed)
    c.save(); c.clipRRect(skia.RRect.MakeRectXY(r, rad, rad), True)
    for k in range(int(r.height() / 5)):
        yy = r.top() + k * 5 + rng.uniform(0, 3); c.drawLine(r.left(), yy, r.right(), yy, stroke_paint((255, 255, 255), 1, int(rng.uniform(4, 16) * a / 255), cap=False))
    for k in range(holes):
        hx = r.left() + r.width() * (0.2 + 0.6 * rng.random()); hy = r.top() + r.height() * (0.2 + 0.6 * rng.random()); hr = rng.uniform(10, 22)
        c.drawCircle(hx, hy, hr, fill_paint((14, 14, 16), a)); c.drawCircle(hx, hy, hr, stroke_paint(mix(col, (255, 255, 255), 0.4), 1.5, int(120 * a / 255)))
    c.restore()
    c.drawRoundRect(r, rad, rad, stroke_paint(mix(col, (255, 255, 255), 0.45), 2, int(200 * a / 255)))
    if screws:
        for sx, sy in ((r.left() + 16, r.top() + 16), (r.right() - 16, r.top() + 16), (r.left() + 16, r.bottom() - 16), (r.right() - 16, r.bottom() - 16)):
            _screw(c, sx, sy, 7, seed + sx * 0.01)


def _glow(c, x, y, r, col, a=160):
    draw_sprite(c, glow_dot(tuple(int(v) for v in col), a=int(min(255, a))), x, y, r)


def _led(c, x, y, col, on=True, r=7):
    if on: _glow(c, x, y, r * 7, col, 150)
    c.drawCircle(x, y, r, fill_paint(col if on else mix(col, (0, 0, 0), 0.7)))
    c.drawCircle(x - r * 0.3, y - r * 0.3, r * 0.35, fill_paint((255, 255, 255), 200 if on else 60))


# ---------------------------------------------------------------- moving parts
def _gear(c, x, y, r, teeth, ang, col=BRASS, spokes=5, hub=STEEL):
    p = skia.Path(); n = teeth
    for k in range(n * 4 + 1):
        a = ang + TAU * k / (n * 4); rr = r if (k % 4) in (1, 2) else r * 0.86
        (p.moveTo if k == 0 else p.lineTo)(x + rr * math.cos(a), y + rr * math.sin(a))
    p.close()
    if spokes:
        for k in range(spokes):                                    # spoke windows
            a0 = ang + TAU * (k + 0.12) / spokes; a1 = ang + TAU * (k + 0.88) / spokes; ri, ro = r * 0.36, r * 0.70
            w = skia.Path(); w.addArc(skia.Rect(x - ro, y - ro, x + ro, y + ro), math.degrees(a0), math.degrees(a1 - a0))
            w.arcTo(skia.Rect(x - ri, y - ri, x + ri, y + ri), math.degrees(a1), -math.degrees(a1 - a0), False); w.close()
            p = skia.Op(p, w, skia.PathOp.kDifference_PathOp) or p
    c.save(); c.translate(5, 9); c.drawPath(p, fill_paint((0, 0, 0), 110, blur=7)); c.restore()
    sh = skia.GradientShader.MakeRadial((x - r * 0.35, y - r * 0.35), r * 1.5, [rgb(mix(col, (255, 245, 210), 0.5)), rgb(col), rgb(mix(col, (0, 0, 0), 0.45))])
    c.drawPath(p, fill_paint(col, shader=sh)); c.drawPath(p, stroke_paint(mix(col, (0, 0, 0), 0.5), 1.5))
    c.drawCircle(x, y, r * 0.8, stroke_paint(mix(col, (0, 0, 0), 0.25), 1.5, 120))
    c.drawCircle(x, y, r * 0.2, fill_paint(hub, shader=skia.GradientShader.MakeRadial((x - r * 0.06, y - r * 0.06), r * 0.3, [rgb((240, 240, 245)), rgb(hub), rgb(STEEL_D)])))
    c.drawCircle(x, y, r * 0.07, fill_paint((40, 40, 44)))


def _roller(c, x, y, r, ang=0.0, col=STEEL, tyre=None):
    c.drawCircle(x + 3, y + 6, r, fill_paint((0, 0, 0), 120, blur=6))
    if tyre: c.drawCircle(x, y, r, fill_paint(tyre)); r_in = r * 0.78
    else: r_in = r
    c.drawCircle(x, y, r_in, fill_paint(col, shader=skia.GradientShader.MakeRadial((x - r_in * 0.4, y - r_in * 0.4), r_in * 1.6, [rgb((245, 246, 250)), rgb(col), rgb(mix(col, (0, 0, 0), 0.5))])))
    c.drawCircle(x, y, r_in * 0.42, stroke_paint(mix(col, (0, 0, 0), 0.4), 2))
    for k in range(3):
        a = ang + k * TAU / 3; c.drawCircle(x + r_in * 0.62 * math.cos(a), y + r_in * 0.62 * math.sin(a), r_in * 0.08, fill_paint((70, 72, 80)))
    c.drawCircle(x, y, r_in * 0.18, fill_paint((60, 62, 68)))


def _belt(c, p1, r1, p2, r2, phase=0.0, w=10, col=RUBBER):
    """Open timing belt around two pulleys (outer tangents) with moving teeth marks."""
    (x1, y1), (x2, y2) = p1, p2; dx, dy = x2 - x1, y2 - y1; d = math.hypot(dx, dy) or 1; a = math.atan2(dy, dx)
    b = math.acos(max(-1, min(1, (r1 - r2) / d)))
    pts = []
    for s in (1, -1):
        t1 = (x1 + r1 * math.cos(a + s * b), y1 + r1 * math.sin(a + s * b)); t2 = (x2 + r2 * math.cos(a + s * b), y2 + r2 * math.sin(a + s * b)); pts.append((t1, t2))
    for (t1, t2) in pts:
        c.drawLine(*t1, *t2, stroke_paint(col, w)); L = math.hypot(t2[0] - t1[0], t2[1] - t1[1])
        for k in range(int(L / 14)):
            u = ((k * 14 + phase) % L) / L; px, py = t1[0] + (t2[0] - t1[0]) * u, t1[1] + (t2[1] - t1[1]) * u
            c.drawCircle(px, py, w * 0.22, fill_paint((70, 70, 76)))
    for (x, y, r) in ((x1, y1, r1), (x2, y2, r2)): c.drawCircle(x, y, r, stroke_paint(col, w))


def _spring(c, x0, y0, x1, y1, coils=10, r=10, col=STEEL, wd=3.0):
    dx, dy = x1 - x0, y1 - y0; L = math.hypot(dx, dy) or 1; nx, ny = -dy / L, dx / L; pts = []
    for k in range(coils * 8 + 1):
        u = k / (coils * 8); s = math.sin(u * coils * TAU) * r
        pts.append((x0 + dx * u + nx * s, y0 + dy * u + ny * s))
    c.drawPath(polyline(pts), stroke_paint(mix(col, (0, 0, 0), 0.5), wd + 1.5)); c.drawPath(polyline(pts), stroke_paint(col, wd))
    c.drawPath(polyline(pts), stroke_paint((255, 255, 255), wd * 0.35, 120))


def _wire(c, pts, col=(200, 40, 40), w=4):
    p = skia.Path(); p.moveTo(*pts[0])
    for i in range(1, len(pts) - 1, 2): p.quadTo(*pts[i], *pts[i + 1])
    c.drawPath(p, stroke_paint(mix(col, (0, 0, 0), 0.5), w + 2)); c.drawPath(p, stroke_paint(col, w)); c.drawPath(p, stroke_paint((255, 255, 255), w * 0.3, 70))


def _motor(c, x, y, w=150, h=130, ang=0.0):
    """Stepper motor seen from the side: black finned body, steel end caps, shaft."""
    r = skia.Rect(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    c.drawRoundRect(r.makeOffset(5, 9), 12, 12, fill_paint((0, 0, 0), 130, blur=10))
    c.drawRoundRect(r, 12, 12, fill_paint(BLACK_M, shader=skia.GradientShader.MakeLinear([(0, r.top()), (0, r.bottom())], [rgb((70, 72, 78)), rgb((28, 29, 33)), rgb((52, 54, 60))])))
    for k in range(1, 8): c.drawLine(r.left() + w * k / 8, r.top() + 8, r.left() + w * k / 8, r.bottom() - 8, stroke_paint((14, 14, 16), 2.5, cap=False))
    for xx in (r.left(), r.right() - 18): c.drawRoundRect(skia.Rect(xx, r.top() - 4, xx + 18, r.bottom() + 4), 5, 5, fill_paint(STEEL, shader=_metal_sh(xx, 0, xx + 18, 0)))
    _roller(c, r.right() + 22, y, 18, ang, STEEL)


# ---------------------------------------------------------------- electronics
@functools.lru_cache(maxsize=16)
def _pcb_img(w, h, seed=0, col=PCB_G):
    s = skia.Surface(int(w), int(h)); c = s.getCanvas(); c.clear(skia.Color(0, 0, 0, 0)); rng = np.random.default_rng(seed)
    r = skia.Rect(0, 0, w, h)
    c.drawRoundRect(r, 12, 12, fill_paint(col, shader=skia.GradientShader.MakeLinear([(0, 0), (w, h)], [rgb(mix(col, (255, 255, 255), 0.12)), rgb(col), rgb(mix(col, (0, 0, 0), 0.3))])))
    for _ in range(int(w * h / 2600)):                       # traces
        x, y = rng.uniform(10, w - 10), rng.uniform(10, h - 10); pts = [(x, y)]
        for _ in range(int(rng.integers(2, 5))):
            if rng.random() < 0.5: x = float(np.clip(x + rng.uniform(-80, 80), 8, w - 8))
            else: y = float(np.clip(y + rng.uniform(-60, 60), 8, h - 8))
            pts.append((x, y))
        c.drawPath(polyline(pts), stroke_paint((190, 160, 70), 2.2, 150)); c.drawCircle(*pts[-1], 3.2, fill_paint((215, 190, 110)))
    for _ in range(int(w * h / 14000) + 1):                  # chips
        cw_, ch_ = rng.uniform(36, 80), rng.uniform(26, 60); x, y = rng.uniform(8, w - cw_ - 8), rng.uniform(8, h - ch_ - 8)
        c.drawRect(skia.Rect(x, y, x + cw_, y + ch_), fill_paint((22, 22, 26)))
        for k in range(int(cw_ / 7)): c.drawLine(x + 4 + k * 7, y - 4, x + 4 + k * 7, y, stroke_paint((200, 200, 205), 2, cap=False)); c.drawLine(x + 4 + k * 7, y + ch_, x + 4 + k * 7, y + ch_ + 4, stroke_paint((200, 200, 205), 2, cap=False))
        c.drawCircle(x + 6, y + 6, 2, fill_paint((90, 90, 96)))
    for _ in range(int(w * h / 9000) + 2):                   # resistors / caps
        x, y = rng.uniform(10, w - 30), rng.uniform(10, h - 14)
        if rng.random() < 0.6:
            c.drawRoundRect(skia.Rect(x, y, x + 22, y + 9), 3, 3, fill_paint((210, 190, 150)))
            for k, cc in enumerate([(160, 60, 30), (40, 40, 40), (200, 150, 30)]): c.drawRect(skia.Rect(x + 5 + k * 5, y, x + 7 + k * 5, y + 9), fill_paint(cc))
        else: c.drawCircle(x + 8, y + 6, 7, fill_paint((40, 70, 160))); c.drawCircle(x + 8, y + 6, 7, stroke_paint((180, 190, 210), 1.5))
    for _ in range(2):                                        # white JST plugs
        x, y = rng.uniform(10, w - 46), rng.uniform(10, h - 24)
        c.drawRoundRect(skia.Rect(x, y, x + 40, y + 18), 3, 3, fill_paint((236, 232, 220)))
        for k in range(4): c.drawRect(skia.Rect(x + 4 + k * 9, y + 4, x + 9 + k * 9, y + 13), fill_paint((120, 116, 104)))
    for (x, y) in ((12, 12), (w - 12, 12), (12, h - 12), (w - 12, h - 12)):
        c.drawCircle(x, y, 7, fill_paint((215, 190, 110))); c.drawCircle(x, y, 3.5, fill_paint((20, 20, 20)))
    c.drawRoundRect(r, 12, 12, stroke_paint(mix(col, (0, 0, 0), 0.4), 2))
    return s.makeImageSnapshot()


def _pcb(c, r, seed=0, col=PCB_G):
    c.drawRoundRect(r.makeOffset(4, 8), 12, 12, fill_paint((0, 0, 0), 120, blur=10))
    c.drawImage(_pcb_img(int(r.width()), int(r.height()), seed, col), r.left(), r.top())


def _oled(c, r, lines, col=OLED, glow=1.0, size=None, bezel=True):
    """Small screen on a board: black glass, green pixel text with bloom, faint scan lines."""
    if bezel:
        b = r.makeOutset(18, 18); _pcb(c, b, 99)
    c.drawRoundRect(r, 6, 6, fill_paint((4, 10, 6)))
    if glow > 0: c.drawRoundRect(r, 6, 6, fill_paint(col, int(28 * glow), blur=14))
    n = len(lines); size = size or min(int(r.height() / (n + 0.6)), 64)
    for i, ln in enumerate(lines):
        y = r.top() + r.height() * (i + 0.5) / n + size * 0.36
        while E.text_w(ln, size) > r.width() - 24 and size > 18: size -= 2
        w_ = E.text_w(ln, size)
        c.drawString(ln, r.centerX() - w_ / 2, y, E._font(size), fill_paint(col, int(200 * glow), blur=size * 0.25))
        c.drawString(ln, r.centerX() - w_ / 2, y, E._font(size), fill_paint(mix(col, (255, 255, 255), 0.25), 255))
    for yy in range(int(r.top()), int(r.bottom()), 4): c.drawLine(r.left(), yy, r.right(), yy, stroke_paint((0, 0, 0), 1.5, 70, cap=False))
    c.drawRoundRect(r, 6, 6, stroke_paint((60, 70, 64), 3))


def _bolt(c, p0, p1, rng, col=(170, 220, 255), w=3.0, jag=10.0):
    pts = [p0]; n = 7
    for k in range(1, n):
        u = k / n; pts.append((p0[0] + (p1[0] - p0[0]) * u + rng.uniform(-jag, jag), p0[1] + (p1[1] - p0[1]) * u + rng.uniform(-jag, jag)))
    pts.append(p1)
    c.drawPath(polyline(pts), stroke_paint(col, w * 3.5, 90, blur=6)); c.drawPath(polyline(pts), stroke_paint((245, 250, 255), w))


class _Sparks:
    def __init__(self, rng): self.p = []; self.rng = rng

    def emit(self, x, y, n=8, sp=500, t=0.0, col=(255, 220, 120), up=0.0):
        for _ in range(n): a = self.rng.uniform(0, TAU); v = self.rng.uniform(0.3, 1) * sp; self.p.append([x, y, v * math.cos(a), v * math.sin(a) - up, t, col])

    def draw(self, c, t, life=0.5, g=900.0):
        for s in self.p:
            u = t - s[4]
            if 0 <= u < life:
                x, y = s[0] + s[2] * u, s[1] + s[3] * u + 0.5 * g * u * u
                _glow(c, x, y, 14, s[5], int(220 * (1 - u / life))); c.drawCircle(x, y, 2.4, fill_paint((255, 255, 230)))
        self.p = [s for s in self.p if t - s[4] < life]


def _flow(c, pts, t, speed=0.9, n=3, col=(120, 255, 170), r=20, phase=0.0):
    """Glowing pulses running along a polyline (data, current, water)."""
    seg = np.array(pts, float); lens = np.hypot(*np.diff(seg, axis=0).T); tot = lens.sum()
    for q in range(n):
        u = (t * speed + q / n + phase) % 1.0; d = u * tot; j = 0
        while j < len(lens) - 1 and d > lens[j]: d -= lens[j]; j += 1
        p = seg[j] + (seg[j + 1] - seg[j]) * (d / max(lens[j], 1e-6))
        _glow(c, p[0], p[1], r, col, 230); c.drawCircle(p[0], p[1], r * 0.18, fill_paint(mix(col, (255, 255, 255), 0.7)))


# ---------------------------------------------------------------- text overlays (screen space)
def _label(c, x, y, tx, ty, s, a=255, col=WHITE):
    """Callout: dot on the part, thin line, text pill (all in screen coords)."""
    if a <= 0: return
    c.drawCircle(x, y, 7, fill_paint(YELLOW, a)); c.drawCircle(x, y, 13, stroke_paint(YELLOW, 2, int(a * 0.6)))
    c.drawLine(x, y, tx, ty, stroke_paint((255, 255, 255), 2.5, int(a * 0.8)))
    w = E.text_w(s, 32) + 34
    c.drawRoundRect(skia.Rect(tx - w / 2, ty - 26, tx + w / 2, ty + 26), 26, 26, fill_paint((10, 10, 14), int(a * 0.85)))
    c.drawRoundRect(skia.Rect(tx - w / 2, ty - 26, tx + w / 2, ty + 26), 26, 26, stroke_paint(YELLOW, 2, int(a * 0.7)))
    draw_text(c, s, tx, ty + 11, 32, col, stroke=0, shadow=False, a=a)


def _step(c, s, a=255, y=1408, col=WHITE, size=50):
    if a <= 0 or not s: return
    tw = E.text_w(s, size)
    if tw > 960: size = int(size * 960 / tw); tw = E.text_w(s, size)
    c.drawRoundRect(skia.Rect(W / 2 - tw / 2 - 30, y - 37, W / 2 + tw / 2 + 30, y + 37), 37, 37, fill_paint((0, 0, 0), int(a * 0.8)))
    draw_text(c, s, W / 2, y + size * 0.37, size, col, stroke=0, shadow=False, a=a)


def _vignette():
    return skia.GradientShader.MakeRadial((W / 2, H / 2), 1250, [rgb((0, 0, 0), 0), rgb((0, 0, 0), 0), rgb((0, 0, 0), 200)], [0, 0.55, 1])


def _payoff(c, s, sub=None, a=255, y=1150, col=OLED):
    """Big glowing payoff word over a dark band."""
    if a <= 0: return
    c.drawRect(skia.Rect(0, y - 120, W, y + (90 if sub else 50)), fill_paint((0, 0, 0), int(a * 0.65)))
    size = 104
    while E.text_w(s, size) > 980: size -= 4
    w_ = E.text_w(s, size)
    c.drawString(s, W / 2 - w_ / 2, y, E._font(size), fill_paint(col, int(a * 0.8), blur=22))
    draw_text(c, s, W / 2, y, size, mix(col, (255, 255, 255), 0.2), stroke=0, shadow=False, a=a)
    if sub: draw_text(c, sub, W / 2, y + 62, 40, WHITE, stroke=0, shadow=False, a=a)
