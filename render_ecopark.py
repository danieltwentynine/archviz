"""
render_ecopark.py — render SketchUp views of the ecopark in Blender (Blender 4.2+ / 5.x).

Two steps:

    1) SETUP  — imports the SketchUp export, assigns materials, sets up sky + sun,
        and creates one camera per reference screenshot (screenshot shown as an
        overlay so you can line the camera up). Saves a .blend.

    blender -b -P render_ecopark.py -- setup \
        --model ~/ecopark/ecopark.fbx \
        --refs ~/ecopark/1.jpg ~/ecopark/3d.jpg \
        --out ~/ecopark/render

    2) RENDER — renders every camera whose name starts with CAM_.

    blender -b ~/ecopark/render/ecopark.blend -P render_ecopark.py -- render --preview
    blender -b ~/ecopark/render/ecopark.blend -P render_ecopark.py -- render --samples 256

Supported model formats: .fbx, .obj, .glb/.gltf, .usd/.usdz, .dae (only if your Blender
still has Collada import).

The geometry is never moved or reshaped: the script only adds materials, lights,
cameras and an optional ground plane under the model.
"""

import argparse
import math
import os
import sys
import warnings

warnings.filterwarnings("ignore", category=DeprecationWarning)

import bpy
from mathutils import Vector

# ---------------------------------------------------------------------------
# Material rules: if a SketchUp material NAME contains one of the keywords
# (case-insensitive), it gets these settings. Edit freely — the setup step prints
# every material name it could not match so you know what to add here.
# "keep_texture": True -> if the SketchUp material already has an image texture,
# keep it and only adjust roughness/bump.
# ---------------------------------------------------------------------------
MATERIAL_RULES = {
    # name: (keywords, settings)
    "thatch":   (["thatch", "palha", "sape", "sapê", "piacava", "piaçava", "cobertura", "roof", "telhado"],
                dict(color=(0.20, 0.11, 0.04), roughness=0.95, bump=0.6, bump_scale=60.0, keep_texture=True)),
    "grass":    (["grass", "grama", "gramado", "lawn", "vegeta", "jardim", "verde", "green"],
                dict(color=(0.11, 0.22, 0.06), roughness=0.9, bump=0.3, bump_scale=120.0, keep_texture=True)),
    "asphalt":  (["asphalt", "asfalto", "road", "estrada", "pavimento", "street"],
                dict(color=(0.05, 0.05, 0.055), roughness=0.85, bump=0.15, bump_scale=200.0, keep_texture=True)),
    "glass":    (["glass", "vidro", "janela", "window"],
                dict(color=(0.75, 0.85, 0.88), roughness=0.02, transmission=1.0, ior=1.45, keep_texture=False)),
    "wood":     (["wood", "madeira", "eucalipto", "pilar", "column", "coluna", "timber"],
                dict(color=(0.12, 0.06, 0.02), roughness=0.6, bump=0.15, bump_scale=40.0, keep_texture=True)),
    "plaster":  (["wall", "parede", "reboco", "plaster", "taipa", "adobe", "tijolo"],
                dict(color=(0.80, 0.74, 0.62), roughness=0.85, bump=0.05, bump_scale=80.0, keep_texture=True)),
    "concrete": (["concrete", "concreto", "cimento", "piso", "calcada", "calçada"],
                dict(color=(0.55, 0.54, 0.52), roughness=0.8, bump=0.05, bump_scale=80.0, keep_texture=True)),
    "green_roof": (["telhado_verde", "green_roof"],
                dict(color=(0.16, 0.22, 0.12), roughness=0.95, bump=0.4, bump_scale=150.0, keep_texture=True)),
    "metal":    (["metal", "aluminum", "aluminio", "alumínio", "inox", "cromado"],
                dict(color=(0.6, 0.6, 0.6), roughness=0.35, metallic=1.0, keep_texture=True)),
    "water":    (["water", "agua", "água", "lago", "lake", "pond"],
                dict(color=(0.05, 0.12, 0.14), roughness=0.03, keep_texture=False)),
}

# Exact material names -> rule name above. Use this when SketchUp names don't
# contain a useful keyword (e.g. "D07_Ochre_Flame": "thatch"). Wins over keywords.
MATERIAL_ASSIGN = {
    # ecopark model — identified with the 'key' renders
    "_auto_4": "grass",          # main terrain
    "_auto_5": "grass",          # terrain zones (overlap _auto_4 -> must match it)
    "_auto_7": "grass",
    "FrontColor": "grass",       # unpainted faces, shown green in her SketchUp style
    "D07_Ochre_Flame": "asphalt",  # winding paths
    "_auto_1": "asphalt",        # outer roads
    "istockphoto_134098730_612x612": "thatch",  # conical hut roofs (texture kept)
    "F01_Seafoam_Drift": "green_roof",          # flat roofs of round buildings
    "Brick_05_1K": "plaster",    # building walls (texture kept)
    "M03_Pewter_Shine": "concrete",  # hut bases
    "_auto_2": "water",          # ponds — confirm
}

SKETCHUP_FOV_DEG = 35.0  # SketchUp default field of view (vertical). Change if hers differs.


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def log(*a):
    print("[ecopark]", *a, flush=True)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(prog="render_ecopark.py")
    sub = p.add_subparsers(dest="mode", required=True)

    s = sub.add_parser("setup")
    s.add_argument("--model", required=True, help="SketchUp export (.fbx/.obj/.glb/.dae/.usdz)")
    s.add_argument("--refs", nargs="*", default=[], help="reference screenshots, one camera each")
    s.add_argument("--out", required=True, help="output folder (blend + renders)")
    s.add_argument("--name", default="ecopark", help="name of the .blend file")
    s.add_argument("--no-ground", action="store_true", help="don't add the ground plane")
    s.add_argument("--sun-azimuth", type=float, default=225.0, help="degrees, 0 = +Y (model north)")
    s.add_argument("--sun-elevation", type=float, default=35.0, help="degrees above horizon")

    r = sub.add_parser("render")
    r.add_argument("--engine", choices=["cycles", "eevee"], default="cycles")
    r.add_argument("--samples", type=int, default=256)
    r.add_argument("--preview", action="store_true", help="50%% size, 32 samples")
    r.add_argument("--scale", type=float, default=3.0, help="render size = reference size x scale")
    r.add_argument("--cameras", default="", help="comma list, e.g. CAM_V01 (default: all CAM_*)")
    r.add_argument("--out", default="", help="render folder (default: <blend folder>/renders)")
    r.add_argument("--exposure", type=float, default=0.0)
    r.add_argument("--cpu", action="store_true", help="force CPU instead of GPU (Metal)")

    k = sub.add_parser("key", help="flat colour-coded render to identify materials")
    k.add_argument("--top", type=int, default=12, help="how many of the largest materials to colour")
    k.add_argument("--out", default="", help="folder (default: <blend folder>/renders)")
    return p.parse_args(argv)


def enum_items(rna_owner, prop):
    try:
        return [i.identifier for i in rna_owner.bl_rna.properties[prop].enum_items]
    except Exception:
        return []


def get_collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def move_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


# ---------------------------------------------------------------------------
# SETUP
# ---------------------------------------------------------------------------
def import_model(path):
    path = os.path.abspath(os.path.expanduser(path))
    if not os.path.isfile(path):
        sys.exit(f"Model not found: {path}")
    ext = os.path.splitext(path)[1].lower()
    before = set(bpy.data.objects)

    if ext == ".fbx":
        with open(path, "rb") as f:
            if not f.read(20).startswith(b"Kaydara FBX Binary"):
                sys.exit("This FBX was saved as ASCII (text), which Blender can't import.\n"
                        "Re-export from SketchUp: Export > 3D Model > FBX > Options > untick "
                        "'Export to ASCII file'. Or export .obj instead.")
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == ".obj":
        if hasattr(bpy.ops.wm, "obj_import"):
            bpy.ops.wm.obj_import(filepath=path)
        else:
            bpy.ops.import_scene.obj(filepath=path)
    elif ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext in (".usd", ".usda", ".usdc", ".usdz"):
        bpy.ops.wm.usd_import(filepath=path)
    elif ext == ".dae":
        if not hasattr(bpy.ops.wm, "collada_import"):
            sys.exit("This Blender has no Collada (.dae) import. Export .fbx or .obj from SketchUp instead.")
        bpy.ops.wm.collada_import(filepath=path)
    else:
        sys.exit(f"Unsupported format {ext}. Use .fbx, .obj, .glb, .usdz or .dae")

    new = [o for o in bpy.data.objects if o not in before]
    if not new:
        sys.exit("Import produced no objects — check the export.")
    col = get_collection("01_Model")
    for o in new:
        move_to_collection(o, col)
    log(f"imported {len(new)} objects from {os.path.basename(path)}")
    return new


def bounds(objs):
    mn = Vector((math.inf,) * 3)
    mx = Vector((-math.inf,) * 3)
    found = False
    for o in objs:
        if o.type != "MESH":
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mn = Vector(map(min, mn, w))
            mx = Vector(map(max, mx, w))
            found = True
    if not found:
        sys.exit("No mesh geometry found in the import.")
    return mn, mx


def principled(mat):
    if not mat.use_nodes:
        mat.use_nodes = True
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    return None


def set_input(node, names, value):
    for n in names:
        if n in node.inputs:
            try:
                node.inputs[n].default_value = value
                return True
            except Exception:
                pass
    return False


def add_bump(mat, bsdf, strength, scale):
    nt = mat.node_tree
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    if "Detail" in noise.inputs:
        noise.inputs["Detail"].default_value = 8.0
    coord = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    noise.location = bsdf.location + Vector((-700, -400))
    coord.location = noise.location + Vector((-200, 0))
    bump.location = bsdf.location + Vector((-250, -400))


def apply_materials(objs):
    mats = {s.material for o in objs if o.type == "MESH" for s in o.material_slots if s.material}
    unmatched = []
    for mat in sorted(mats, key=lambda m: m.name):
        lname = mat.name.lower()
        key = MATERIAL_ASSIGN.get(mat.name)
        if key is None:
            key = next((k for k, (kws, _) in MATERIAL_RULES.items() if any(w in lname for w in kws)), None)
        rule = MATERIAL_RULES[key][1] if key in MATERIAL_RULES else None
        bsdf = principled(mat)
        if bsdf is None:
            unmatched.append(mat.name + " (no Principled BSDF)")
            continue
        if rule is None:
            # SketchUp colours come in with no roughness info: make them matte.
            set_input(bsdf, ["Roughness"], 0.8)
            set_input(bsdf, ["Specular IOR Level", "Specular"], 0.3)
            unmatched.append(mat.name)
            continue
        base = bsdf.inputs["Base Color"]
        has_tex = base.is_linked
        if not (has_tex and rule.get("keep_texture")):
            for l in list(base.links):
                mat.node_tree.links.remove(l)
            base.default_value = (*rule["color"], 1.0)
        set_input(bsdf, ["Roughness"], rule["roughness"])
        if "transmission" in rule:
            set_input(bsdf, ["Transmission Weight", "Transmission"], rule["transmission"])
            set_input(bsdf, ["IOR"], rule.get("ior", 1.45))
        if "metallic" in rule:
            set_input(bsdf, ["Metallic"], rule["metallic"])
        if rule.get("bump") and not bsdf.inputs["Normal"].is_linked:
            add_bump(mat, bsdf, rule["bump"], rule["bump_scale"])
        log(f"material  {mat.name!r:40} -> {key} ({'texture kept' if has_tex and rule.get('keep_texture') else 'colour set'})")
    if unmatched:
        log("UNMATCHED materials (left as SketchUp colours, matte). Map them in MATERIAL_ASSIGN:")
        for n in unmatched:
            log("   -", n)
    material_report(objs)


def material_report(objs):
    """Print every material's colour and total surface area — biggest first.
    The largest areas are usually terrain, paths and roofs."""
    area, users = {}, {}
    for o in objs:
        if o.type != "MESH":
            continue
        s = o.matrix_world.to_scale()
        k = abs(s.x * s.y * s.z) ** (2 / 3)
        slots = o.material_slots
        for poly in o.data.polygons:
            if poly.material_index < len(slots) and slots[poly.material_index].material:
                m = slots[poly.material_index].material
                area[m.name] = area.get(m.name, 0.0) + poly.area * k
                users[m.name] = m
    log("MATERIAL REPORT (area m2 | colour sRGB hex | texture? | name):")
    for name, a in sorted(area.items(), key=lambda x: -x[1]):
        m = users[name]
        b = principled(m)
        tex = "tex" if b and b.inputs["Base Color"].is_linked else "   "
        c = b.inputs["Base Color"].default_value if b else (0, 0, 0, 1)
        srgb = [(12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055) for v in c[:3]]
        hexc = "#" + "".join(f"{max(0, min(255, round(v * 255))):02x}" for v in srgb)
        log(f"   {a:>12,.1f} | {hexc} | {tex} | {name}")


def setup_world(sun_az, sun_el):
    scene = bpy.context.scene
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    try:
        sky = nt.nodes.new("ShaderNodeTexSky")
        types = enum_items(sky, "sky_type")
        for t in ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING", "HOSEK_WILKIE"):
            if t in types:
                sky.sky_type = t
                break
        if hasattr(sky, "sun_disc"):
            sky.sun_disc = False          # the Sun lamp below makes the shadows
        if hasattr(sky, "sun_elevation"):
            sky.sun_elevation = math.radians(sun_el)
        if hasattr(sky, "sun_rotation"):
            sky.sun_rotation = math.radians(sun_az)
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.12
        log(f"sky: {sky.sky_type}")
    except Exception as e:
        log("sky texture unavailable, using flat blue:", e)
        bg.inputs["Color"].default_value = (0.45, 0.65, 0.95, 1)
        bg.inputs["Strength"].default_value = 1.0

    env = get_collection("09_Environment")
    sun_data = bpy.data.lights.new("Sun", "SUN")
    sun_data.energy = 5.0
    sun_data.angle = math.radians(0.6)
    sun = bpy.data.objects.new("Sun", sun_data)
    env.objects.link(sun)
    # light points from azimuth/elevation towards the scene
    el, az = math.radians(sun_el), math.radians(sun_az)
    direction = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    sun.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()


def add_ground(mn, mx):
    size = max(mx.x - mn.x, mx.y - mn.y) * 20
    bpy.ops.mesh.primitive_plane_add(size=size, location=((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z - 0.05))
    g = bpy.context.active_object
    g.name = "Ground_extension"
    move_to_collection(g, get_collection("09_Environment"))
    m = bpy.data.materials.new("ENV_ground_grass")
    m.use_nodes = True
    b = principled(m)
    b.inputs["Base Color"].default_value = (0.09, 0.17, 0.05, 1)
    set_input(b, ["Roughness"], 0.95)
    g.data.materials.append(m)
    log("ground plane added under the model (09_Environment) — delete it if not wanted")


def add_cameras(refs, mn, mx):
    center = (mn + mx) / 2
    span = max((mx - mn).x, (mx - mn).y, 1.0)
    # rough starting positions — you align them to the overlay afterwards
    presets = [
        ("ground", Vector((0.0, -0.45, 0.06))),
        ("aerial", Vector((-0.35, -0.55, 0.18))),
    ]
    cams = []
    for i, ref in enumerate(refs or [None]):
        label, off = presets[i % len(presets)]
        name = f"CAM_V{i + 1:02d}_{label}"
        cd = bpy.data.cameras.new(name)
        cd.sensor_fit = "VERTICAL"
        cd.angle_y = math.radians(SKETCHUP_FOV_DEG)
        cd.clip_start = 0.1
        cd.clip_end = span * 50
        cam = bpy.data.objects.new(name, cd)
        get_collection("08_Cameras").objects.link(cam)
        cam.location = center + off * span + Vector((0, 0, mx.z - center.z))
        cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
        rx, ry = 1920, 1192
        if ref and not os.path.isfile(os.path.abspath(os.path.expanduser(ref))):
            folder = os.path.dirname(os.path.abspath(os.path.expanduser(ref)))
            imgs = [f for f in os.listdir(folder) if f.lower().endswith((".jpg", ".jpeg", ".png"))] \
                if os.path.isdir(folder) else []
            log(f"WARNING: reference '{ref}' not found — camera created without overlay. "
                f"Images in that folder: {imgs or 'none'}")
            ref = None
        if ref:
            refp = os.path.abspath(os.path.expanduser(ref))
            img = bpy.data.images.load(refp)
            img.pack()
            rx, ry = img.size[0], img.size[1]
            cd.show_background_images = True
            bgi = cd.background_images.new()
            bgi.image = img
            bgi.alpha = 0.5
            bgi.display_depth = "FRONT"
            bgi.frame_method = "STRETCH"
            cam["reference"] = os.path.basename(refp)
        cam["ref_w"], cam["ref_h"] = int(rx), int(ry)
        cams.append(cam)
        log(f"camera {name} (reference {rx}x{ry})")
    sc = bpy.context.scene
    sc.camera = cams[0]
    sc.render.resolution_x, sc.render.resolution_y = cams[0]["ref_w"], cams[0]["ref_h"]
    sc.render.resolution_percentage = 100


def do_setup(a):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs = import_model(a.model)
    mn, mx = bounds(objs)
    d = mx - mn
    log(f"model size: {d.x:.1f} x {d.y:.1f} x {d.z:.1f} (Blender units = metres)")
    if max(d) > 20000:
        log("WARNING: model looks huge — SketchUp may have exported in mm or inches. "
            "Re-export with units = metres.")
    apply_materials(objs)
    setup_world(a.sun_azimuth, a.sun_elevation)
    if not a.no_ground:
        add_ground(mn, mx)
    add_cameras(a.refs, mn, mx)
    cm = bpy.context.scene.view_settings
    vt = enum_items(cm, "view_transform")
    cm.view_transform = "AgX" if "AgX" in vt else ("Filmic" if "Filmic" in vt else cm.view_transform)
    out = os.path.abspath(os.path.expanduser(a.out))
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, f"{a.name}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    log(f"saved {path}")
    log("NEXT: open it in Blender, align each CAM_ to its overlay, save, then run 'render'.")


# ---------------------------------------------------------------------------
# RENDER
# ---------------------------------------------------------------------------
def enable_gpu():
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in ("METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"):
            try:
                prefs.compute_device_type = backend
            except Exception:
                continue
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type != "CPU"]
            if gpus:
                for d in prefs.devices:
                    d.use = True
                bpy.context.scene.cycles.device = "GPU"
                log(f"GPU: {backend} ({', '.join(d.name for d in gpus)})")
                return
    except Exception as e:
        log("GPU setup failed:", e)
    log("rendering on CPU")


def do_render(a):
    sc = bpy.context.scene
    if a.engine == "cycles":
        sc.render.engine = "CYCLES"
        samples = 32 if a.preview else a.samples
        sc.cycles.samples = samples
        sc.cycles.use_denoising = True
        if hasattr(sc.cycles, "use_adaptive_sampling"):
            sc.cycles.use_adaptive_sampling = True
        if a.cpu:
            sc.cycles.device = "CPU"
        else:
            enable_gpu()
    else:
        engines = enum_items(sc.render, "engine")
        sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
        samples = 16 if a.preview else min(a.samples, 128)
        if hasattr(sc.eevee, "taa_render_samples"):
            sc.eevee.taa_render_samples = samples
    sc.view_settings.exposure = a.exposure
    sc.render.image_settings.file_format = "PNG"
    sc.render.film_transparent = False

    wanted = [c.strip() for c in a.cameras.split(",") if c.strip()]
    cams = [o for o in sc.objects if o.type == "CAMERA" and o.name.startswith("CAM_")
            and (not wanted or any(o.name.startswith(w) for w in wanted))]
    if not cams:
        sys.exit("No CAM_ cameras found. Did you run 'setup' and open the saved .blend?")

    blend_dir = os.path.dirname(bpy.data.filepath) or os.getcwd()
    out = os.path.abspath(os.path.expanduser(a.out)) if a.out else os.path.join(blend_dir, "renders")
    os.makedirs(out, exist_ok=True)

    for cam in sorted(cams, key=lambda c: c.name):
        sc.camera = cam
        w, h = cam.get("ref_w", 1920), cam.get("ref_h", 1192)
        sc.render.resolution_x = int(w * a.scale)
        sc.render.resolution_y = int(h * a.scale)
        sc.render.resolution_percentage = 50 if a.preview else 100
        tag = "preview" if a.preview else "final"
        path = os.path.join(out, f"{cam.name}_{a.engine}_{samples}spp_{tag}.png")
        sc.render.filepath = path
        log(f"rendering {cam.name} {sc.render.resolution_x * sc.render.resolution_percentage // 100}x"
            f"{sc.render.resolution_y * sc.render.resolution_percentage // 100} @ {samples} samples ...")
        bpy.ops.render.render(write_still=True)
        log(f"saved {path}")


KEY_COLOURS = [
    ("RED", (1, 0, 0)), ("BLUE", (0, 0.2, 1)), ("YELLOW", (1, 0.9, 0)), ("MAGENTA", (1, 0, 1)),
    ("CYAN", (0, 1, 1)), ("ORANGE", (1, 0.4, 0)), ("PURPLE", (0.4, 0, 0.8)), ("LIME", (0.5, 1, 0)),
    ("PINK", (1, 0.6, 0.75)), ("BROWN", (0.35, 0.18, 0.05)), ("NAVY", (0, 0, 0.3)), ("TEAL", (0, 0.45, 0.4)),
]


def material_areas(objs):
    area, mats = {}, {}
    for o in objs:
        if o.type != "MESH":
            continue
        sc = o.matrix_world.to_scale()
        k = abs(sc.x * sc.y * sc.z) ** (2 / 3)
        slots = o.material_slots
        for poly in o.data.polygons:
            if poly.material_index < len(slots) and slots[poly.material_index].material:
                m = slots[poly.material_index].material
                area[m.name] = area.get(m.name, 0.0) + poly.area * k
                mats[m.name] = m
    return sorted(((n, a, mats[n]) for n, a in area.items()), key=lambda x: -x[1])


def do_key(a):
    """Renders flat images where each large material has a loud colour. Does not save the .blend."""
    sc = bpy.context.scene
    col = bpy.data.collections.get("01_Model")
    objs = list(col.all_objects) if col else [o for o in sc.objects if o.type == "MESH"]
    ranked = material_areas(objs)
    top = ranked[:min(a.top, len(KEY_COLOURS))]
    for _, _, m in ranked:
        m.diffuse_color = (0.25, 0.25, 0.25, 1)          # everything else: dark grey
    env = bpy.data.collections.get("09_Environment")
    if env:
        for o in env.all_objects:
            for s in getattr(o, "material_slots", []):
                if s.material:
                    s.material.diffuse_color = (0.08, 0.08, 0.08, 1)
    log("MATERIAL KEY (colour = material, largest first; everything else dark grey):")
    for (cname, rgb), (name, area, m) in zip(KEY_COLOURS, top):
        m.diffuse_color = (*rgb, 1)
        log(f"   {cname:8} {area:>12,.1f} m2  {name}")

    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "FLAT"
    sh.color_type = "MATERIAL"
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "Standard"

    blend_dir = os.path.dirname(bpy.data.filepath) or os.getcwd()
    out = os.path.abspath(os.path.expanduser(a.out)) if a.out else os.path.join(blend_dir, "renders")
    os.makedirs(out, exist_ok=True)

    cams = [o for o in sc.objects if o.type == "CAMERA" and o.name.startswith("CAM_")]
    # plus a straight-down view of the whole site
    mn, mx = bounds(objs)
    cd = bpy.data.cameras.new("KEY_top")
    cd.type = "ORTHO"
    w, h = mx.x - mn.x, mx.y - mn.y
    cd.ortho_scale = max(w, h) * 1.05
    cd.clip_end = (mx.z - mn.z) + 2000
    top_cam = bpy.data.objects.new("KEY_top", cd)
    sc.collection.objects.link(top_cam)
    top_cam.location = ((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mx.z + 500)
    top_cam["ref_w"], top_cam["ref_h"] = (1600, max(200, int(1600 * h / w))) if w >= h else (max(200, int(1600 * w / h)), 1600)

    for cam in cams + [top_cam]:
        sc.camera = cam
        if cam is top_cam:
            sc.render.resolution_x, sc.render.resolution_y = cam["ref_w"], cam["ref_h"]
        else:
            sc.render.resolution_x = int(cam.get("ref_w", 1920) * 1.5)
            sc.render.resolution_y = int(cam.get("ref_h", 1192) * 1.5)
        sc.render.resolution_percentage = 100
        path = os.path.join(out, f"KEY_{cam.name}.png")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        log(f"saved {path}")
    log("Key images only — the .blend was not changed.")


if __name__ == "__main__":
    args = parse_args()
    if args.mode == "setup":
        do_setup(args)
    elif args.mode == "key":
        do_key(args)
    else:
        do_render(args)
