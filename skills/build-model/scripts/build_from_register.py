"""Build a Blender scene from an ARCHVIZ project register.

Usage:
  blender -b -P build_from_register.py -- --register archviz/project.json --out model.blend
  python3 build_from_register.py -- --register ... --out ...      (with the bpy module)
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import archviz_geom as G  # noqa: E402

import bpy  # noqa: E402
import bmesh  # noqa: E402

COLLECTIONS = {
    "terrain": "01_Terrain", "slab": "02_Slabs", "wall": "03_Walls",
    "column": "04_Columns", "opening": "05_Openings", "roof": "06_Roofs",
    "stair": "07_Stairs", "box": "08_Generic",
}
EXTRA_COLLECTIONS = ["09_Environment", "10_Cameras_Lights"]
PLACEHOLDER_COLOR = (0.62, 0.58, 0.70)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--register", required=True)
    p.add_argument("--out", required=True)
    return p.parse_args(argv)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.unit_settings.system = "METRIC"
    s.unit_settings.scale_length = 1.0
    s.unit_settings.length_unit = "METERS"


def get_collection(name):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def make_material(m):
    mat = bpy.data.materials.new(m["id"])
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    placeholder = m.get("placeholder") or m["id"].startswith("PLACEHOLDER_")
    color = PLACEHOLDER_COLOR if placeholder else tuple(m.get("base_color", (0.8, 0.8, 0.8)))
    mat.diffuse_color = (*color, 1.0)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = float(m.get("roughness", 0.6))
        bsdf.inputs["Metallic"].default_value = float(m.get("metallic", 0.0))
        tr = float(m.get("transmission", 0.0))
        for key in ("Transmission Weight", "Transmission"):
            if key in bsdf.inputs:
                bsdf.inputs[key].default_value = tr
                break
    mat["archviz_name"] = m.get("name", m["id"])
    mat["archviz_placeholder"] = bool(placeholder)
    mat["archviz_classification"] = m.get("classification", "PENDING")
    return mat


def mesh_object(name, verts, faces, collection):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.update()
    ob = bpy.data.objects.new(name, me)
    collection.objects.link(ob)
    return ob


def tag(ob, el, revision):
    ob["archviz_id"] = el["id"]
    ob["archviz_type"] = el["type"]
    ob["archviz_classification"] = el.get("classification", "PENDING")
    ob["archviz_source"] = ",".join(el.get("source", []))
    ob["archviz_revision"] = int(revision)


def safe_name(el):
    nm = el.get("name", "").strip().replace(" ", "_")
    return f"{el['id']}_{nm}" if nm else el["id"]


def main():
    args = parse_args()
    with open(args.register, encoding="utf-8") as fh:
        reg = json.load(fh)
    rev = reg.get("project", {}).get("revision", 0)
    reset_scene()
    for c in list(COLLECTIONS.values()) + EXTRA_COLLECTIONS:
        get_collection(c)

    mats = {m["id"]: make_material(m) for m in reg.get("materials", [])}
    elements = reg.get("elements", [])
    by_id = {e["id"]: e for e in elements}
    objects, built, skipped = {}, [], []

    order = ["terrain", "slab", "wall", "column", "roof", "stair", "box"]
    for t in order:
        for el in (e for e in elements if e["type"] == t):
            try:
                v, f = G.element_mesh(reg, el)
                ob = mesh_object(safe_name(el), v, f, get_collection(COLLECTIONS[t]))
                tag(ob, el, rev)
                if el.get("material") in mats:
                    ob.data.materials.append(mats[el["material"]])
                elif el.get("material"):
                    raise G.RegisterError(f"unknown material '{el['material']}'")
                objects[el["id"]] = ob
                built.append(el["id"])
            except (G.RegisterError, KeyError, TypeError, ValueError) as exc:
                skipped.append({"id": el.get("id"), "reason": f"{type(exc).__name__}: {exc}"})

    for el in (e for e in elements if e["type"] == "opening"):
        try:
            host_id = el["geometry"]["host"]
            host = by_id.get(host_id)
            if not host or host["type"] != "wall":
                raise G.RegisterError(f"host '{host_id}' is not a wall")
            if host_id not in objects:
                raise G.RegisterError(f"host wall '{host_id}' was not built")
            base = G.level_elevation(reg, host.get("level"))
            v, f = G.opening_cutter(el["geometry"], host, base)
            cutter = mesh_object(safe_name(el), v, f, get_collection(COLLECTIONS["opening"]))
            tag(cutter, el, rev)
            cutter.display_type = "WIRE"
            cutter.hide_render = True
            cutter["archviz_host"] = host_id
            mod = objects[host_id].modifiers.new(f"OPEN_{el['id']}", "BOOLEAN")
            mod.operation = "DIFFERENCE"
            mod.object = cutter
            if hasattr(mod, "solver"):
                mod.solver = "EXACT"
            built.append(el["id"])
        except (G.RegisterError, KeyError, TypeError, ValueError) as exc:
            skipped.append({"id": el.get("id"), "reason": f"{type(exc).__name__}: {exc}"})

    bpy.context.scene["archviz_register"] = os.path.abspath(args.register)
    bpy.context.scene["archviz_revision"] = int(rev)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.out))
    print("ARCHVIZ_BUILD_SUMMARY " + json.dumps({
        "blender": bpy.app.version_string, "out": args.out, "revision": rev,
        "built": len(built), "skipped": skipped,
    }, ensure_ascii=False))
    if skipped:
        sys.exit(2)


if __name__ == "__main__":
    main()
