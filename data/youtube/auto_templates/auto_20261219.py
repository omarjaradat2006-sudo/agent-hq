"""Auto-built Bounce Theory template (2026-12-19), no Claude: written by Gemini from the YouTube board idea
youtube-2026-12-05-1: 'Chaos Hexagon: 500 Elastic Balls Escape Test #shorts #physics'. Passed autobuild.py safety + test render (23.02 s). """
from sims import *

def auto_chaos_hexagon_500_elastic_ba(path, seed=1, text=True, dry=False, c0=(75, 75, 240), c1=(50, 205, 255), c2=(235, 95, 170), l1="CAN 500 BALLS ESCAPE?", l2="THE SHRINKING HEXAGON?", sub="Watch them find the exit..."):
    rng = np.random.default_rng(seed)
    A = Audio()
    V = None if dry else Video(path)
    cv_ = Canvas(0.88)
    E = Ender(40)

    # 500 elastic balls inside a hexagon
    n_balls = 500
    r = 9.0
    
    # Random initial positions tightly packed near center
    angles = rng.uniform(0, TAU, n_balls)
    dists = rng.uniform(0, 180, n_balls)
    pos = np.stack([CX + dists * np.cos(angles), CY + dists * np.sin(angles)], axis=-1)
    
    # Velocities
    vels = np.stack([rng.uniform(-300, 300, n_balls), rng.uniform(-300, 300, n_balls)], axis=-1)
    
    # Ball colors mapped from the knobs
    color_palette = [c0, c1, c2]
    ball_colors = [color_palette[rng.integers(0, len(color_palette))] for _ in range(n_balls)]
    
    # Hexagon parameters: progressive shrinking perimeter
    r_start = 520.0
    r_end = 260.0
    hex_angle = 0.0
    hex_speed = 0.65  # radians per second rotation
    
    parts = []
    escaped_count = 0
    escape_event_logged = False
    f = 0
    
    while not E.done(f):
        t = f / FPS
        sub_dt = DT / SUB
        
        # Shrink hexagon over time (from r_start down to r_end)
        progress = min(1.0, t / 18.0)
        current_r = r_start - (r_start - r_end) * (progress ** 1.4)
        
        for _ in range(SUB):
            hex_angle += hex_speed * sub_dt
            
            # Gravity / subtle turbulence
            vels[:, 1] += 500.0 * sub_dt
            pos += vels * sub_dt
            
            # Hexagon wall collision check
            # Vertices of hexagon
            hx_verts = []
            for i in range(6):
                a = hex_angle + i * (TAU / 6)
                hx_verts.append((CX + current_r * math.cos(a), CY + current_r * math.sin(a)))
            
            # Simple bounding check against 6 infinite lines of the hexagon
            for i in range(6):
                p1 = np.array(hx_verts[i])
                p2 = np.array(hx_verts[(i + 1) % 6])
                edge = p2 - p1
                length = math.hypot(*edge)
                if length < 1e-5:
                    continue
                edge_dir = edge / length
                normal = np.array([-edge_dir[1], edge_dir[0]]) # inward normal pointing to center
                
                # Vector from p1 to balls
                to_balls = pos - p1
                proj = np.sum(to_balls * edge_dir, axis=-1, keepdims=True)
                proj = np.clip(proj, 0, length)
                closest = p1 + proj * edge_dir
                
                dist_vec = pos - closest
                dists_to_wall = np.sqrt(np.sum(dist_vec ** 2, axis=-1))
                
                # Check penetration
                inside_mask = dists_to_wall < r
                if np.any(inside_mask):
                    # Push out and reflect velocity for colliding balls
                    for idx in np.where(inside_mask)[0]:
                        n_vec = dist_vec[idx]
                        d = dists_to_wall[idx]
                        if d > 1e-4:
                            n_unit = n_vec / d
                        else:
                            n_unit = normal
                        
                        # Correct position
                        pos[idx] = closest[idx] + n_unit * r
                        
                        # Reflect velocity
                        vn = np.dot(vels[idx], n_unit)
                        if vn < 0:
                            vels[idx] -= 1.8 * vn * n_unit
                            vels[idx] *= 0.96 # restitution
                            
                            # Audio hit occasionally
                            if rng.random() < 0.05 and t < 25:
                                A.pop(t, 0.15)

            # Ball-to-ball elastic collisions (approximate via pairwise grid or fast subset)
            # To keep performance high with 500 balls, do spatial bucket or random sampling pairs,
            # or rely on the engine's built-in collide_pair if applicable. Let's use simple vectorized distance checks for subset.
            # Actually, NumPy pairwise distance for 500x500 is 250k elements, perfectly fast in Python!
            diff = pos[:, None, :] - pos[None, :, :]
            dist_sq = np.sum(diff ** 2, axis=-1)
            min_dist = 2 * r
            colliding = (dist_sq < min_dist ** 2) & (dist_sq > 0)
            
            if np.any(colliding):
                ci, cj = np.nonzero(colliding)
                # Process unique pairs to avoid double handling
                valid = ci < cj
                ci, cj = ci[valid], cj[valid]
                for a_idx, b_idx in zip(ci, cj):
                    pa = pos[a_idx]
                    pb = pos[b_idx]
                    delta = pb - pa
                    dist = math.hypot(*delta)
                    if dist < min_dist and dist > 0.0:
                        overlap = 0.5 * (min_dist - dist)
                        normal = delta / dist
                        pos[a_idx] -= normal * overlap
                        pos[b_idx] += normal * overlap
                        
                        va = vels[a_idx]
                        vb = vels[b_idx]
                        k_vel = va - vb
                        vn = np.dot(k_vel, normal)
                        if vn > 0:
                            impulse = normal * vn * 0.95
                            vels[a_idx] -= impulse
                            vels[b_idx] += impulse
            
            # Check for escape (balls that breach past the expanding/shrinking threshold if a gate opens, or burst out at end)
            if t > 20.0 and not escape_event_logged:
                # Open up a gap in the hexagon at the end for dramatic escape!
                escape_event_logged = True
                A.chord(t, 2)
                for _ in range(120):
                    burst(parts, CX, CY, c1, 50, 800, rng)
                E.finish(f, 3.0)

        if dry:
            f += 1
            continue

        img = cv_.frame()

        # Draw hexagon walls
        hx_verts = []
        for i in range(6):
            a = hex_angle + i * (TAU / 6)
            hx_verts.append((CX + current_r * math.cos(a), CY + current_r * math.sin(a)))
        
        for i in range(6):
            p1 = hx_verts[i]
            p2 = hx_verts[(i + 1) % 6]
            # Leave a gap on one side if near the end
            if t > 20.0 and i == 0:
                # Open gap
                mid_p = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2)
                line(img, p1, mid_p, c1, 6)
            else:
                line(img, p1, p2, c1, 6)

        # Draw balls
        for i in range(n_balls):
            px, py = pos[i]
            col = ball_colors[i]
            circle(cv_.trail, px, py, r * 0.7, col)
            circle(img, px, py, r, col)

        step_parts(img, parts)

        if text:
            title(img, l1, l2)
            if t < 20.0:
                caption(img, f"BALLS: {n_balls} | PRESSURE MAX", 1530, 62, WHITE)
                caption(img, sub, 1640)
            else:
                caption(img, "TOTAL ESCAPE CHAOS!", 1530, 68, c1)
                caption(img, "Physics simulation complete.", 1640, 52, WHITE)

        V.write(img)
        f += 1

    return (f / FPS if E.end is not None and f < E.maxf else 999) if V is None else V.close(A)
