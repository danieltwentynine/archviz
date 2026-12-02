"""Pure-Python geometry generation for ARCHVIZ register elements.

No bpy dependency: every function returns (verts, faces) in world coordinates
(meters, Z up). The Blender builder turns these into meshes; tests can run
without Blender.
"""
import math


class RegisterError(ValueError):
    pass


def level_elevation(register, level_id):
    if level_id is None:
        return 0.0
    for lv in register.get("levels", []):
        if lv["id"] == level_id:
            return float(lv.get("elevation", 0.0))
    raise RegisterError(f"unknown level '{level_id}'")


def _box(x0, y0, z0, x1, y1, z1):
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return v, f


def _signed_area(poly):
    a = 0.0
    for i in range(len(poly)):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % len(poly)]
        a += x0 * y1 - x1 * y0
    return a / 2.0


def prism(poly, z0, z1):
    """Extrude a simple 2D polygon between z0 and z1 (z1 > z0)."""
    pts = [tuple(map(float, p[:2])) for p in poly]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    if len(pts) < 3:
        raise RegisterError("polygon needs at least 3 points")
    if _signed_area(pts) < 0:
        pts.reverse()  # counter-clockwise so normals point outwards
    n = len(pts)
    verts = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return verts, faces


def _rotate(pts, origin, deg):
    if not deg:
        return pts
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    ox, oy = origin
    return [(ox + (x - ox) * c - (y - oy) * s, oy + (x - ox) * s + (y - oy) * c) for x, y in pts]


def wall_footprint(g):
    (x0, y0), (x1, y1) = g["start"], g["end"]
    t = float(g["thickness"])
    L = math.hypot(x1 - x0, y1 - y0)
    if L <= 0:
        raise RegisterError("wall has zero length")
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    nx, ny = -uy, ux  # left normal
    just = g.get("justification", "center")
    if just == "center":
        a, b = t / 2, -t / 2
    elif just == "left":
        a, b = t, 0.0
    elif just == "right":
        a, b = 0.0, -t
    else:
        raise RegisterError(f"bad justification '{just}'")
    return [(x0 + nx * b, y0 + ny * b), (x1 + nx * b, y1 + ny * b),
            (x1 + nx * a, y1 + ny * a), (x0 + nx * a, y0 + ny * a)], L, (ux, uy), (nx, ny), (a, b)


def wall_profile(g):
    """Return [(s, h), ...] top heights along the wall (s from 0 to length).
    Flat walls: [(0, height), (L, height)]. `top_profile` overrides for gable/shed
    ends and stepped walls; s values must start at 0 and end at the wall length."""
    _, L, *_ = wall_footprint(g)
    prof = g.get("top_profile")
    if not prof:
        return [(0.0, float(g["height"])), (L, float(g["height"]))]
    prof = [(float(s), float(h)) for s, h in prof]
    if abs(prof[0][0]) > 1e-6 or abs(prof[-1][0] - L) > 1e-3:
        raise RegisterError(f"top_profile must run from 0 to wall length {L:.3f}")
    if any(b[0] <= a[0] for a, b in zip(prof, prof[1:])) or any(h <= 0 for _, h in prof):
        raise RegisterError("top_profile s must increase and heights must be > 0")
    return prof


def wall_area(g):
    p = wall_profile(g)
    return sum((s1 - s0) * (h0 + h1) / 2 for (s0, h0), (s1, h1) in zip(p, p[1:]))


def wall(g, base):
    _, L, (ux, uy), (nx, ny), (a, b) = wall_footprint(g)
    z0 = base + float(g.get("base_offset", 0.0))
    prof = wall_profile(g)
    x0, y0 = g["start"]
    # section in the wall plane: bottom edge then the top profile reversed
    sec = [(0.0, 0.0), (L, 0.0)] + [(s, h) for s, h in reversed(prof)]
    n = len(sec)

    def P(s, z, off):
        return (x0 + ux * s + nx * off, y0 + uy * s + ny * off, z0 + z)

    verts = [P(s, z, b) for s, z in sec] + [P(s, z, a) for s, z in sec]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, n + i, n + j, j))
    return verts, faces


def opening_cutter(g, host, base, margin=0.02):
    """Box slightly thicker than the host wall, used as a boolean cutter."""
    _, L, (ux, uy), (nx, ny), (a, b) = wall_footprint(host["geometry"])
    off, w = float(g["offset"]), float(g["width"])
    if off < 0 or off + w > L + 1e-6:
        raise RegisterError("opening extends beyond host wall length")
    x0, y0 = host["geometry"]["start"]
    s0x, s0y = x0 + ux * off, y0 + uy * off
    s1x, s1y = x0 + ux * (off + w), y0 + uy * (off + w)
    a += margin
    b -= margin
    pts = [(s0x + nx * b, s0y + ny * b), (s1x + nx * b, s1y + ny * b),
           (s1x + nx * a, s1y + ny * a), (s0x + nx * a, s0y + ny * a)]
    z0 = base + float(host["geometry"].get("base_offset", 0.0)) + float(g.get("sill", 0.0))
    return prism(pts, z0, z0 + float(g["height"]))


def slab(g, base):
    top = base + float(g.get("top", 0.0))
    return prism(g["polygon"], top - float(g["thickness"]), top)


def terrain(g, base):
    z = base + float(g.get("z", 0.0))
    pts = [tuple(map(float, p[:2])) for p in g["polygon"]]
    if _signed_area(pts) < 0:
        pts.reverse()
    return [(x, y, z) for x, y in pts], [tuple(range(len(pts)))]


def column(g, base):
    z0 = base + float(g.get("base_offset", 0.0))
    z1 = z0 + float(g["height"])
    cx, cy = g["center"]
    if g.get("shape", "rect") == "round":
        r = float(g["diameter"]) / 2
        n = 24
        pts = [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    else:
        w, d = map(float, g["size"])
        pts = [(cx - w / 2, cy - d / 2), (cx + w / 2, cy - d / 2), (cx + w / 2, cy + d / 2), (cx - w / 2, cy + d / 2)]
        pts = _rotate(pts, (cx, cy), g.get("rotation_deg", 0))
    return prism(pts, z0, z1)


def box(g, base):
    ox, oy = g["origin"]
    w, d, h = map(float, g["size"])
    z0 = base + float(g.get("base_offset", 0.0))
    pts = _rotate([(ox, oy), (ox + w, oy), (ox + w, oy + d), (ox, oy + d)], (ox, oy), g.get("rotation_deg", 0))
    return prism(pts, z0, z0 + h)


def roof(g, base=0.0):
    kind = g.get("kind", "flat")
    ox, oy = g["origin"]
    w, d = map(float, g["size"])
    ov = float(g.get("overhang", 0.0))
    t = float(g.get("thickness", 0.1))
    eave = float(g["eave_abs"])
    x0, y0, x1, y1 = ox - ov, oy - ov, ox + w + ov, oy + d + ov
    if kind == "flat":
        return _box(x0, y0, eave, x1, y1, eave + t)
    axis = g.get("ridge_axis", "x")
    span = d if axis == "x" else w
    if "ridge_abs" in g:
        ridge = float(g["ridge_abs"])
    elif "slope_deg" in g:
        run = span / 2 if kind == "gable" else span
        ridge = eave + math.tan(math.radians(float(g["slope_deg"]))) * run
    else:
        raise RegisterError("roof needs ridge_abs or slope_deg")
    # extend the slope over the overhang so eaves drop below eave_abs at the overhang edge
    run = span / 2 if kind == "gable" else span
    slope = (ridge - eave) / run if run else 0.0
    e_low = eave - slope * ov
    if kind == "shed":
        hi = ridge + slope * ov
        if axis == "x":  # slope rises toward +Y
            prof = [(y0, e_low), (y1, hi)]
        else:
            prof = [(x0, e_low), (x1, hi)]
        return _sweep_profile(prof, axis, (x0, x1) if axis == "x" else (y0, y1), t)
    if kind == "gable":
        if axis == "x":
            prof = [(y0, e_low), ((y0 + y1) / 2, ridge), (y1, e_low)]
            return _sweep_profile(prof, axis, (x0, x1), t)
        prof = [(x0, e_low), ((x0 + x1) / 2, ridge), (x1, e_low)]
        return _sweep_profile(prof, axis, (y0, y1), t)
    raise RegisterError(f"unsupported roof kind '{kind}'")


def _sweep_profile(prof, axis, extent, t):
    """Profile = [(u, z)...] across the span; swept along `axis` over extent.
    Builds a solid of thickness t above the profile line."""
    a0, a1 = extent
    top = [(u, z + t) for u, z in prof]
    ring = prof + list(reversed(top))  # closed 2D section in (u, z)
    n = len(ring)

    def P(a, u, z):
        return (a, u, z) if axis == "x" else (u, a, z)

    verts = [P(a0, u, z) for u, z in ring] + [P(a1, u, z) for u, z in ring]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, n + i, n + j, j))
    return verts, faces


def stair(g, base):
    ox, oy = g["origin"]
    wdt, run, rise, n = float(g["width"]), float(g["run"]), float(g["rise"]), int(g["steps"])
    tr, rs = run / n, rise / n
    verts, faces = [], []
    for i in range(n):
        v, f = _box(ox + i * tr, oy, base, ox + (i + 1) * tr, oy + wdt, base + (i + 1) * rs)
        k = len(verts)
        rot = _rotate([(x, y) for x, y, _ in v], (ox, oy), float(g.get("direction_deg", 0)))
        verts += [(rx, ry, z) for (rx, ry), (_, _, z) in zip(rot, v)]
        faces += [tuple(k + idx for idx in face) for face in f]
    return verts, faces


BUILDERS = {"wall": wall, "slab": slab, "terrain": terrain, "column": column,
            "box": box, "stair": stair}


def element_mesh(register, el):
    """Return (verts, faces) for a non-opening element."""
    t = el["type"]
    base = level_elevation(register, el.get("level"))
    if t == "roof":
        return roof(el["geometry"], base)
    if t not in BUILDERS:
        raise RegisterError(f"unsupported element type '{t}'")
    return BUILDERS[t](el["geometry"], base)


def bbox(verts):
    xs, ys, zs = zip(*verts)
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))
