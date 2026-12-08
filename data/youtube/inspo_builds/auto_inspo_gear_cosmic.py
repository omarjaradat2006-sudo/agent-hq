from auto_bounce2 import *
"""Inspo in-20261205-x1sw (Bounce Theory): 'EACH GEAR 10x SLOWER: started today, when does it turn once?'

Dark blue-grey engineering grid. A zig-zag tower of 23 meshed compound gears (glowing cyan at the top, through blue and
purple, to dull bronze/gold at the bottom), each with a clock hand. Gear 1 turns once a second, every next one 10x slower.
The camera slides down the tower while a pulsing white ring lands on gear after gear and its 'when does it turn once'
label pops in beside it (1 SECOND, 10 SECONDS, 1.7 MIN ... YEAR 5,197 ... IN 3.2B YRS ... 317 TRILLION YEARS) with
yellow milestone captions ('gear 10: you might live to see it', 'the Sun is long dead'). Fast clockwork ticks that slow
and deepen as we go down, rumble, sub-bass hit: 'IT FINISHES AFTER EVERY STAR DIES'.

gear_cosmic(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 22 s).
"""
import functools, datetime

GC_STOPS = [(80, 225, 255), (90, 150, 255), (165, 110, 255), (205, 130, 150), (225, 170, 80)]


def _gc_col(u):
    u = min(max(u, 0), 1) * (len(GC_STOPS) - 1); i = min(int(u), len(GC_STOPS) - 2)
    return tuple(int(v) for v in mix(GC_STOPS[i], GC_STOPS[i + 1], u - i))


@functools.lru_cache(maxsize=64)
def _gc_sprite(col, r, teeth=26):
    s = int(r * 2 + 40); S = skia.Surface(s * 2, s * 2); c = S.getCanvas(); c.clear(skia.Color(0, 0, 0, 0)); c.scale(2, 2); o = s / 2
    def gear_path(R, n, depth):
        p = skia.Path()
        for j in range(n * 2):
            rr = R if j % 2 == 0 else R - depth
            for q in (-0.5, 0.5):
                a = (j + q * 0.7) * math.pi / n
                (p.moveTo if (j == 0 and q == -0.5) else p.lineTo)(o + rr * math.cos(a), o + rr * math.sin(a))
        p.close(); return p
    big = gear_path(r, teeth, r * 0.09); small = gear_path(r * 0.42, 10, r * 0.07)
    c.drawPath(big, fill_paint(col, 40))
    c.drawPath(big, stroke_paint(col, 9, 60, blur=6)); c.drawPath(big, stroke_paint(mix(col, (255, 255, 255), 0.3), 2.4, 230))
    c.drawCircle(o, o, r * 0.78, stroke_paint(col, 1.5, 110))
    for k in range(4):
        a = k * TAU / 4 + 0.4; c.drawLine(o + r * 0.45 * math.cos(a), o + r * 0.45 * math.sin(a), o + r * 0.76 * math.cos(a), o + r * 0.76 * math.sin(a), stroke_paint(col, 2, 120))
    c.drawPath(small, fill_paint(col, 70)); c.drawPath(small, stroke_paint(mix(col, (255, 255, 255), 0.4), 2, 220))
    c.drawCircle(o, o, r * 0.08, fill_paint(mix(col, (255, 255, 255), 0.6)))
    return S.makeImageSnapshot()


def _gc_label(T, year0):
    if T < 60: v = T; return f"{v:.0f} SECOND" + ("S" if round(v) != 1 else "")
    if T < 3600: v = T / 60; return f"{v:.1f} MIN".replace(".0 ", " ") if v < 10 else f"{v:.0f} MIN"
    if T < 86400: v = T / 3600; return f"{v:.1f} HOURS" if v < 10 else f"{v:.0f} HOURS"
    if T < 2 * 86400: return "TOMORROW"
    if T < 45 * 86400: return f"IN {T / 86400:.0f} DAYS"
    y = T / 31557600
    if y < 1: return f"IN {T / 2629800:.0f} MONTHS"
    if y < 1000: return f"IN {y:.0f} YEARS"
    if y < 100000: return f"YEAR {year0 + y:,.0f}"
    if y < 1e6: return f"IN {y:,.0f} YRS"
    for div, nm in ((1e12, "T"), (1e9, "B"), (1e6, "M")):
        if y >= div: v = y / div; return f"IN {v:.1f}{nm} YRS" if v < 10 else f"IN {v:.0f}{nm} YRS"


GC_MILES = [(20, "you might live to see it"), (150, "nobody alive today will"), (5000, "longer than all of recorded history"),
            (2e5, "longer than humans have existed"), (5e9, "the Sun is long dead")]


def gear_cosmic(path, seed=1, text=True, dry=False, n=23, ratio=10, r=150.0, run=17.5, outro=4.0, zig=92.0, gap=146.0,
                l1=None, l2="started today: when does it turn once?"):
    rng = np.random.default_rng(seed); year0 = datetime.date.today().year
    l1 = l1 or f"EACH GEAR {ratio}x SLOWER"
    side = 1 if rng.random() < 0.5 else -1
    G = [(W / 2 + side * (-1) ** k * zig, 480 + k * gap) for k in range(n)]
    Ts = [float(ratio) ** k for k in range(n)]; yrs = [T / 31557600 for T in Ts]
    labels = [_gc_label(T, year0) for T in Ts]
    big = labels[-1].replace("IN ", "").replace("T YRS", " TRILLION YEARS").replace("B YRS", " BILLION YEARS").replace("M YRS", " MILLION YEARS")
    caps = {}
    for lim, txt in GC_MILES:
        k = next((k for k in range(n) if yrs[k] >= lim), None)
        if k is not None and k not in caps and k < n - 1: caps[k] = txt
    if yrs[-1] > 1e14: fin1, fin2 = "IT FINISHES AFTER EVERY STAR DIES", "IT OUTLIVES EVERY STAR"
    elif yrs[-1] > 5e9: fin1, fin2 = "IT OUTLIVES THE SUN", "IT OUTLIVES THE SUN"
    else: fin1, fin2 = f"ONE TURN = {big}", "BE PATIENT"
    t0 = 0.8
    def active(t): return min(n - 1.0, max(0.0, (t - t0) / (run - t0 - 1.0)) ** 0.85 * (n - 1))
    def cam(t):
        a = active(t); y = G[0][1] + a * gap
        return min(max(0.0, y - 860), G[-1][1] - 1260)
    total = run + outro
    if PREV: total = min(total, PREV)
    A = Audio(); V = Writer(path, dry); fr = Frame(); nf = int(total * FPS)
    # clockwork: rate and pitch follow the gear in focus
    t_ = 0.0
    while t_ < run:
        a = active(t_); rate = 12.0 * 0.72 ** a; rate = max(rate, 1.3)
        A.tone(t_, 2600 * 0.88 ** a + 180, 0.12, 0.05, "tick" if a < 8 else "clack"); t_ += 1.0 / rate
    A.tone(0, E.midi(38), 0.06, total, "pad"); A.tone(run * 0.45, E.midi(31), 0.12, run * 0.55 + outro, "pad")
    seen = set(); last_k = -1
    for f in range(int(run * FPS)):
        t = f / FPS; k = int(round(active(t)))
        if k != last_k:
            last_k = k; A.tone(t, 1500 - 40 * k, 0.07, 0.15, "pluck")
            if k in caps: A.tone(t, 300, 0.25, 0.6, "whoosh"); A.chord(t, 64, 0.08)
    A.tone(run - 0.3, 0, 0.55, 2.6, "crash"); A.tone(run - 0.3, 40, 0.9, 1.8, "thud"); A.chord(run - 0.2, 45, 0.16, "pad")
    grid = None
    for f in range(nf):
        t = f / FPS
        if dry: V.write(None); continue
        c = fr.c; fr.clear((12, 16, 24), (6, 8, 13)); cy = cam(min(t, run))
        off = -(cy % 60)
        for y in np.arange(off, H, 60): c.drawLine(0, y, W, y, stroke_paint((120, 150, 200), 1, 16, cap=False))
        for x in range(0, W, 60): c.drawLine(x, 0, x, H, stroke_paint((120, 150, 200), 1, 16, cap=False))
        a_now = active(min(t, run)); ka = int(round(a_now))
        fin = max(0.0, (t - run) / 0.5)
        dim = 1.0 if t < run + outro - 1.6 else max(0.0, 1 - (t - (run + outro - 1.6)) / 0.8)
        c.save(); c.clipRect(skia.Rect(0, 300, W, 1530))
        for k in range(n):
            x, y = G[k][0], G[k][1] - cy
            if y < -200 or y > H + 200: continue
            col = _gc_col(k / (n - 1)); ang = (-1) ** k * TAU * t / Ts[k] + k * 0.7
            img = _gc_sprite(col, r); s = img.width() / 4
            c.save(); c.translate(x, y); c.rotate(math.degrees(ang))
            p = skia.Paint(Alphaf=dim); c.drawImageRect(img, skia.Rect(-s, -s, s, s), skia.SamplingOptions(skia.FilterMode.kLinear), p)
            c.drawLine(0, 0, r * 0.62, 0, stroke_paint(mix(col, (255, 255, 255), 0.5), 4, int(230 * dim))); c.restore()
        for k in range(min(n, ka + 1)):
            x, y = G[k][0], G[k][1] - cy
            if y < -60 or y > H + 60 or not text: continue
            col = mix(_gc_col(k / (n - 1)), (255, 255, 255), 0.35); al = int(255 * dim * min(1, (a_now - k + 0.6) / 0.6))
            right = x > W / 2; lx = x + (r + 28) * (1 if right else -1)
            sz = 40 if len(labels[k]) < 14 else 34; tw = min(E.text_w(labels[k], sz), 300)
            draw_text(c, labels[k], lx if right else lx - tw, y + 14, sz, YELLOW if k in caps or k == n - 1 else col, align="left", stroke=5, a=al, maxw=300)
        c.restore()
        for y0, y1, up in ((300, 380, True), (1450, 1530, False)):
            c.drawRect(skia.Rect(0, y0, W, y1), skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, y0), (0, y1)],
                       [rgb((11, 15, 22), 255 if up else 0), rgb((11, 15, 22), 0 if up else 255)])))
        if t < run + 0.6:
            x, y = G[ka][0], G[ka][1] - cy; pul = 1 + 0.06 * math.sin(t * 9)
            c.drawCircle(x, y, (r + 14) * pul, stroke_paint((255, 255, 255), 16, 70, blur=10))
            c.drawCircle(x, y, (r + 14) * pul, stroke_paint((255, 255, 255), 5, 235))
        if text:
            if t < run - 0.3:
                draw_text(c, l1, W / 2, 175, 78, WHITE)
                kc = max([k for k in caps if k <= ka], default=None)
                if ka == n - 1: draw_text(c, f"LAST GEAR: {big}", W / 2, 240, 46, YELLOW, stroke=5)
                elif kc is not None: draw_text(c, f"gear {kc + 1}: {caps[kc]}", W / 2, 240, 46, YELLOW, stroke=5)
                else: draw_text(c, l2, W / 2, 240, 44, WHITE, stroke=5)
            elif t < run + outro - 1.6:
                u = min(1, (t - run + 0.3) / 0.3); s_ = 1 + 0.3 * (1 - u)
                c.save(); c.translate(W / 2, 200); c.scale(s_, s_); draw_text(c, fin1, 0, 0, 62, YELLOW, a=int(255 * u)); c.restore()
                draw_text(c, f"one turn = {big.lower()}", W / 2, 268, 46, WHITE, stroke=5, a=int(255 * u))
            else:
                u = min(1, (t - (run + outro - 1.6)) / 0.4)
                draw_text(c, fin2, W / 2, 880, 84, YELLOW, a=int(255 * u))
                draw_text(c, f"{n} gears, each {ratio}x slower", W / 2, 960, 50, WHITE, a=int(255 * u))
        V.write(fr)
    return V.close(A)


TEMPLATES = {"gear_cosmic": {"fn": gear_cosmic, "fit": None, "inspo": "in-20261205-x1sw", "engine": "engine2",
                             "desc": "Zig-zag tower of glowing compound gears, each 10x slower; camera slides down as a pulsing ring lands on each gear and its 'turns once in...' label pops (1 SECOND -> 317 TRILLION YEARS) with cosmic milestone captions; ticks slow & deepen; sub-bass finale.",
                             "knobs": ["n (gears, 12-25)", "ratio", "r", "run", "outro", "zig", "gap", "l1", "l2"],
                             "title": "Each gear is 10x slower… the last one outlives every star ⭐ #shorts #satisfying"}}
