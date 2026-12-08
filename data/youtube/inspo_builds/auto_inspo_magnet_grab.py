from auto_bounce2 import *
"""Inspo in-20261205-hdmn (Bounce Theory): '10 / 50 / 100 / 500 / 1000 MAGNET FORCE'.

Light grey studio. A heavy cylinder magnet rolls down a golden rail on thin stilts and over a gold tray packed with a
grid of steel balls. Weak magnet: it plucks a couple of balls. Stronger each round, until 1000 rips the whole tray up
into a giant ball of steel that falls off the end of the rail and rolls to a stop. Ticks and clicks for every ball that
snaps on, rolling rumble, a thud when it lands.

Own 3D: perspective camera, steel balls with magnetic pull (1/d^4), sphere contacts (scipy cKDTree), tray walls, floor.

magnet_grab(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 28 s).
"""
from scipy.spatial import cKDTree


def magnet_grab(path, seed=1, text=True, dry=False, forces=(10, 50, 100, 500, 1000), grid=18, speed=19.0, Rm=5.0, gap=2.6,
                round_secs=5.6, steel=(196, 200, 210), rail=(212, 160, 60), l_sub="how many balls will it grab?"):
    rng = np.random.default_rng(seed)
    r = 1.0; g = 80.0; NB = grid * grid; half = grid * r + 1.0
    lift_d = Rm + gap + r                                 # magnet centre -> ball right under it
    zr = (grid - 1) * r                                   # rail runs over the back row of the tray
    yrail = 2 * r + gap + Rm                              # magnet centre height over the tray
    x_ramp0, x_ramp1, x_end = 70.0, 36.0, -half - 6.0
    def path_y(x):
        if x > x_ramp1: u = (x - x_ramp1) / (x_ramp0 - x_ramp1); return yrail + 16.0 * u * u
        return yrail
    M = len(forces); total = M * round_secs
    if PREV: total = min(total, PREV)
    A = Audio(); V = Writer(path, dry); fr = Frame(); nf = int(total * FPS); sub = 4; dt = 1 / (FPS * sub)
    A.tone(0, E.midi(40), 0.09, total, "pad"); A.tone(0, E.midi(47), 0.05, total, "pad")
    F_ = 2050.0; CY = 900.0
    ball_sp = sphere(steel, 64, 1.0, 0.45)
    st = {}

    def new_round(ri):
        gx, gz = np.meshgrid(np.arange(grid), np.arange(grid))
        p = np.c_[(gx.ravel() - (grid - 1) / 2) * 2 * r, np.full(NB, r), (gz.ravel() - (grid - 1) / 2) * 2 * r].astype(float)
        p[:, :] += rng.normal(0, 0.02, p.shape) * [1, 0, 1]
        st.update(dict(ri=ri, F=forces[ri], p=p, v=np.zeros((NB, 3)), mx=x_ramp0, my=path_y(x_ramp0), mvx=-speed * 0.6, mvy=0.0, rail_on=True,
                       grabbed=np.zeros(NB, bool), shown=0, ang=0.0, last_tick=-1.0, landed=False, snap=0))
        A.tone(ri * round_secs + 0.02, 0, 0.14, 0.6, "whoosh")
        if ri: A.tone(ri * round_secs, 0, 0.12, 0.08, "pop")

    new_round(0)
    for f in range(nf):
        t = f / FPS; ri = min(M - 1, int(t / round_secs))
        if ri != st["ri"]: new_round(ri)
        s = st; p, v = s["p"], s["v"]
        for q in range(sub):
            ts = t + q * dt
            # magnet motion: rolls along the rail, then flies off the end and lands
            if s["rail_on"]:
                s["mvx"] = max(-speed * 1.25, s["mvx"] - (18.0 if s["mx"] > x_ramp1 else 0.0) * dt)
                if s["mx"] <= x_ramp1: s["mvx"] += (-speed - s["mvx"]) * min(1.0, dt * 3)
                s["mx"] += s["mvx"] * dt; s["my"] = path_y(s["mx"])
                if s["mx"] < x_end: s["rail_on"] = False; s["mvy"] = 0.0
            else:
                s["mvy"] -= g * dt; s["mx"] += s["mvx"] * dt; s["my"] += s["mvy"] * dt
                if s["my"] < Rm:
                    if not s["landed"]: A.tone(ts, 0, min(0.5, 0.25 + 0.0006 * s["shown"]), 0.4, "thud"); s["landed"] = True
                    s["my"] = Rm; s["mvy"] = -0.15 * s["mvy"] if s["mvy"] < -8 else 0.0; s["mvx"] *= 0.985
            s["ang"] += s["mvx"] / Rm * dt
            mpos = np.array([s["mx"], s["my"], zr]); mvel = np.array([s["mvx"], s["mvy"] if not s["rail_on"] else 0.0, 0.0])
            d = p - mpos; dist = np.linalg.norm(d, axis=1); nrm = d / np.maximum(dist, 1e-6)[:, None]
            a = np.minimum(1.6 * g * s["F"] / forces[0] * (lift_d / np.maximum(dist, Rm)) ** 3, 40 * g)
            acc = -nrm * a[:, None]; acc[:, 1] -= g
            onfloor = p[:, 1] < r + 0.05
            stick = onfloor & (acc[:, 1] <= 0)            # packed bed: a ball only moves once the pull can lift it
            acc[stick] = 0
            v += acc * dt
            v[stick, 0] *= 0.6; v[stick, 2] *= 0.6
            k = np.exp(-np.minimum(a, 30 * g) / g * 0.9 * dt * 10)          # strongly held balls ride along with the magnet
            v[:] = mvel + (v - mvel) * k[:, None]
            v[onfloor] *= 0.97
            p += v * dt
            # magnet body
            ins = dist < Rm + r
            if ins.any():
                p[ins] = mpos + nrm[ins] * (Rm + r)
                vn = ((v[ins] - mvel) * nrm[ins]).sum(1); neg = vn < 0
                ii = np.where(ins)[0][neg]
                if len(ii) and ts - s["last_tick"] > 0.025 and (-vn[neg]).max() > 6:
                    A.tone(ts, float(rng.uniform(2600, 4200)), min(0.4, 0.14 + 0.02 * len(ii)), 0.03, "tick"); s["last_tick"] = ts
                v[ii] -= vn[neg][:, None] * nrm[ii]
            # ball contacts
            for it_ in range(2):
                pr = cKDTree(p).query_pairs(2 * r, output_type="ndarray")
                if not len(pr): break
                i, j = pr[:, 0], pr[:, 1]; dd = p[j] - p[i]; dl = np.linalg.norm(dd, axis=1); n_ = dd / np.maximum(dl, 1e-6)[:, None]
                corr = n_ * ((2 * r - dl) * 0.5)[:, None]
                np.add.at(p, i, -corr); np.add.at(p, j, corr)
                if it_ == 0:
                    vn = ((v[j] - v[i]) * n_).sum(1); app = np.minimum(vn, 0)[:, None] * n_ * 0.5
                    np.add.at(v, i, app); np.add.at(v, j, -app)
            # floor + tray walls (only for balls low enough to hit them)
            fl = p[:, 1] < r
            if fl.any():
                hard = fl & (v[:, 1] < -10)
                if hard.any() and ts - s["last_tick"] > 0.03: A.tone(ts, float(rng.uniform(1500, 2600)), 0.2, 0.03, "clack"); s["last_tick"] = ts
                p[fl, 1] = r; v[fl, 1] = np.maximum(v[fl, 1], 0) * 0 + np.where(v[fl, 1] < 0, -0.2 * v[fl, 1], v[fl, 1])
            low = p[:, 1] < 1.6 * r
            for ax in (0, 2):
                inside_was = np.abs(p[:, ax] - v[:, ax] * dt) < half - r
                out = low & inside_was & (np.abs(p[:, ax]) > half - r)
                p[out, ax] = np.sign(p[out, ax]) * (half - r); v[out, ax] *= -0.3
        gr = int(((p[:, 1] > 2.6 * r) | (np.abs(p[:, 0]) > half) | (np.abs(p[:, 2]) > half)).sum())
        s["shown"] = max(s.get("shown", 0), gr)
        if dry: V.write(None); continue
        # camera follows the magnet a little
        tx = float(np.clip(0.8 * s["mx"], -34, 22)); T = np.array([tx, 2.0, 0.0]); C = T + np.array([-26.0, 44.0, -64.0])
        fwd = T - C; fwd /= np.linalg.norm(fwd); rt = np.cross([0, 1, 0], fwd); rt /= np.linalg.norm(rt); up = np.cross(fwd, rt)

        def proj(P):
            P = np.atleast_2d(P); dd = P - C; z = dd @ fwd
            return W / 2 + F_ * (dd @ rt) / z, CY - F_ * (dd @ up) / z, z
        c = fr.c
        c.drawRect(skia.Rect(0, 0, W, H), fill_paint((228, 231, 236), shader=skia.GradientShader.MakeLinear([(0, 0), (0, H)], [rgb((92, 104, 126)), rgb((206, 211, 220)), rgb((242, 243, 246))], [0.0, 760 / H, 1.0])))
        # tray
        tr = np.array([[-half, 0, -half], [half, 0, -half], [half, 0, half], [-half, 0, half]])
        X, Y, _ = proj(tr); pth = skia.Path(); pth.addPoly([skia.Point(float(x), float(y)) for x, y in zip(X, Y)], True)
        c.drawPath(pth, fill_paint((206, 208, 214)))
        trw = np.array([[-half, 1.2, -half], [half, 1.2, -half], [half, 1.2, half], [-half, 1.2, half]])
        Xw, Yw, _ = proj(trw)
        for e in range(4):
            q = [(X[e], Y[e]), (X[(e + 1) % 4], Y[(e + 1) % 4]), (Xw[(e + 1) % 4], Yw[(e + 1) % 4]), (Xw[e], Yw[e])]
            pp = skia.Path(); pp.addPoly([skia.Point(float(a_), float(b_)) for a_, b_ in q], True); c.drawPath(pp, fill_paint(mix(rail, (0, 0, 0), 0.15 if e in (0, 1) else 0.3)))
        # shadows
        sx, sy, sz = proj(np.c_[p[:, 0], np.zeros(NB), p[:, 2]])
        for x_, y_, z_, hgt in zip(sx, sy, sz, p[:, 1]):
            rr = F_ * r * 1.1 / z_; aa = int(max(0, 120 - hgt * 6))
            if aa > 4: c.drawOval(skia.Rect(x_ - rr, y_ - rr * 0.45, x_ + rr, y_ + rr * 0.45), fill_paint((40, 44, 60), aa, blur=3))
        ms = proj(np.array([s["mx"], 0, zr]))
        rr = F_ * Rm * 1.2 / ms[2][0]; c.drawOval(skia.Rect(ms[0][0] - rr, ms[1][0] - rr * 0.4, ms[0][0] + rr, ms[1][0] + rr * 0.4), fill_paint((30, 34, 50), max(20, int(120 - s["my"] * 4)), blur=12))
        # draw list: rail pieces, stilts, balls, magnet (painter's order by depth)
        items = []
        xs = np.linspace(x_end, x_ramp0, 40)
        for x0, x1 in zip(xs[:-1], xs[1:]):
            y0, y1 = path_y(x0) - Rm, path_y(x1) - Rm
            quad = np.array([[x0, y0, zr - 1.6], [x1, y1, zr - 1.6], [x1, y1, zr + 1.6], [x0, y0, zr + 1.6]])
            items.append((float(((quad.mean(0) - C) @ fwd)) + 3, "rail", quad))
        for x0 in np.arange(x_end + 2, x_ramp0, 7.0):
            for zz in (zr - 1.4, zr + 1.4):
                items.append((float(((np.array([x0, 2, zz]) - C) @ fwd)), "stilt", (x0, path_y(x0) - Rm, zz)))
        bz = (p - C) @ fwd
        for i in range(NB): items.append((float(bz[i]), "ball", i))
        items.append((float(((np.array([s["mx"], s["my"], zr]) - C) @ fwd)), "mag", None))
        items.sort(key=lambda it: -it[0])
        BX, BY, BZ = proj(p)
        for _, kind, obj in items:
            if kind == "ball":
                rr = F_ * r / BZ[obj]; draw_sprite(c, ball_sp, float(BX[obj]), float(BY[obj]), rr)
            elif kind == "rail":
                X, Y, _ = proj(obj); pp = skia.Path(); pp.addPoly([skia.Point(float(a_), float(b_)) for a_, b_ in zip(X, Y)], True)
                c.drawPath(pp, fill_paint(rail)); c.drawLine(float(X[0]), float(Y[0]), float(X[1]), float(Y[1]), stroke_paint(mix(rail, (255, 255, 255), 0.4), 3))
                c.drawLine(float(X[3]), float(Y[3]), float(X[2]), float(Y[2]), stroke_paint(mix(rail, (0, 0, 0), 0.35), 4))
            elif kind == "stilt":
                x0, ytop, zz = obj; X, Y, Z = proj(np.array([[x0, ytop, zz], [x0, 0, zz]]))
                c.drawLine(float(X[0]), float(Y[0]), float(X[1]), float(Y[1]), stroke_paint((190, 194, 204), max(2.0, F_ * 0.35 / Z[0])))
            else:
                _mg_magnet(c, proj, s["mx"], s["my"], Rm, s["ang"], zr)
        if text:
            Fv = s["F"]; k = min(1.0, (t - ri * round_secs) / 0.2)
            draw_text(c, f"{Fv} MAGNET FORCE", W / 2, 230, int(84 * (0.85 + 0.15 * k)), WHITE, stroke=0, shadow=True)
            if ri == 0 and l_sub: draw_text(c, l_sub, W / 2, 300, 44, (235, 238, 245), stroke=0, shadow=True)
            msg = f"BALLS GRABBED: {s['shown']} / {NB}"
            fw = E._font(42).measureText(msg) + 70
            c.drawRoundRect(skia.Rect(W / 2 - fw / 2, 1352, W / 2 + fw / 2, 1420), 34, 34, fill_paint((40, 46, 62), 220))
            draw_text(c, msg, W / 2, 1400, 42, YELLOW if s["shown"] == NB else WHITE, stroke=0, shadow=False)
        V.write(fr)
    return V.close(A)


def _mg_magnet(c, proj, mx, my, Rm, ang, zr):
    hw = Rm * 0.62; th = np.linspace(0, TAU, 40, endpoint=False)
    ring = np.c_[mx + Rm * np.cos(th), my + Rm * np.sin(th)]
    front = np.c_[ring, np.full(40, zr - hw)]; back = np.c_[ring, np.full(40, zr + hw)]
    Xf, Yf, _ = proj(front); Xb, Yb, _ = proj(back)
    pts = np.r_[np.c_[Xf, Yf], np.c_[Xb, Yb]]
    from scipy.spatial import ConvexHull
    hull = ConvexHull(pts); hp = skia.Path(); hp.addPoly([skia.Point(float(pts[i, 0]), float(pts[i, 1])) for i in hull.vertices], True)
    c.drawPath(hp, fill_paint((44, 46, 54)))
    fp = skia.Path(); fp.addPoly([skia.Point(float(x), float(y)) for x, y in zip(Xf, Yf)], True)
    cx_, cy_ = float(Xf.mean()), float(Yf.mean())
    c.drawPath(fp, fill_paint((150, 154, 164), shader=skia.GradientShader.MakeRadial((cx_ - 20, cy_ - 25), float(np.ptp(Xf)) * 0.7, [rgb((205, 208, 216)), rgb((120, 124, 136))])))
    c.drawPath(fp, stroke_paint((60, 62, 70), 3))
    inner = np.c_[mx + Rm * 0.55 * np.cos(th), my + Rm * 0.55 * np.sin(th), np.full(40, zr - hw - 0.01)]
    Xi, Yi, _ = proj(inner); ip = skia.Path(); ip.addPoly([skia.Point(float(x), float(y)) for x, y in zip(Xi, Yi)], True)
    c.drawPath(ip, stroke_paint((110, 114, 126), 2, 160))
    mk = proj(np.array([[mx + Rm * 0.8 * math.cos(ang), my + Rm * 0.8 * math.sin(ang), zr - hw - 0.02]]))
    c.drawCircle(float(mk[0][0]), float(mk[1][0]), 4, fill_paint((90, 94, 106)))


TEMPLATES = {"magnet_grab": {"fn": magnet_grab, "fit": None, "inspo": "in-20261205-hdmn", "engine": "engine2",
                             "desc": "Light studio: cylinder magnet rolls down a golden rail on stilts over a gold tray of steel balls (own 3D, magnetic pull 1/d^4, sphere contacts). Rounds 10/50/100/500/1000 MAGNET FORCE: plucks a few, then rips the whole tray into a ball of steel that falls off the rail. Ticks, clicks, rumble, thud.",
                             "knobs": ["forces", "grid (balls per side)", "speed", "Rm (magnet size)", "gap", "round_secs", "steel", "rail", "l_sub"],
                             "title": "10 vs 1000 magnet force 🧲 which one grabs them all? #shorts #physics"}}
