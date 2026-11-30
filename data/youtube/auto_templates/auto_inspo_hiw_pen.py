from auto_bounce2 import *
"""How-it-works series 3/6 (in-20261129-hiw6, ATM card-reader style): HOW A CLICK PEN WORKS.

A big see-through click pen stands in the frame: plunger, rotating cam, spring, ink refill, ballpoint. A magnifier window
'unrolls' the cam: blue plunger teeth on top, the orange rotator below, and the barrel's channels, alternately DEEP and
SHALLOW. Click: the plunger pushes the rotator past the ridges, the sloped teeth twist it half a tooth; release: the spring
pushes it back up and it lands in the next channel. Shallow channel = locked low = tip OUT; deep channel = tip IN. Labels,
step pills, a slow-motion replay inside the window, then fast clicking and a final CLICK! payoff.
Sound: two-part plastic click per press/release (press lower, release higher), spring ping, soft whoosh on the slow-mo.

hiw_pen(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 21 s).
"""
from auto_inspo_mech import _Cam, _spring, _glow, _label, _step, _vignette, _payoff, _ease, _eout, _lerp, STEEL
from auto_inspo_sfx import _put, _plastic, _click, _spring as _spring_snd, _whoosh, _chime, _hum

BARRELS = {"blue": ((70, 140, 255), (30, 70, 200)), "red": ((255, 90, 90), (190, 30, 40)), "black": ((120, 124, 140), (20, 22, 30)),
           "green": ((90, 220, 140), (20, 140, 70)), "purple": ((180, 120, 255), (100, 40, 200))}
PX0, PX1, TOPY, TIPY = 420.0, 600.0, 470.0, 1400.0
WIN = skia.Rect(660, 560, 1030, 880); SP = 92.0


def _click_states(n, t0, gap, slow_at=None):
    """-> list of clicks (t_press, dur_press, dur_release); dur longer for the slow-motion click."""
    out = []; t = t0
    for k in range(n):
        slow = slow_at is not None and k == slow_at
        dp, dr = (1.2, 1.4) if slow else (0.16, 0.18)
        out.append((t, dp, dr, slow)); t += dp + dr + gap[k] if isinstance(gap, list) else dp + dr + gap
    return out, t


def _mech_state(t, clicks):
    """-> (plunger_down 0..1, rotator_drop 0..1, rotator_shift (in half-teeth, float), n_completed)."""
    shift = 0.0; pl = 0.0; drop = 0.0; done = 0
    for (tp, dp, dr, _) in clicks:
        if t < tp: break
        if t < tp + dp:
            u = (t - tp) / dp; pl = _ease(u); drop = _ease(u); shift = done + 0.5 * _ease((u - 0.6) / 0.4); return pl, drop, shift, done, done
        if t < tp + dp + dr:
            u = (t - tp - dp) / dr; pl = 1 - _ease(u); drop = 1 - _ease(u); shift = done + 0.5 + 0.5 * _ease((u - 0.3) / 0.5); return pl, drop, shift, done, done + 1
        done += 1; shift = float(done)
    return 0.0, 0.0, shift, done, done


def hiw_pen(path, seed=1, text=True, dry=False, barrel=None, clicks=7, slowmo=True, labels=True, steps=True,
            l1="HOW A CLICK PEN WORKS", l2="THE TINY CAM INSIDE"):
    rng = np.random.default_rng(seed)
    bname = barrel or list(BARRELS)[seed % len(BARRELS)]; bl, bd = BARRELS.get(bname, BARRELS["blue"]); ink = bd
    T0 = 3.6
    gaps = [2.2, 2.0, 1.0] + [0.35] * max(0, clicks - 4) + [1.2]
    clk, t_end = _click_states(clicks, T0, gaps, 2 if slowmo else None)
    total = t_end + 3.4
    slow = clk[2] if slowmo and len(clk) > 2 else None
    cam = _Cam([(0, 540, 930, 0.95), (T0 - 0.5, 600, 760, 1.15), (clk[1][0] + 1.0, 640, 760, 1.2),
                ((slow[0] - 0.4) if slow else T0 + 6, 800, 720, 1.45), ((slow[0] + 2.8) if slow else T0 + 8, 800, 720, 1.45),
                (t_end - 0.6, 600, 850, 1.05), (total, 560, 920, 0.95)])
    A = Audio(); V = Writer(path, dry); fr = Frame()
    _put(A, 0, _hum(total, 90.0), 0.02)
    for k, (tp, dp, dr, sl) in enumerate(clk):
        _put(A, tp + dp * 0.85, _plastic(1300.0 if sl else 1500.0, 0.1), 0.45); _put(A, tp + dp * 0.9, _click(2600.0, 0.04), 0.25)
        _put(A, tp + dp + dr * 0.6, _plastic(2100.0, 0.08), 0.35); _put(A, tp + dp + dr * 0.65, _click(3400.0, 0.04), 0.2)
        if k % 2 == 0: _put(A, tp + dp + dr * 0.7, _spring_snd(1100.0, 0.3), 0.06)
        if sl: _put(A, tp - 0.3, _whoosh(0.8, 2400.0, 500.0, 0.6, 3), 0.18)
    _chime(A, t_end + 0.1, 77, 0.22, (0, 4, 7, 12), 0.07, 2.0)
    vig = _vignette(); bgsh = skia.GradientShader.MakeLinear([(0, 0), (0, H)], [rgb((26, 28, 36)), rgb((9, 10, 13))])
    nf = int(total * FPS)
    for f in range(nf):
        t = f / FPS
        pl, drop, shift, done, state = _mech_state(t, clk)
        if dry: V.write(None); continue
        out = state % 2 == 1                      # odd number of clicks = tip OUT (locked on a long ridge)
        refill_dy = (80.0 if out else 0.0) * (1 - drop) + (80.0 if (done % 2 == 1) else 0.0) * drop * 0 + 26 * pl
        c = fr.c; c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=bgsh))
        cam.push(c, t)
        c.drawRect(skia.Rect(-300, 380, 1400, 1560), fill_paint((30, 32, 40)))
        for k in range(14): c.drawLine(-300, 380 + k * 90, 1400, 380 + k * 90, stroke_paint((38, 40, 50), 2, cap=False))
        # paper under the tip
        c.drawRect(skia.Rect(150, 1430, 900, 1560), fill_paint((236, 232, 220)))
        if t > clk[0][0] + 0.4:
            pts = [(230 + 6 * k, 1490 + 14 * math.sin(k * 0.45)) for k in range(int(min(100, (t - clk[0][0]) * 30)))]
            if len(pts) > 1: c.drawPath(polyline(pts), stroke_paint(ink, 4))
        # plunger
        py = TOPY - 70 + 44 * pl
        c.drawRoundRect(skia.Rect(PX0 + 50, py, PX1 - 50, TOPY + 60), 22, 22, fill_paint(bd))
        c.drawRoundRect(skia.Rect(PX0 + 50, py, PX1 - 50, TOPY + 60), 22, 22, stroke_paint(mix(bd, (255, 255, 255), 0.4), 2))
        # refill + spring (behind the clear barrel)
        ry0 = TOPY + 170 + refill_dy
        c.drawRoundRect(skia.Rect(500, ry0, 520, TIPY - 70 + refill_dy), 8, 8, fill_paint((240, 240, 244), 230))
        c.drawRect(skia.Rect(504, ry0 + 40, 516, TIPY - 220 + refill_dy), fill_paint(ink, 220))
        c.drawPath(polyline([(498, TIPY - 70 + refill_dy), (522, TIPY - 70 + refill_dy), (514, TIPY - 18 + refill_dy), (506, TIPY - 18 + refill_dy)], True), fill_paint(STEEL))
        c.drawCircle(510, TIPY - 16 + refill_dy, 5, fill_paint((60, 60, 66)))
        _spring(c, 510, TIPY - 300 + refill_dy * 0.3, 510, TIPY - 120, 9, 26, (210, 214, 222), 3)
        # cam parts inside the top of the barrel (side view)
        rot_y = TOPY + 110 + 30 * drop
        c.drawRect(skia.Rect(PX0 + 18, rot_y, PX1 - 18, rot_y + 46), fill_paint((255, 150, 40)))
        for k in range(5): c.drawPath(polyline([(PX0 + 18 + k * 33, rot_y), (PX0 + 34 + k * 33, rot_y - 18), (PX0 + 51 + k * 33, rot_y)], True), fill_paint((255, 170, 60)))
        # clear barrel
        bar = skia.Path(); bar.moveTo(PX0, TOPY); bar.lineTo(PX1, TOPY); bar.lineTo(PX1, TIPY - 160); bar.lineTo(530, TIPY - 30); bar.lineTo(490, TIPY - 30); bar.lineTo(PX0, TIPY - 160); bar.close()
        c.drawPath(bar, fill_paint(bl, 60)); c.drawPath(bar, stroke_paint(mix(bl, (255, 255, 255), 0.4), 4, 220))
        c.drawRect(skia.Rect(PX0 + 14, TOPY + 10, PX0 + 34, TIPY - 180), fill_paint((255, 255, 255), 60))
        c.drawRoundRect(skia.Rect(PX1 - 10, TOPY + 40, PX1 + 26, TOPY + 360), 14, 14, fill_paint(bd))         # clip
        if out is not None and out: _glow(c, 510, TIPY - 16 + refill_dy, 60, (255, 255, 255), 90)
        # magnifier window: the unrolled cam
        c.drawLine(PX1 - 10, TOPY + 120, WIN.left(), WIN.top() + 40, stroke_paint((255, 255, 255), 2, 120)); c.drawLine(PX1 - 10, TOPY + 170, WIN.left(), WIN.bottom() - 40, stroke_paint((255, 255, 255), 2, 120))
        c.drawRoundRect(WIN.makeOffset(5, 9), 28, 28, fill_paint((0, 0, 0), 150, blur=12)); c.drawRoundRect(WIN, 28, 28, fill_paint((12, 14, 20)))
        c.save(); c.clipRRect(skia.RRect.MakeRectXY(WIN, 28, 28), True)
        x0 = WIN.left() - 20; ridge_y = WIN.top() + 170
        top = WIN.top()
        for k in range(6):                                                             # barrel ridges (fixed): long one + short one per cell
            cx = x0 + k * SP
            c.drawRect(skia.Rect(cx + SP * 0.05, top, cx + SP * 0.48, top + 142), fill_paint((96, 102, 116)))
            c.drawPath(polyline([(cx + SP * 0.05, top + 142), (cx + SP * 0.48, top + 142), (cx + SP * 0.48, top + 162)], True), fill_paint((96, 102, 116)))
            c.drawRect(skia.Rect(cx + SP * 0.55, top, cx + SP * 0.98, top + 92), fill_paint((120, 126, 140)))
            c.drawPath(polyline([(cx + SP * 0.55, top + 92), (cx + SP * 0.98, top + 92), (cx + SP * 0.98, top + 112)], True), fill_paint((120, 126, 140)))
        sx = shift * SP / 2
        pyw = top + 14 + 46 * pl
        for k in range(-1, 9):                                                          # plunger teeth (blue), above the ridges
            bx = x0 + k * SP / 2
            c.drawPath(polyline([(bx, pyw), (bx + SP / 2, pyw), (bx + SP / 2, pyw + 30)], True), fill_paint(mix(bl, (255, 255, 255), 0.1)))
        c.drawRect(skia.Rect(WIN.left(), top - 10, WIN.right(), pyw), fill_paint(mix(bl, (0, 0, 0), 0.2)))
        base = top + (100.0 if state % 2 == 0 else 150.0)
        ry = base + 90 * drop
        for k in range(-1, 6):                                                          # rotator lugs (orange)
            bx = x0 + k * SP + sx + SP * 0.6
            c.drawPath(polyline([(bx, ry + 26), (bx + SP * 0.36, ry + 26), (bx + SP * 0.36, ry - 8), (bx, ry + 26 - 34)], True), fill_paint((255, 160, 50)))
        c.drawRect(skia.Rect(WIN.left(), ry + 26, WIN.right(), WIN.bottom()), fill_paint((210, 120, 30)))
        c.restore()
        c.drawRoundRect(WIN, 28, 28, stroke_paint((255, 255, 255), 4, 200))
        if slow and slow[0] - 0.2 <= t < slow[0] + slow[1] + slow[2] + 0.2: draw_text(c, "SLOW-MO", WIN.centerX(), WIN.bottom() - 18, 30, YELLOW, stroke=0, shadow=False)
        c.restore()
        c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=vig))
        if text:
            c.drawRect(skia.Rect(0, 0, W, 330), fill_paint((0, 0, 0), 0, shader=skia.GradientShader.MakeLinear([(0, 0), (0, 330)], [rgb((0, 0, 0), 210), rgb((0, 0, 0), 0)])))
            title(c, l1, l2, 170, 70)
            def S(x, y):
                cx, cy, zz = cam.at(t); return W / 2 + (x - cx) * zz, H / 2 - 60 + (y - cy) * zz
            if labels:
                for (wx, wy, tx, ty, s_, t0, t1) in ((510, TOPY - 40, 260, 430, "PLUNGER", 0.3, T0), (510, TOPY + 120, 260, 560, "ROTATING CAM", 0.8, T0 + 0.3),
                                                     (510, TIPY - 220, 260, 1180, "SPRING", 1.3, T0 + 0.6), (510, 900, 820, 1100, "INK REFILL", 1.8, T0 + 0.9)):
                    if t0 <= t < t1:
                        a = int(255 * min(1, (t - t0) / 0.25, (t1 - t) / 0.25)); px_, py_ = S(wx, wy)
                        if 0 < px_ < W and 330 < py_ < 1460: _label(c, px_, py_, tx, ty, s_, a)
            if steps:
                if t < T0: lab = "A SPRING, A PLUNGER AND A TINY CAM"
                elif done == 0: lab = "CLICK: THE CAM TWISTS HALF A TOOTH"
                elif t < clk[1][0]: lab = "SHALLOW SLOT = LOCKED = TIP OUT"
                elif done == 1 or (slow is None and t < clk[2][0]): lab = "NEXT CLICK: DEEP SLOT = TIP IN"
                elif slow and t < slow[0] + slow[1] + slow[2] + 0.5: lab = "SLOW-MO: PUSH, TWIST, CATCH"
                elif t < t_end: lab = "OUT, IN, OUT, IN..."
                else: lab = None
                _step(c, lab, 255)
            if t >= t_end + 0.1: _payoff(c, "CLICK!", "one tiny cam, two positions", int(255 * _ease((t - t_end - 0.1) / 0.3)), 1150, (255, 200, 80))
        V.write(fr)
    return V.close(A)


def fit_hiw_pen(start=1, lo=18, hi=36, **kw):
    return start, hiw_pen(None, start, dry=True, **kw)


TEMPLATES = {"hiw_pen": {"fn": hiw_pen, "fit": fit_hiw_pen, "inspo": "in-20261129-hiw6", "engine": "engine2",
                         "desc": "How a click pen works: see-through pen + magnifier on the unrolled cam (plunger, rotator, deep/shallow channels), clicks lock the tip out/in, slow-mo replay, CLICK!",
                         "knobs": ["barrel (blue/red/black/green/purple)", "clicks (5-9)", "slowmo", "labels", "steps", "l1", "l2"],
                         "title": "The tiny mechanism inside every click pen 🖊️ #shorts #satisfying"}}
