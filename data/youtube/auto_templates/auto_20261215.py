"""Auto-built Bounce Theory template (2026-12-15), no Claude: written by Gemini from the YouTube board idea
youtube-2026-12-01-1: 'Bounce Theory: Triple Harmonic Helix Wave #shorts #physics'. Passed autobuild.py safety + test render (25.0 s). """
from sims import *

def auto_triple_harmonic_helix_wave(path, seed=1, text=True, dry=False,
                                    n_bobs=18, cycle_time=22.0, R=210.0,
                                    c0=(40, 175, 255), c1=(200, 190, 30), c2=(180, 230, 120),
                                    l1="TRIPLE HARMONIC HELIX", l2="BOUNCE THEORY",
                                    sub="Watch the strands realign..."):
    rng = np.random.default_rng(seed)
    A = Audio()
    V = None if dry else Video(path)
    cv_ = Canvas(0.84)
    E = Ender(35)
    
    strand_cols = [c0, c1, c2]
    f_sync = int(cycle_time * FPS)
    prev_x = np.zeros((3, n_bobs))
    parts = []
    synced_f = None
    
    f = 0
    while not E.done(f):
        t = f / FPS
        
        P_pos = np.zeros((3, n_bobs, 2))
        P_z = np.zeros((3, n_bobs))
        P_x3d = np.zeros((3, n_bobs))
        
        for s in range(3):
            phase_offset = s * (TAU / 3.0)
            for k in range(n_bobs):
                fk = (14.0 + k) / cycle_time
                phase = TAU * fk * t + phase_offset + 0.25 * t
                x3d = R * math.cos(phase)
                y3d = R * math.sin(phase)
                z3d = -460.0 + k * (920.0 / (n_bobs - 1))
                
                px = CX + x3d
                py = (CY - 30.0) + z3d * 0.88 + y3d * 0.35
                
                P_pos[s, k] = (px, py)
                P_z[s, k] = y3d - z3d * 0.1
                P_x3d[s, k] = x3d
                
                if prev_x[s, k] * x3d < 0 and t > 0.4:
                    if k % 3 == 0:
                        A.note(t, (k + s * 2) % 15, v=0.08, d=0.25)
                prev_x[s, k] = x3d
        
        if f == f_sync and synced_f is None:
            synced_f = f
            A.chord(t, 0, v=0.35)
            A.chord(t + 0.12, 4, v=0.35)
            A.chord(t + 0.25, 7, v=0.4)
            for s_ in range(3):
                col = strand_cols[s_]
                for k_ in range(n_bobs):
                    px_, py_ = P_pos[s_, k_]
                    burst(parts, px_, py_, col, 12, 320.0, rng)
            E.finish(f, 3.0)
            
        if dry:
            f += 1
            continue
            
        img = cv_.frame()
        
        for k in range(n_bobs):
            p0, p1, p2 = P_pos[0, k], P_pos[1, k], P_pos[2, k]
            line(img, p0, p1, (90, 100, 110), 1)
            line(img, p1, p2, (90, 100, 110), 1)
            line(img, p2, p0, (90, 100, 110), 1)
            
        for s in range(3):
            col = strand_cols[s]
            for k in range(n_bobs - 1):
                line(img, P_pos[s, k], P_pos[s, k + 1], col, 2)
                line(cv_.trail, P_pos[s, k], P_pos[s, k + 1], col, 1)
                
        bobs_render = []
        for s in range(3):
            col = strand_cols[s]
            for k in range(n_bobs):
                px, py = P_pos[s, k]
                bobs_render.append((P_z[s, k], px, py, col))
        bobs_render.sort(key=lambda b: b[0])
        
        for _, px, py, col in bobs_render:
            circle(cv_.trail, px, py, 14, col)
            circle(img, px, py, 9, col)
            circle(img, px, py, 4, WHITE)
            
        step_parts(img, parts)
        
        if text:
            title(img, l1, l2)
            if synced_f is not None:
                caption(img, "PERFECT HARMONIC SYNC!", 1560, 68, YELLOW)
            else:
                caption(img, sub, 1560)
                
        V.write(img)
        f += 1
        
    return (f / FPS if E.end is not None and f < E.maxf else 999) if V is None else V.close(A)
