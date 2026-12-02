"""Render ARCHVIZ views from a built .blend using cameras defined in the register.

Usage:
  blender -b model.blend -P render_views.py -- --register archviz/project.json --out archviz/renders \
      [--engine cycles|eevee|workbench] [--samples 128] [--views V01,V02] [--res 3000x2000] \
      [--sun-azimuth 135] [--sun-elevation 40] [--blend model.blend]

The script never modifies project geometry; it only adds cameras, a sun and a world,
and saves nothing back to the model file.
"""
import argparse
import json
import math
import os
import sys

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

ORTHO = {"isometric", "elevation_front", "elevation_side"}


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--register", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--engine", default="cycles", choices=["cycles", "eevee", "workbench"])
    p.add_argument("--samples", type=int, default=128)
    p.add_argument("--views", default="")
    p.add_argument("--res", default="")
    p.add_argument("--sun-azimuth", type=float, default=135.0, help="deg clockwise from north")
    p.add_argument("--sun-elevation", type=float, default=40.0)
    p.add_argument("--blend")
    return p.parse_args(argv)


def set_engine(scene, engine, samples):
    if engine == "cycles":
        scene.render.engine = "CYCLES"
        scene.cycles.samples = samples
        try:
            scene.cycles.use_denoising = True
        except AttributeError:
            pass
    elif engine == "eevee":
        for name in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
            try:
                scene.render.engine = name
                break
            except TypeError:
                continue
    else:
        scene.render.engine = "BLENDER_WORKBENCH"
        scene.display.shading.color_type = "MATERIAL"


def model_bounds():
    pts = []
    for ob in bpy.data.objects:
        if ob.type == "MESH" and "archviz_id" in ob and not ob.hide_render:
            pts += [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    if not pts:
        return Vector((0, 0, 0)), Vector((10, 10, 3))
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def default_views(lo, hi):
    c = (lo + hi) / 2
    size = max((hi - lo).x, (hi - lo).y, (hi - lo).z, 1.0)
    return [
        {"id": "AUTO_AERIAL", "kind": "aerial", "name": "Default aerial",
         "position": list(c + Vector((1.1, -1.3, 0.9)) * size), "target": list(c), "lens_mm": 35},
        {"id": "AUTO_ISO", "kind": "isometric", "name": "Default isometric",
         "position": list(c + Vector((1, -1, 0.8165)) * size * 2), "target": list(c), "ortho_scale": size * 1.6},
        {"id": "AUTO_FRONT", "kind": "elevation_front", "name": "Default front elevation",
         "position": [c.x, lo.y - size * 2, c.z], "target": list(c), "ortho_scale": max((hi - lo).x, (hi - lo).z) * 1.15},
    ]


def add_camera(view, coll):
    cam_data = bpy.data.cameras.new(view["id"])
    if view.get("kind") in ORTHO or "ortho_scale" in view:
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = float(view.get("ortho_scale", 20))
    else:
        cam_data.lens = float(view.get("lens_mm", 35))
    cam_data.clip_end = 10000
    cam = bpy.data.objects.new(f"CAM_{view['id']}", cam_data)
    coll.objects.link(cam)
    cam.location = Vector(view["position"])
    direction = Vector(view["target"]) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return cam


def setup_lighting(scene, coll, north_deg, az, el):
    sun_data = bpy.data.lights.new("ARCHVIZ_Sun", "SUN")
    sun_data.energy = 4.0
    sun_data.angle = math.radians(0.53)
    sun = bpy.data.objects.new("ARCHVIZ_Sun", sun_data)
    coll.objects.link(sun)
    # azimuth clockwise from north; north is +Y rotated by north_deg CCW
    a = math.radians(-az + north_deg)
    d = Vector((-math.sin(a), math.cos(a), 0)) * math.cos(math.radians(el))
    d.z = math.sin(math.radians(el))
    sun.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    world = scene.world or bpy.data.worlds.new("ARCHVIZ_World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.62, 0.72, 0.85, 1.0)
        bg.inputs["Strength"].default_value = 0.8
    try:
        scene.view_settings.view_transform = "AgX"
    except TypeError:
        scene.view_settings.view_transform = "Filmic"


def main():
    args = parse_args()
    if args.blend:
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(args.blend))
    with open(args.register, encoding="utf-8") as fh:
        reg = json.load(fh)
    rev = reg.get("project", {}).get("revision", 0)
    scene = bpy.context.scene
    coll = bpy.data.collections.get("10_Cameras_Lights") or bpy.data.collections.new("10_Cameras_Lights")
    if coll.name not in scene.collection.children:
        scene.collection.children.link(coll)
    set_engine(scene, args.engine, args.samples)
    setup_lighting(scene, coll, reg.get("project", {}).get("north_angle_deg", 0), args.sun_azimuth, args.sun_elevation)

    views = reg.get("views") or default_views(*model_bounds())
    wanted = {v for v in args.views.split(",") if v}
    if wanted:
        views = [v for v in views if v["id"] in wanted]
    os.makedirs(args.out, exist_ok=True)
    done = []
    for view in views:
        cam = add_camera(view, coll)
        scene.camera = cam
        res = args.res or "x".join(map(str, view.get("resolution", [2400, 1600])))
        w, h = map(int, res.lower().split("x"))
        scene.render.resolution_x, scene.render.resolution_y = w, h
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        slug = view.get("name", view["kind"]).replace(" ", "_")
        path = os.path.join(os.path.abspath(args.out), f"{view['id']}_{slug}_r{rev}.png")
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        done.append(path)
    placeholders = sorted(m.name for m in bpy.data.materials if m.get("archviz_placeholder"))
    print("ARCHVIZ_RENDER_SUMMARY " + json.dumps({"engine": scene.render.engine, "revision": rev,
                                                  "renders": done, "placeholder_materials": placeholders}))


if __name__ == "__main__":
    main()
