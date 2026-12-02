"""Export an ARCHVIZ .blend to exchange formats.

Usage:
  blender -b model.blend -P export_model.py -- --out archviz/model --formats blend,glb,obj,stl [--blend model.blend]

Opening cutters (05_Openings) and cameras/lights are excluded; boolean modifiers are
applied in the exported meshes. The .blend itself stays editable.
"""
import argparse
import os
import sys

import bpy  # noqa: E402


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--formats", default="glb,obj")
    p.add_argument("--blend")
    return p.parse_args(argv)


def select_exportables():
    for ob in bpy.data.objects:
        ob.select_set(False)
    n = 0
    for ob in bpy.context.view_layer.objects:
        cutter = any(c.name == "05_Openings" for c in ob.users_collection)
        if ob.type == "MESH" and not cutter:
            ob.select_set(True)
            n += 1
    return n


def main():
    args = parse_args()
    if args.blend:
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(args.blend))
    src = bpy.data.filepath or "archviz_model.blend"
    stem = os.path.splitext(os.path.basename(src))[0]
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    fmts = [f.strip().lower() for f in args.formats.split(",") if f.strip()]
    n = select_exportables()
    written, failed = [], []
    for f in fmts:
        path = os.path.join(out, f"{stem}.{f}")
        try:
            if f == "blend":
                if os.path.abspath(src) != path:
                    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
            elif f in ("glb", "gltf"):
                bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_apply=True,
                                          export_format="GLB" if f == "glb" else "GLTF_SEPARATE")
            elif f == "obj":
                bpy.ops.wm.obj_export(filepath=path, export_selected_objects=True, apply_modifiers=True,
                                      export_materials=True, up_axis="Z", forward_axis="Y")
            elif f == "stl":
                if hasattr(bpy.ops.wm, "stl_export"):
                    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True, apply_modifiers=True)
                else:
                    bpy.ops.export_mesh.stl(filepath=path, use_selection=True, use_mesh_modifiers=True)
            elif f == "ifc":
                raise RuntimeError("IFC needs a BIM workflow (Bonsai/BlenderBIM); not exported")
            else:
                raise RuntimeError(f"unknown format '{f}'")
            written.append(path)
        except Exception as exc:  # report every failure, keep exporting the rest
            failed.append({"format": f, "error": str(exc)})
    print(f"ARCHVIZ_EXPORT_SUMMARY objects={n} written={written} failed={failed}")


if __name__ == "__main__":
    main()
