from auto_bounce2 import *
"""Inspo in-20261207-781t (Bounce Theory): 'Solving a 100x100 pyraminx'.

Black screen, a big 3D pyramid puzzle (tetrahedron) with 100 rows of tiny triangle stickers per face (40,000 stickers),
fully scrambled so it reads as grey noise. Thin slices twist (dark slabs poke out of the pyramid as they turn): slowly
at first (1, 2, 3 moves), then hundreds a second while the move counter races to ~90,000. The noise sorts itself out:
faces tint, then go solid in bands, then clean yellow / red / green / blue. Two quick zoom-ins on the stickers.
A continuous synth tone follows the solve rate; at the end the counter turns green, chime, and the solved pyramid
rolls over to show every face.

pyraminx(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 34 s).
"""
PY_COLS = [(222, 196, 84), (196, 32, 52), (44, 150, 70), (34, 66, 176)]   # yellow, red, green, blue


def _py_tex_maps(N, TS):
    y, x = np.mgrid[0:TS, 0:TS].astype(np.float32)
    p = (x + 0.5) / TS * N; q = (y + 0.5) / TS * N
    fa = np.floor(p); fb = np.floor(q); rp = p - fa; rq = q - fb; up = (rp + rq) < 1
    fa = np.clip(fa, 0, N - 1).astype(np.int32); fb = np.clip(fb, 0, N - 1).astype(np.int32)
    d = np.minimum(np.minimum(rp, rq), np.abs(1 - rp - rq))
    edge = np.where(d < 0.07 * max(1.0, 100 / N) ** 0.5, 0.78, 1.0).astype(np.float32)
    return fa, fb, (~up).astype(np.int32), edge


def pyraminx(path, seed=1, text=True, dry=False, N=100, moves=None, solve_at=28.0, outro=6.0, TS=520, size=780.0, spin=0.32,
             l1=None, l2=None, palette=None):
    rng = np.random.default_rng(seed); pal = np.array(palette or PY_COLS, np.float32)
    M = int(moves or 9.0 * N * N * rng.uniform(0.98, 1.02))
    l1 = l1 or "Solving a"; l1b = f"{N}x{N} pyraminx"; l2 = l2 or f"{4 * N * N:,} stickers"
    # geometry: apex up, base face down
    a = 1.0; Rc = a * math.sqrt(6) / 4; rb = a / math.sqrt(3)
    V = np.array([[0, Rc, 0]] + [[rb * math.cos(th), -Rc / 3, rb * math.sin(th)] for th in (math.pi / 2, math.pi / 2 + TAU / 3, math.pi / 2 + 2 * TAU / 3)])
    FACES = [(0, 1, 2), (0, 2, 3), (0, 3, 1), (1, 3, 2)]    # base (1,3,2) last
    # sticker state
    FA, FB, UP, EDGE = (None,) * 4 if dry else _py_tex_maps(N, TS)
    thr = []; scr = []
    for fi in range(4):
        band = rng.random((2 * N + 2,)); kind = int(rng.integers(3))
        ii, jj = np.mgrid[0:N, 0:N]; kk = [ii + jj, ii, jj][kind]
        t_ = 0.5 * rng.random((N, N, 2)) + 0.5 * band[np.clip(kk, 0, 2 * N + 1)][:, :, None]
        thr.append(t_.astype(np.float32))
        s_ = rng.integers(0, 3, (N, N, 2)); s_ = np.where(s_ >= fi, s_ + 1, s_); scr.append(s_)
    # move schedule
    intro_moves = 5; t_intro = 4.2
    def mcount(t):
        if t < t_intro: return min(intro_moves, int(t / (t_intro / (intro_moves + 0.6))))
        u = min(1.0, (t - t_intro) / (solve_at - t_intro)); g = u - (1 - math.exp(-5 * u)) / 5; g /= 1 - (1 - math.exp(-5)) / 5
        return int(intro_moves + (M - intro_moves) * g)
    def progress(t):
        return min(1.0, max(0.0, (mcount(t) - intro_moves) / (M - intro_moves))) ** 0.75
    # twists: (t0, dur, vertex, level s, direction)
    twists = []
    for k in range(intro_moves):
        twists.append((0.25 + k * t_intro / (intro_moves + 0.6), 0.42, int(rng.integers(4)), rng.uniform(0.25, 0.85), rng.choice([-1, 1])))
    t_ = t_intro
    while t_ < solve_at - 0.2:
        rate = (mcount(t_ + 0.05) - mcount(t_)) / 0.05
        conc = 1 + min(4, int(rate / 900)); dur = max(0.14, 0.4 - rate / 9000)
        for _ in range(conc): twists.append((t_ + rng.uniform(0, 0.05), dur, int(rng.integers(4)), rng.uniform(0.12, 0.95), rng.choice([-1, 1])))
        t_ += dur * 0.8
    zooms = [(rng.uniform(8.5, 10.5), 1.5), (rng.uniform(18, 21), 1.5)]
    total = solve_at + outro
    if PREV: total = min(total, PREV)
    A = Audio(); Vw = Writer(path, dry); fr = Frame(); nf = int(total * FPS)
    # continuous synth tone following the solve rate
    SR = 44100; ts_ = np.arange(int(total * SR)) / SR
    ctrl_t = np.linspace(0, total, 400); rate_c = np.array([(mcount(x + 0.1) - mcount(x)) / 0.1 for x in ctrl_t])
    rn = np.clip(np.log1p(rate_c) / math.log1p(max(rate_c.max(), 1)), 0, 1)
    fq = np.interp(ts_, ctrl_t, 98 + 300 * rn); ph = np.cumsum(TAU * fq / SR)
    env = np.interp(ts_, [0, 0.4, solve_at - 0.1, solve_at + 0.05, total], [0, 1, 1, 0, 0])
    tone = (0.5 * np.sin(ph) + 0.22 * np.sin(2 * ph + 0.3) + 0.1 * np.sin(3 * ph) + 0.08 * np.sin(1.006 * ph)) * env * 0.22
    A.clip(0, tone.astype(np.float32), SR)
    for t0, dur, *_ in twists[:intro_moves]: A.tone(t0, 1500, 0.2, 0.05, "tick"); A.tone(t0 + dur, 900, 0.14, 0.05, "clack")
    A.tone(solve_at, 0, 0.3, 0.8, "pop"); A.chord(solve_at + 0.02, 67, 0.25); A.chord(solve_at + 0.5, 72, 0.2)
    for z0, _ in zooms: A.tone(z0, 400, 0.18, 0.5, "whoosh")
    faces_tex = [None] * 4; last_p = -1
    for f in range(nf):
        t = f / FPS
        if dry: Vw.write(None); continue
        c = fr.c; fr.clear((6, 6, 9))
        p = progress(t)
        if abs(p - last_p) > 1e-4 or faces_tex[0] is None:
            for fi in range(4):
                st = np.where(thr[fi] < p, fi, scr[fi]) if p < 1 else np.full((N, N, 2), fi)
                img = pal[st[FA, FB, UP]] * EDGE[:, :, None]
                faces_tex[fi] = img
            last_p = p
        # camera
        u_end = max(0.0, t - solve_at)
        yaw = 0.5 + spin * t + 1.6 * _smooth(u_end / 3.0) * 1.0
        pitch = 0.20 - 0.95 * math.sin(math.pi * min(1.0, u_end / 4.5)) * (u_end > 0)
        cy_, sy_ = math.cos(yaw), math.sin(yaw); cp, sp_ = math.cos(pitch), math.sin(pitch)
        Ry = np.array([[cy_, 0, sy_], [0, 1, 0], [-sy_, 0, cy_]]); Rx = np.array([[1, 0, 0], [0, cp, -sp_], [0, sp_, cp]])
        Rm = Rx @ Ry
        zf, zc = 1.0, np.zeros(2)
        for z0, zd in zooms:
            if z0 <= t < z0 + zd:
                k = math.sin(math.pi * (t - z0) / zd); zf = 1 + 2.4 * k; zc = np.array([110.0, 60.0]) * k
        S = size * zf
        P3 = V @ Rm.T
        def scr_(q): return np.array([W / 2 + q[0] * S - zc[0] * zf, 860 - (q[1] - 0.05) * S - zc[1] * zf])
        P2 = np.array([scr_(q) for q in P3])
        Lt = np.array([-0.4, 0.6, 0.7]); Lt /= np.linalg.norm(Lt)
        vis = []
        for fi, (i0, i1, i2) in enumerate(FACES):
            n_ = np.cross(P3[i1] - P3[i0], P3[i2] - P3[i0]); n_ /= np.linalg.norm(n_)
            cen = (P3[i0] + P3[i1] + P3[i2]) / 3
            if n_ @ cen < 0: n_ = -n_
            if n_[2] > 0.001: vis.append((cen[2], fi, max(0.0, float(n_ @ Lt))))
        # active twist plates
        plates = []
        for t0, dur, vx, s, dr in twists:
            if t0 <= t < t0 + dur:
                ang = dr * TAU / 3 * _smooth((t - t0) / dur)
                axis = P3[vx] - P3[[i for i in range(4) if i != vx]].mean(0); axis /= np.linalg.norm(axis)
                others = [P3[i] for i in range(4) if i != vx]; tri = [P3[vx] + (o - P3[vx]) * s for o in others]
                ctr = sum(tri) / 3
                def rot(v, a_=ang):
                    v = v - ctr; return ctr + v * math.cos(a_) + np.cross(axis, v) * math.sin(a_) + axis * (axis @ v) * (1 - math.cos(a_))
                plates.append((tri, [rot(q) for q in tri], ctr))
        def draw_plates(front):
            for tri, rt_, ctr in plates:
                a2 = [scr_(q) for q in tri]; b2 = [scr_(q) for q in rt_]
                pa = polyline(a2, True); pb = polyline(b2, True)
                diff = skia.Op(pb, pa, skia.PathOp.kDifference_PathOp)
                if diff is None: continue
                for k in range(3):
                    ck = rt_[k]; isfront = (ck - ctr)[2] > 0
                    if isfront != front: continue
                    cc = scr_(ctr); d_ = b2[k] - cc
                    wedge = polyline([cc, cc + 9 * np.array([d_[0] * 0.5 - d_[1] * 0.866, d_[0] * 0.866 + d_[1] * 0.5]),
                                      cc + 9 * np.array([d_[0] * 0.5 + d_[1] * 0.866, -d_[0] * 0.866 + d_[1] * 0.5])], True)
                    piece = skia.Op(diff, wedge, skia.PathOp.kIntersect_PathOp)
                    if piece is None: continue
                    c.drawPath(piece, fill_paint((58, 60, 72))); c.drawPath(piece, stroke_paint((110, 110, 125), 1.5))
        draw_plates(False)
        for _, fi, lum in sorted(vis):
            i0, i1, i2 = FACES[fi]; V0, V1, V2 = P2[i0], P2[i1], P2[i2]
            shade = 0.5 + 0.5 * lum
            img = np.clip(faces_tex[fi] * shade, 0, 255).astype(np.uint8)
            im = skia.Image.fromarray(np.dstack([img, np.full(img.shape[:2], 255, np.uint8)]), colorType=skia.kRGBA_8888_ColorType)
            m = skia.Matrix.MakeAll((V1[0] - V0[0]) / TS, (V2[0] - V0[0]) / TS, V0[0], (V1[1] - V0[1]) / TS, (V2[1] - V0[1]) / TS, V0[1], 0, 0, 1)
            c.save(); c.concat(m); c.clipPath(polyline([(0, 0), (TS, 0), (0, TS)], True), doAntiAlias=True)
            c.drawImage(im, 0, 0, skia.SamplingOptions(skia.FilterMode.kNearest if zf > 1.3 else skia.FilterMode.kLinear)); c.restore()
            c.drawPath(polyline([V0, V1, V2], True), stroke_paint((20, 20, 24), 2.5))
        for tri, rt_, ctr in plates:               # slice line on the visible faces
            a2 = [scr_(q) for q in tri]
            c.drawPath(polyline(a2, True), stroke_paint((25, 25, 30), 2.2, 200))
        draw_plates(True)
        if text:
            done = t >= solve_at
            if not done:
                draw_text(c, l1, W / 2, 190, 70, WHITE, stroke=0); draw_text(c, l1b, W / 2, 268, 70, WHITE, stroke=0)
                draw_text(c, l2, W / 2, 322, 36, GREY, stroke=0)
            else:
                draw_text(c, l1b, W / 2, 230, 78, WHITE, stroke=0)
            mc = mcount(min(t, solve_at)) if t < solve_at else M
            s_ = f"{mc:,} move" + ("" if mc == 1 else "s")
            col = (120, 235, 140) if done else WHITE
            pop = 1 + 0.25 * max(0.0, 1 - (t - solve_at) / 0.3) if done else 1.0
            c.save(); c.translate(W / 2, 1390); c.scale(pop, pop); draw_text(c, s_, 0, 0, 60, col, stroke=0); c.restore()
        Vw.write(fr)
    return Vw.close(A)


def _smooth(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)


TEMPLATES = {"pyraminx": {"fn": pyraminx, "fit": None, "inspo": "in-20261207-781t", "engine": "engine2",
                          "desc": "3D N x N pyramid puzzle (4N² tiny stickers) auto-solves: thin slices twist (slabs poke out), slow single moves then hundreds a second, counter races to ~9N² moves, noise sorts into solid yellow/red/green/blue, two sticker zoom-ins, synth tone follows the rate, green counter + chime + roll-over reveal.",
                          "knobs": ["N (size, 20-150)", "moves", "solve_at", "outro", "TS (texture res)", "size", "spin", "palette", "l1", "l2"],
                          "title": "Solving a 100x100 pyraminx 🤯 (40,000 stickers) #shorts #satisfying"}}
