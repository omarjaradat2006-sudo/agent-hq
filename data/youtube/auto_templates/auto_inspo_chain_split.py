from auto_bounce2 import *
from auto_bounce2 import _smooth
"""Inspo in-20261207-rtk7 (Bounce Theory): 'The perfect chain reaction'.

Dark navy screen. One glowing yellow ball leaves a cyan wall paddle and hits a pair of resting balls; it stops dead and
the pair flies out on two branches (Newton's-cradle style), each pair hits the next pair, and so on: 1 -> 2 -> 4 -> 8 ...
At the tips the balls bounce off cyan paddles and the whole tree runs BACKWARDS, pairs re-merging into one ball that
returns to the wall. Every round the tree grows a level deeper (new nodes fade in, the old paddles move out), so the
burst gets bigger: 'moving: 32'. Click/pop on every split, paddle hit and merge; pitch climbs with depth.
Last frame = first frame (ball leaving the wall) so it loops.

chain_split(path, seed=1, text=True, dry=False, **knobs) -> seconds (about 20-30 s).
"""

CS_PAL = [(255, 214, 60), (255, 90, 170), (160, 110, 255), (60, 230, 220), (120, 235, 120), (255, 150, 60), (255, 80, 90)]


def _cs_tree(depth, L, th, x0, y0):
    """nodes[k] = list of (pos, dir) at depth k (k=0: the wall point). Every depth-k node (k>=1) has 2 children."""
    nodes = [[(np.array([x0, y0]), 0.0)], [(np.array([x0 + L[0], y0]), 0.0)]]
    for k in range(1, depth + 1):
        nxt = []
        for p, d in nodes[k]:
            for s in (-1, 1):
                a = d + s * th[k - 1]; nxt.append((p + L[k] * np.array([math.cos(a), math.sin(a)]), a))
        nodes.append(nxt)
    return nodes


def chain_split(path, seed=1, text=True, dry=False, depths=None, v0=265.0, acc=1.04, r=13.0, spread=None, shrink=0.70,
                palette=None, l1="The perfect chain reaction", label="moving: ", hold=2.2):
    rng = np.random.default_rng(seed); pal = palette or CS_PAL
    if depths is None: depths = [[1, 2, 3, 4, 5], [1, 3, 4, 5], [2, 3, 4, 5], [1, 2, 3, 5], [1, 3, 5, 5]][int(rng.integers(5))]
    D = max(depths)
    th = spread or [math.radians(a) for a in (rng.uniform(52, 62), rng.uniform(40, 55), rng.uniform(38, 50), 42, 38, 34)]
    L = [300.0]
    for k in range(1, D + 2): L.append(260.0 * shrink ** (k - 1))
    nodes = _cs_tree(D + 1, L, th, 0.0, 0.0)
    allp = np.array([p for lev in nodes for p, _ in lev]); mn, mx = allp.min(0), allp.max(0)
    sc = min(1.6, 960 / (mx[0] - mn[0] + 1), 1000 / (mx[1] - mn[1] + 1))
    off = np.array([W / 2 - (mn[0] + mx[0]) / 2 * sc, 930 - (mn[1] + mx[1]) / 2 * sc])
    P = [[off + p * sc for p, _ in lev] for lev in nodes]; Ls = [l * sc for l in L]
    # timeline of rounds
    rounds = []; T = 0.4
    for c, d in enumerate(depths):
        v = v0 * acc ** c; a = [T]
        for k in range(d): a.append(a[-1] + Ls[k] / v)            # a[k] = arrival at depth k (a[0] = leave wall)
        b = [0.0] * (d + 1); b[d] = a[d] + 2 * Ls[d] / v
        for k in range(d - 1, -1, -1): b[k] = b[k + 1] + Ls[k] / v
        rounds.append((d, a, b, v)); T = b[0]
    total = T + 0.4 + hold
    if PREV: total = min(total, PREV)
    A = Audio(); V = Writer(path, dry); fr = Frame(); nf = int(total * FPS)
    A.tone(0, E.midi(45), 0.10, total, "pad"); A.tone(0, E.midi(52), 0.06, total, "pad")
    scale = [0, 3, 5, 7, 10, 12, 15, 17]
    for c, (d, a, b, v) in enumerate(rounds):
        A.tone(a[0], 1200, 0.22, 0.06, "tick")
        for k in range(1, d + 1):
            A.note(a[k], 67 + scale[k], 0.16 + 0.02 * k, 0.25, "pluck"); A.tone(a[k], 900, 0.10 + 0.03 * k, 0.05, "clack")
        A.tone(a[d] + Ls[d] / v, 0, 0.18 + 0.04 * d, 0.12, "pop"); A.note(a[d] + Ls[d] / v, 79 + scale[d], 0.14, 0.5, "chime")
        for k in range(d, 0, -1): A.note(b[k], 67 + scale[k - 1], 0.14, 0.22, "pluck"); A.tone(b[k], 700, 0.10, 0.05, "clack")
        A.tone(b[0], 1000, 0.22, 0.06, "tick")
        if d == max(depths): A.chord(a[d] + Ls[d] / v, 60, 0.13)
    peak_shown = None
    for f in range(nf):
        t = f / FPS
        # which round
        ri = next((i for i, rd in enumerate(rounds) if t < rd[2][0]), None)
        if dry: V.write(None); continue
        c = fr.c; fr.clear((14, 18, 34), (6, 8, 16))
        if ri is None: d, a, b, v = rounds[-1][0], [t + 9] * 9, [t + 9] * 9, v0; live = False
        else: d, a, b, v = rounds[ri]; live = True
        # how deep the tree is shown (fade new levels in at the start of a round)
        cur_d = d
        prev_d = rounds[ri - 1][0] if live and ri > 0 else cur_d
        fade = _smooth((t - (rounds[ri][1][0] - 0.0)) / 0.5) if live and ri > 0 and cur_d != prev_d else 1.0
        # edges (ghost of the full tree + real levels)
        for k in range(1, D + 1):
            for j, p in enumerate(P[k]):
                for s in range(2):
                    q = P[k + 1][2 * j + s]
                    if k < cur_d:   al = 150
                    elif k == cur_d: al = 90
                    else: al = 18
                    col = pal[k % len(pal)]
                    c.drawLine(p[0], p[1], q[0], q[1], stroke_paint(col, 2.2, al))
        c.drawLine(P[0][0][0], P[0][0][1], P[1][0][0], P[1][0][1], stroke_paint(pal[0], 2.2, 150))
        # wall paddle + tip paddles
        wx, wy = P[0][0]
        c.drawLine(wx - 6, wy - 34, wx - 6, wy + 34, stroke_paint((60, 230, 255), 16, 60, blur=8))
        c.drawLine(wx - 6, wy - 30, wx - 6, wy + 30, stroke_paint((140, 245, 255), 7))
        for j, q in enumerate(P[cur_d + 1]):
            dirv = q - P[cur_d][j // 2]; dirv = dirv / (np.linalg.norm(dirv) + 1e-9); nrm = np.array([-dirv[1], dirv[0]])
            e1, e2 = q - nrm * 22, q + nrm * 22
            c.drawLine(e1[0], e1[1], e2[0], e2[1], stroke_paint((60, 230, 255), 12, int(55 * fade), blur=6))
            c.drawLine(e1[0], e1[1], e2[0], e2[1], stroke_paint((150, 245, 255), 5, int(255 * fade)))
        # node dots
        for k in range(1, cur_d + 1):
            for p in P[k]: c.drawCircle(p[0], p[1], 3, fill_paint(pal[k % len(pal)], 160))
        # balls: resting + moving
        moving = []; resting = []
        for k in range(1, cur_d + 1):
            for j, p in enumerate(P[k]):
                inc = P[k] [j] - P[k - 1][j // 2] if k > 1 else P[1][0] - P[0][0]
                inc = inc / (np.linalg.norm(inc) + 1e-9); nrm = np.array([-inc[1], inc[0]])
                if live and a[k] <= t < b[k]:
                    resting.append((p, pal[(k - 1) % len(pal)]))
                else:
                    resting.append((p + nrm * (r + 1), pal[k % len(pal)])); resting.append((p - nrm * (r + 1), pal[k % len(pal)]))
        if live:
            for k in range(0, d + 1):
                n_from = P[k] if k > 0 else P[0]
                for j, p in enumerate(n_from):
                    kids = [P[k + 1][2 * j], P[k + 1][2 * j + 1]] if k > 0 else [P[1][0]]
                    for q in kids:
                        if k < d:
                            if a[k] <= t < a[k + 1]: u = (t - a[k]) / (a[k + 1] - a[k]); moving.append((p + (q - p) * u, q - p, pal[k % len(pal)]))
                            elif b[k + 1] <= t < b[k]: u = 1 - (t - b[k + 1]) / (b[k] - b[k + 1]); moving.append((p + (q - p) * u, p - q, pal[k % len(pal)]))
                        else:
                            if a[k] <= t < b[k]:
                                h = (b[k] - a[k]) / 2; u = (t - a[k]) / h; u = u if u <= 1 else 2 - u
                                moving.append((p + (q - p) * u * 0.93, (q - p) if t - a[k] < h else (p - q), pal[k % len(pal)]))
        else:
            u = (t - rounds[-1][2][0]) * v0 / Ls[0]
            if u < 1: moving.append((P[0][0] + (P[1][0] - P[0][0]) * u, P[1][0] - P[0][0], pal[0]))
            else: resting.append((P[1][0] - np.array([r + 2, 0]), pal[0]))
        for p, col in resting: draw_sprite(c, sphere(tuple(int(x) for x in col)), p[0], p[1], r)
        for p, dv, col in moving:
            dv = dv / (np.linalg.norm(dv) + 1e-9); tail = p - dv * 110
            sh = skia.GradientShader.MakeLinear([tuple(tail), tuple(p)], [rgb(col, 0), rgb(col, 200)])
            pt = stroke_paint(col, r * 0.7); pt.setShader(sh); c.drawLine(tail[0], tail[1], p[0], p[1], pt)
            draw_sprite(c, glow_dot(tuple(int(x) for x in col), a=120), p[0], p[1], r * 2.6)
            draw_sprite(c, sphere(tuple(int(x) for x in col)), p[0], p[1], r * 1.08)
        n_mov = max(1, len(moving)) if live else 1
        if live:
            for k in range(1, d + 1):           # split flashes
                u = t - a[k]
                if 0 <= u < 0.25:
                    for p in P[k]: c.drawCircle(p[0], p[1], 14 + 70 * u, stroke_paint(pal[k % len(pal)], 3, int(200 * (1 - u / 0.25))))
        if text:
            draw_text(c, l1, W / 2, 230, 74, WHITE)
            f_ = E._font(70); s1 = label; s2 = f"{n_mov:,}"; w1 = f_.measureText(s1); w2 = f_.measureText(s2); x0 = W / 2 - (w1 + w2) / 2
            pk = n_mov == 2 ** max(depths)
            draw_text(c, s1, x0, 330, 70, WHITE, align="left"); draw_text(c, s2, x0 + w1, 330, 70, YELLOW, align="left")
            if pk and live: peak_shown = t
            if peak_shown is not None and live and rounds[ri][0] == max(depths):
                u = t - peak_shown
                draw_text(c, f"{2 ** max(depths)} BALLS AT ONCE!", W / 2, 1420, 70, YELLOW, a=int(255 * min(1, (u + 0.3) / 0.3)))
        V.write(fr)
    return V.close(A)


def fit_chain_split(start=1, lo=18, hi=36, **kw):
    for s in range(start, start + 30):
        d = chain_split(None, s, dry=True, **kw)
        if lo <= d <= hi: return s, d
    return start, d


TEMPLATES = {"chain_split": {"fn": chain_split, "fit": fit_chain_split, "inspo": "in-20261207-rtk7", "engine": "engine2",
                             "desc": "One glowing ball hits a resting pair, the pair flies out and hits the next pairs: 1->2->4->...->32, paddles at the tips send it all back and it re-merges into one ball at the wall. Tree grows a level each round; loops.",
                             "knobs": ["depths (list of round depths, max 6)", "v0", "acc", "r", "spread (branch angles)", "shrink", "palette", "l1", "label", "hold"],
                             "title": "The perfect chain reaction 🤯 1 ball becomes 32 #shorts #satisfying"}}
