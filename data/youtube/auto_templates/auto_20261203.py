"""Auto-built Bounce Theory template (2026-12-03), no Claude: written by Gemini from the YouTube board idea
youtube-2026-11-27-1: '36 Pendulums Weaving a Hexagonal Harmonic Lattice #shorts #physics'. Passed autobuild.py safety + test render (29.5 s). """
from sims import *
import random

def auto_36_pendulums_weaving_hexagon(path, seed=1, text=True, dry=False, c0=(50, 205, 255), c1=(75, 125, 255), c2=(75, 220, 180), l1="WATCH 36 PENDULUMS", l2="HEXAGON HARMONIC LATTICE", sub="Mesmerizing rhythmic interference"):
    rng = np.random.default_rng(seed)
    A = Audio()
    V = None if dry else Video(path)
    cv_ = Canvas(0.90)
    E = Ender(45)

    n_pendulums = 36
    
    # Generate anchor points in a hexagonal lattice formation
    centers = []
    # Center core
    centers.append((CX, CY - 50))
    
    # Ring 1 (6 nodes)
    for i in range(6):
        a = i * TAU / 6
        centers.append((CX + 140 * math.cos(a), CY - 50 + 140 * math.sin(a)))
        
    # Ring 2 (12 nodes)
    for i in range(12):
        a = i * TAU / 12
        centers.append((CX + 270 * math.cos(a), CY - 50 + 270 * math.sin(a)))
        
    # Ring 3 (17 nodes to make exactly 36 total)
    for i in range(17):
        a = i * TAU / 17 + 0.1
        centers.append((CX + 400 * math.cos(a), CY - 50 + 400 * math.sin(a)))

    # Pendulum properties
    lengths = []
    angles = []
    speeds = []
    colors = []
    
    base_len = 120.0
    for i in range(n_pendulums):
        # vary length slightly for harmonic wave interference
        l = base_len + (i % 6) * 18.0 + rng.uniform(-5, 5)
        lengths.append(l)
        angles.append(rng.uniform(0.4, 0.9))
        # frequencies create harmonic weaving patterns
        speeds.append(1.2 + (i % 12) * 0.12)
        
        # Color gradient assignment
        blend = i / n_pendulums
        if blend < 0.5:
            col = (
                int(c0[0] * (1 - blend * 2) + c1[0] * (blend * 2)),
                int(c0[1] * (1 - blend * 2) + c1[1] * (blend * 2)),
                int(c0[2] * (1 - blend * 2) + c1[2] * (blend * 2))
            )
        else:
            blend2 = (blend - 0.5) * 2
            col = (
                int(c1[0] * (1 - blend2) + c2[0] * blend2),
                int(c1[1] * (1 - blend2) + c2[1] * blend2),
                int(c1[2] * (1 - blend2) + c2[2] * blend2)
            )
        colors.append(col)

    lengths = np.array(lengths)
    angles = np.array(angles)
    speeds = np.array(speeds)
    
    parts = []
    f = 0
    revealed = False
    
    while not E.done(f):
        t = f / FPS
        for _ in range(SUB):
            # Phase evolution
            angles += speeds * DT
            
            # Sound effects on lattice resonance peaks
            if f % 90 == 0 and not dry and t < 28.0:
                note_idx = int((t * 3) % 12)
                A.note(t, note_idx, 0.2, 0.3)

        if f == int(FPS * 26) and not revealed:
            revealed = True
            A.chord(t, 2, 0.4)
            E.finish(f, 3.5)

        if dry:
            f += 1
            continue

        img = cv_.frame()

        # Draw hexagon connection guides subtly
        for i in range(1, 7):
            p1 = centers[0]
            p2 = centers[i]
            p3 = centers[1 + (i % 6)]
            line(img, p1, p2, (35, 30, 25), 1)
            line(img, p2, p3, (35, 30, 25), 1)

        # Compute pendulum positions and draw trails & bobs
        for i in range(n_pendulums):
            cx, cy = centers[i]
            # Harmonic swing angle using sin superposition
            theta = angles[i] + math.sin(t * speeds[i] * 0.5) * 0.7
            x = cx + lengths[i] * math.sin(theta)
            y = cy + lengths[i] * math.cos(theta)
            
            # Draw string
            line(img, (cx, cy), (x, y), (40, 35, 30), 1)
            # Draw bob onto trail canvas for gorgeous light weaving
            circle(cv_.trail, x, y, 4, colors[i])
            # Draw crisp bob on frame
            circle(img, x, y, 5, colors[i])

        step_parts(img, parts)

        if text:
            title(img, l1, l2)
            if not revealed:
                caption(img, sub, 1560, 50, GREY)
            else:
                caption(img, "HARMONIC HARMONY ACHIEVED", 1560, 64, c0)

        V.write(img)
        f += 1

    return f / FPS if V is None else V.close(A)
