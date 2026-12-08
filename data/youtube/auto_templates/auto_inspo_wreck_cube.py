from auto_bounce2 import *
"""Inspo in-20261205-vcz8 (Bounce Theory): 'How heavy a wrecking ball to smash the cube?'

Purple studio floor, a giant 9x9x9 puzzle cube (729 little cubies, red/blue/yellow faces showing) and a chrome wrecking
ball on a long cable. Round after round the ball gets heavier (1 kg, 10 kg, 100 kg, 1,000 kg, 10,000 kg, 100,000 kg) and
bigger; it swings in and the counter says 'Not one piece knocked out' -> '3 of 729' -> '81 of 729' ... '727 of 729'.
Final round the camera pushes into the flying debris. Tink / thud / crash on impact, a clatter for every cubie that hits
the floor.

Our own 3D: cubies are little rigid cubes (position, velocity, spin) drawn with perspective + back-face culling; glued
until the impact wave frees them; sphere contacts between cubies (scipy cKDTree), floor friction; pendulum ball.

wreck_cube(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 24 s).
"""
from scipy.spatial import cKDTree

WC_STICK = {(0, 1): (40, 110, 235), (0, -1): (245, 140, 30), (1, 1): (250, 214, 40), (1, -1): (245, 245, 245),
            (2, -1): (220, 30, 40), (2, 1): (30, 170, 80)}


def _wc_rodrigues(w, dt):
    n = np.linalg.norm(w, axis=1); th = n * dt; k = w / np.maximum(n, 1e-9)[:, None]
    K = np.zeros((len(w), 3, 3))
    K[:, 0, 1] = -k[:, 2]; K[:, 0, 2] = k[:, 1]; K[:, 1, 0] = k[:, 2]; K[:, 1, 2] = -k[:, 0]; K[:, 2, 0] = -k[:, 1]; K[:, 2, 1] = k[:, 0]
    return np.eye(3)[None] + np.sin(th)[:, None, None] * K + (1 - np.cos(th))[:, None, None] * (K @ K)


def _wc_kg(m):
    return f"{int(m):,} kg"


def wreck_cube(path, seed=1, text=True, dry=False, N=9, masses=(1, 10, 100, 1000, 10000, 100000), fracs=None, swing=0.8,
               side=1, push=True, l1="How heavy a wrecking ball", l2="to smash the cube?", stickers=None):
    rng = np.random.default_rng(seed); stick = stickers or WC_STICK
    M = len(masses); NN = N ** 3
    if fracs is None:
        base = [0.0, 0.004, 0.11, 0.86, 0.93, 0.997]
        fracs = [base[min(len(base) - 1, round(i * (len(base) - 1) / max(1, M - 1)))] for i in range(M)]
    targets = []
    for i, fr_ in enumerate(fracs):
        n = int(round(fr_ * NN * rng.uniform(0.9, 1.08))) if 0 < fr_ < 0.99 else (NN - int(rng.integers(1, 4)) if fr_ >= 0.99 else 0)
        if 0 < fr_ < 0.01: n = max(2, min(6, n))
        targets.append(min(n, NN))
    durs = [2.7, 2.9, 3.4, 4.0, 4.3, 7.0][:M] if M == 6 else [2.6 + 0.35 * i for i in range(M - 1)] + [7.0]
    starts = np.r_[0, np.cumsum(durs)][:-1]; total = float(sum(durs))
    if PREV: total = min(total, PREV)
    g = 40.0; dt = 1 / 120.0; sub = 2
    idx = np.array([(i, j, k) for i in range(N) for j in range(N) for k in range(N)])
    home = np.c_[idx[:, 0] - (N - 1) / 2, idx[:, 1] + 0.5, idx[:, 2] - (N - 1) / 2].astype(float)
    scol = np.full((NN, 6, 3), -1.0)
    for f_ in range(6):
        a, sgn = f_ // 2, (1 if f_ % 2 == 0 else -1)
        scol[:, f_] = stick[(a, sgn)]          # every cubie is a little puzzle cube: all faces coloured
    # local face geometry: centre, two tangents
    FL = []
    for f_ in range(6):
        a, sgn = f_ // 2, (1 if f_ % 2 == 0 else -1); e = np.eye(3)
        t1, t2 = e[(a + 1) % 3], e[(a + 2) % 3]
        c0 = sgn * 0.5 * e[a]; FL.append([c0 + 0.5 * t1 + 0.5 * t2, c0 + 0.5 * t1 - 0.5 * t2, c0 - 0.5 * t1 - 0.5 * t2, c0 - 0.5 * t1 + 0.5 * t2])
    FL = np.array(FL) * 0.97                                  # (6,4,3)
    FN = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float)
    LIGHT = np.array([0.35 * side, 1.0, -0.55]); LIGHT /= np.linalg.norm(LIGHT)
    A = Audio(); V = Writer(path, dry); fr = Frame(); nf = int(total * FPS)
    A.tone(0, E.midi(38), 0.05, total, "pad")
    C0 = np.array([13.0 * side, 12.5, -25.0]); T0 = np.array([0.0, 4.2, 0.0])
    C1 = np.array([6.0 * side, 4.2, -14.0]); T1 = np.array([0.0, 2.6, 1.0]); Fcam = 2050.0; CY = 960.0
    ball_sp = sphere((118, 122, 140), 256, 1.0, 0.5)
    state = {}

    def new_round(ri):
        m = masses[ri]; rb = 0.45 * 10 ** (math.log10(max(m, 1)) / 6.5)
        yimp = max(3.0, rb + 0.3); piv = np.array([0.0, 26.0, -1.2]); L = piv[1] - yimp
        imp = np.array([0.0, yimp, -N / 2])
        d = home - imp; score = np.sqrt(d[:, 0] ** 2 + d[:, 1] ** 2 + (0.6 * d[:, 2]) ** 2) - 0.45 * home[:, 1] + rng.normal(0, 0.35, NN)
        chosen = np.zeros(NN, bool); chosen[np.argsort(score)[:targets[ri]]] = True
        state.update(dict(ri=ri, m=m, rb=rb, piv=piv, L=L, phi=-swing, dphi=0.0, pos=home.copy(), v=np.zeros((NN, 3)), w=np.zeros((NN, 3)),
                          R=np.tile(np.eye(3), (NN, 1, 1)), rel=np.zeros(NN, bool), chosen=chosen, sched=np.full(NN, np.inf), t_imp=None,
                          contact=None, ef=min(1.0, math.log10(max(m, 1)) / 5), floor_last=-1.0, count=0, blocked=0))
        A.tone(starts[ri] + 0.05, 0, 0.16, 0.7, "whoosh")
        if ri > 0: A.tone(starts[ri], 0, 0.12, 0.08, "pop"); A.note(starts[ri], 60 + 2 * ri, 0.12, 0.4, "pluck")

    def ballpos(s_):
        return s_["piv"] + s_["L"] * np.array([0.0, -math.cos(s_["phi"]), math.sin(s_["phi"])])

    def release(ids, t, s_, bpos, bvel):
        if len(ids) == 0: return
        s_["rel"][ids] = True; s_["sched"][ids] = np.inf
        out = s_["pos"][ids] - s_["contact"]; dist = np.linalg.norm(out, axis=1); out = out / np.maximum(dist, 1e-6)[:, None]
        vb = np.linalg.norm(bvel); dirb = bvel / max(vb, 1e-6); ef = s_["ef"]; k = len(ids)
        fall = np.exp(-dist / (N * 0.55))
        s_["v"][ids] = (dirb[None] * (vb * rng.uniform(0.25, 0.95, k) * fall * (0.15 + 0.85 * ef))[:, None]
                        + out * rng.uniform(1.0, 2.5 + 5 * ef, k)[:, None] + np.c_[np.zeros(k), rng.uniform(0, 1 + 4 * ef + 6 * ef ** 4, k), np.zeros(k)])
        s_["w"][ids] = rng.normal(0, 2 + 6 * ef, (k, 3))

    cam_t = [C0.copy(), T0.copy()]
    new_round(0)
    for f in range(nf):
        t = f / FPS
        ri = int(np.searchsorted(starts, t, side="right") - 1)
        if ri != state["ri"]: new_round(ri)
        s_ = state; m = s_["m"]
        for q in range(sub):
            ts = t + q * dt
            if ts - starts[ri] < 0.35: continue          # hold before the swing
            # pendulum
            phi_prev = s_["phi"]; s_["dphi"] += -(g / s_["L"]) * math.sin(s_["phi"]) * dt; s_["phi"] += s_["dphi"] * dt
            bp = ballpos(s_); bvel = s_["L"] * s_["dphi"] * np.array([0.0, math.sin(s_["phi"]), math.cos(s_["phi"])])
            rb = s_["rb"]; pos, v, rel = s_["pos"], s_["v"], s_["rel"]
            dball = np.linalg.norm(pos - bp, axis=1); touch = dball < rb + 0.48
            lk = touch & ~rel
            if lk.any():
                if s_["t_imp"] is None:
                    s_["t_imp"] = ts; s_["contact"] = bp + np.array([0, 0, rb])
                    d = np.linalg.norm(home - s_["contact"], axis=1)
                    later = s_["chosen"] & ~lk
                    s_["sched"][later] = ts + d[later] / (18 + 30 * s_["ef"]) + rng.uniform(0, 0.08, later.sum())
                    mi = int(round(math.log10(max(m, 1))))
                    if mi == 0: A.tone(ts, 2100, 0.30, 0.12, "clack"); A.tone(ts, 3200, 0.12, 0.2, "chime")
                    elif mi == 1: A.tone(ts, 900, 0.32, 0.1, "clack"); A.tone(ts, 0, 0.25, 0.2, "thud")
                    else:
                        A.tone(ts, 0, min(0.3, 0.1 + 0.04 * mi), 0.6, "crash"); A.tone(ts, 0, min(0.34, 0.13 + 0.045 * mi), 0.5, "thud")
                        if mi >= 4: A.tone(ts, E.midi(26), 0.3, 1.6, "pad")
                bad = lk & ~s_["chosen"]
                if bad.any():                              # glued wall: the ball bounces back
                    s_["phi"] = phi_prev; s_["dphi"] *= -0.3; s_["blocked"] += 1
                    if s_["blocked"] > 1 and abs(s_["dphi"]) > 0.05: A.tone(ts, 1500, 0.08, 0.05, "clack")
                    bp = ballpos(s_)
                hit = np.where(lk & s_["chosen"])[0]; release(hit, ts, s_, bp, bvel)
            due = np.where((s_["sched"] <= ts) & ~rel)[0]
            if len(due): release(due, ts, s_, bp, bvel * 0.8)
            if not rel.any(): continue
            r_ = np.where(rel)[0]
            v[r_, 1] -= g * dt; pos[r_] += v[r_] * dt
            s_["R"][r_] = _wc_rodrigues(s_["w"][r_], dt) @ s_["R"][r_]
            # ball pushes free cubies
            pb = r_[np.linalg.norm(pos[r_] - bp, axis=1) < rb + 0.48]
            if len(pb):
                nrm = pos[pb] - bp; dd = np.linalg.norm(nrm, axis=1); nrm /= np.maximum(dd, 1e-6)[:, None]
                pos[pb] = bp + nrm * (rb + 0.48)[None] if np.ndim(rb) else bp + nrm * (rb + 0.48)
                vn = ((v[pb] - bvel) * nrm).sum(1); neg = vn < 0
                v[pb[neg]] -= (1.6 * vn[neg])[:, None] * nrm[neg]
            # cubie-cubie contacts
            pairs = cKDTree(pos).query_pairs(0.93, output_type="ndarray")
            if len(pairs):
                a, b = pairs[:, 0], pairs[:, 1]; keep = rel[a] | rel[b]; a, b = a[keep], b[keep]
                if len(a):
                    d = pos[b] - pos[a]; dist = np.linalg.norm(d, axis=1); n_ = d / np.maximum(dist, 1e-6)[:, None]
                    ia, ib = rel[a].astype(float), rel[b].astype(float); ws = ia + ib
                    corr = n_ * ((0.93 - dist) / ws)[:, None] * 0.8
                    np.add.at(pos, a, -corr * ia[:, None]); np.add.at(pos, b, corr * ib[:, None])
                    vn = ((v[b] - v[a]) * n_).sum(1); app = vn < 0
                    j = np.where(app, -1.25 * vn / ws, 0.0)[:, None] * n_
                    np.add.at(v, a, -j * ia[:, None]); np.add.at(v, b, j * ib[:, None])
            # floor
            fl = r_[pos[r_, 1] < 0.48]
            if len(fl):
                hard = fl[v[fl, 1] < -3.0]
                if len(hard) and ts - s_["floor_last"] > 0.03:
                    A.tone(ts, float(rng.uniform(1300, 2800)), min(0.22, 0.035 * math.sqrt(len(hard))), 0.04, "clack"); s_["floor_last"] = ts
                pos[fl, 1] = 0.48; v[fl, 1] = np.where(v[fl, 1] < 0, -0.22 * v[fl, 1], v[fl, 1]); v[fl, 0] *= 0.86; v[fl, 2] *= 0.86; s_["w"][fl] *= 0.82
            s_["w"][r_] *= 0.998
        if s_["t_imp"] is not None and f % 3 == 0:       # glued cubies with nothing under them fall
            lk = ~s_["rel"]; occ = np.zeros((N, N, N), bool); occ[idx[lk, 0], idx[lk, 1], idx[lk, 2]] = True
            below = np.ones(NN, bool); up_ = idx[:, 1] > 0
            below[up_] = occ[idx[up_, 0], idx[up_, 1] - 1, idx[up_, 2]]
            hang = np.where(lk & ~below & ~np.isfinite(s_["sched"]))[0]
            if len(hang):
                s_["rel"][hang] = True; s_["v"][hang] = rng.normal(0, 0.6, (len(hang), 3)); s_["w"][hang] = rng.normal(0, 1.5, (len(hang), 3))
        s_["count"] = int(((np.linalg.norm(s_["pos"] - home, axis=1) > 0.7) & s_["rel"]).sum())
        # camera
        if push and ri == M - 1 and s_["t_imp"] is not None:
            k = _wc_smooth(min(1.0, max(0.0, (t - s_["t_imp"] - 0.25) / 3.2)))
            cam_t = [C0 + (C1 - C0) * k, T0 + (T1 - T0) * k]
        else:
            cam_t = [C0.copy(), T0.copy()]
        if dry: V.write(None); continue
        C, T = cam_t; fwd = T - C; fwd /= np.linalg.norm(fwd); rt = np.cross([0, 1, 0], fwd); rt /= np.linalg.norm(rt); up = np.cross(fwd, rt)

        def proj(P):
            d = P - C; z = d @ fwd
            return W / 2 + Fcam * (d @ rt) / np.maximum(z, 0.05), CY - Fcam * (d @ up) / np.maximum(z, 0.05), z
        c = fr.c
        fr.clear((28, 20, 56), (138, 104, 232))
        hy = proj(np.array([0, 0, 400.0]))[1]
        c.drawRect(skia.Rect(0, hy - 140, W, hy + 60), fill_paint((90, 66, 180), 110, blur=60))
        pos, rel, R = s_["pos"], s_["rel"], s_["R"]
        # floor shadow of the glued block
        lockd = ~rel
        if lockd.any():
            occ = np.zeros((N, N, N), bool); occ[idx[lockd, 0], idx[lockd, 1], idx[lockd, 2]] = True
            pad = np.pad(occ, 1); inner = pad[2:, 1:-1, 1:-1] & pad[:-2, 1:-1, 1:-1] & pad[1:-1, 2:, 1:-1] & pad[1:-1, :-2, 1:-1] & pad[1:-1, 1:-1, 2:] & pad[1:-1, 1:-1, :-2] & occ
            interior = np.zeros(NN, bool); interior[lockd] = inner[idx[lockd, 0], idx[lockd, 1], idx[lockd, 2]]
            sh = np.array([[-N / 2 - 0.3, 0, -N / 2 - 0.3], [N / 2 + 0.3, 0, -N / 2 - 0.3], [N / 2 + 1.5, 0, N / 2 + 1.5], [-N / 2 - 0.3, 0, N / 2 + 0.6]])
            X, Y, _ = proj(sh); p_ = skia.Path(); p_.addPoly([(float(x), float(y)) for x, y in zip(X, Y)], True)
            c.drawPath(p_, fill_paint((20, 10, 50), 120, blur=22))
        else:
            interior = np.zeros(NN, bool)
        draw = np.where(~interior)[0]
        # small floor shadows for free cubies
        if rel.any():
            fp = pos[rel].copy(); fp[:, 1] = 0.0; X, Y, Z = proj(fp); ok = Z > 0.5
            for x, y, z in zip(X[ok], Y[ok], Z[ok]):
                rr = Fcam * 0.55 / z; c.drawOval(skia.Rect(x - rr, y - rr * 0.35, x + rr, y + rr * 0.35), fill_paint((20, 10, 50), 70, blur=3))
        cen = pos[draw]; Rd = R[draw]
        corners = np.einsum("nij,fkj->nfki", Rd, FL) + cen[:, None, None, :]          # (n,6,4,3)
        nrm = np.einsum("nij,fj->nfi", Rd, FN)                                          # (n,6,3)
        fc = cen[:, None, :] + nrm * 0.5
        vis = ((C[None, None, :] - fc) * nrm).sum(2) > 0
        X, Y, Z = proj(corners.reshape(-1, 3)); X = X.reshape(corners.shape[:3]); Y = Y.reshape(corners.shape[:3]); Z = Z.reshape(corners.shape[:3])
        depth = (cen - C) @ fwd
        shade = 0.55 + 0.45 * np.clip(nrm @ LIGHT, 0, 1)
        bp = ballpos(s_); bX, bY, bZ = proj(bp[None]); bdep = float((bp - C) @ fwd)
        order = np.argsort(-depth); ball_drawn = False
        pv = proj(s_["piv"][None]);
        def draw_ball():
            rr = Fcam * s_["rb"] / max(bZ[0], 0.1)
            c.drawLine(float(pv[0][0]), float(pv[1][0]), float(bX[0]), float(bY[0]), stroke_paint((30, 30, 40), max(2.0, rr * 0.06)))
            sh_ = proj(np.array([[bp[0], 0, bp[2]]])); sr = rr * (1.0 if bp[1] < 6 else 0.6)
            c.drawOval(skia.Rect(sh_[0][0] - sr, sh_[1][0] - sr * 0.3, sh_[0][0] + sr, sh_[1][0] + sr * 0.3), fill_paint((15, 5, 40), 110, blur=8))
            draw_sprite(c, ball_sp, float(bX[0]), float(bY[0]), rr)
        for oi in order:
            if not ball_drawn and depth[oi] < bdep: draw_ball(); ball_drawn = True
            if Z[oi].min() < 0.4: continue
            gi = draw[oi]
            for f_ in np.where(vis[oi])[0]:
                pts = [(float(X[oi, f_, q]), float(Y[oi, f_, q])) for q in range(4)]
                p_ = skia.Path(); p_.addPoly(pts, True); sd = shade[oi, f_]
                c.drawPath(p_, fill_paint((int(16 * sd + 4), int(16 * sd + 4), int(20 * sd + 4))))
                col = scol[gi, f_]
                if col[0] >= 0:
                    cx_, cy_ = sum(p[0] for p in pts) / 4, sum(p[1] for p in pts) / 4
                    q_ = skia.Path(); q_.addPoly([(cx_ + (x - cx_) * 0.82, cy_ + (y - cy_) * 0.82) for x, y in pts], True)
                    c.drawPath(q_, fill_paint((int(col[0] * sd), int(col[1] * sd), int(col[2] * sd))))
        if not ball_drawn: draw_ball()
        if text:
            draw_text(c, l1, W / 2, 178, 54, WHITE); draw_text(c, l2, W / 2, 242, 54, WHITE)
            mc = [(170, 232, 120), (200, 232, 110), (245, 214, 90), (250, 170, 80), (245, 120, 80), (240, 90, 80)][min(5, round(ri * 5 / max(1, M - 1)))]
            k = min(1.0, (t - starts[ri]) / 0.15); draw_text(c, _wc_kg(m), W / 2, 352, int(96 * (0.8 + 0.2 * k)), mc, stroke=8)
            if s_["t_imp"] is not None and t > s_["t_imp"] + 0.15:
                msg = "Not one piece knocked out" if s_["count"] == 0 else f"{min(s_['count'], targets[ri]):,} of {NN:,} knocked out"
                fw = E._font(40).measureText(msg) + 70
                c.drawRoundRect(skia.Rect(W / 2 - fw / 2, 1352, W / 2 + fw / 2, 1418), 33, 33, fill_paint((24, 20, 36), 230))
                draw_text(c, msg, W / 2, 1398, 40, WHITE, stroke=0, shadow=False)
        V.write(fr)
    return V.close(A)


def _wc_smooth(x):
    return x * x * (3 - 2 * x)


TEMPLATES = {"wreck_cube": {"fn": wreck_cube, "fit": None, "inspo": "in-20261205-vcz8", "engine": "engine2",
                            "desc": "Purple studio, giant 9x9x9 puzzle cube of 729 cubies (own 3D: perspective, culling, rigid cubies, sphere contacts). Chrome wrecking ball gets heavier each round 1 kg -> 100,000 kg; counter 'X of 729 knocked out'; final round camera pushes into the debris. Tink/thud/crash + floor clatter.",
                            "knobs": ["N (cube size)", "masses", "fracs (share knocked out per round)", "swing", "side (+1/-1 camera side)", "push", "stickers", "l1", "l2"],
                            "title": "How heavy a wrecking ball to smash the cube? 💥 #shorts #physics"}}
