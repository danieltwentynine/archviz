"""Compare a built ARCHVIZ .blend against its register.

Usage:
  blender -b model.blend -P validate_model.py -- --register archviz/project.json --out archviz/reports [--tol 0.01]

Checks per element: object exists, bounding box matches the register-derived geometry
within tolerance, wall net volume matches (gross minus openings) so failed boolean
cuts are caught, classification/revision tags in sync. Also reports tagged objects
that are not in the register (untracked geometry).
Writes validation_report.json and validation_report.md (auto section only).
"""
import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "build-model", "scripts"))
import archviz_geom as G  # noqa: E402

import bpy  # noqa: E402
import bmesh  # noqa: E402


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--register", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--tol", type=float, default=0.01)
    p.add_argument("--blend", help="open this .blend first (when run via the bpy module)")
    return p.parse_args(argv)


def world_bbox(ob):
    pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
    xs, ys, zs = zip(*[(p.x, p.y, p.z) for p in pts])
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def evaluated_volume(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.transform(ob.matrix_world)
    vol = abs(bm.calc_volume())
    bm.free()
    ev.to_mesh_clear()
    return vol


def main():
    args = parse_args()
    if args.blend:
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(args.blend))
    with open(args.register, encoding="utf-8") as fh:
        reg = json.load(fh)
    rev = reg.get("project", {}).get("revision", 0)
    tol = args.tol
    objs = {ob["archviz_id"]: ob for ob in bpy.data.objects if "archviz_id" in ob}
    elements = reg.get("elements", [])
    reg_ids = {e["id"] for e in elements}
    results = []

    openings_by_host = {}
    for e in elements:
        if e["type"] == "opening":
            openings_by_host.setdefault(e["geometry"]["host"], []).append(e)

    for el in elements:
        r = {"id": el["id"], "type": el["type"], "classification": el.get("classification"),
             "status": "verified", "checks": []}
        ob = objs.get(el["id"])
        if ob is None:
            r["status"] = "missing"
            r["checks"].append("object not found in model")
            results.append(r)
            continue
        if ob.get("archviz_classification") != el.get("classification"):
            r["checks"].append(f"classification tag {ob.get('archviz_classification')} != register {el.get('classification')}")
            r["status"] = "discrepancy"
        if int(ob.get("archviz_revision", -1)) != int(rev):
            r["checks"].append(f"built from revision {ob.get('archviz_revision')} but register is r{rev}")
            r["status"] = "discrepancy"
        try:
            if el["type"] == "opening":
                host = next(e for e in elements if e["id"] == el["geometry"]["host"])
                v, _ = G.opening_cutter(el["geometry"], host, G.level_elevation(reg, host.get("level")))
            else:
                v, _ = G.element_mesh(reg, el)
            (e0, e1), (a0, a1) = G.bbox(v), world_bbox(ob)
            dev = max(max(abs(p - q) for p, q in zip(e0, a0)), max(abs(p - q) for p, q in zip(e1, a1)))
            r["max_bbox_deviation_m"] = round(dev, 4)
            if dev > tol:
                r["status"] = "discrepancy"
                r["checks"].append(f"bounding box deviates {dev:.3f} m (tol {tol})")
            if el["type"] == "wall":
                g = el["geometry"]
                L = math.dist(g["start"], g["end"])
                gross = G.wall_area(g) * g["thickness"]
                cut = sum(o["geometry"]["width"] * o["geometry"]["height"] * g["thickness"]
                          for o in openings_by_host.get(el["id"], []))
                expected = gross - cut
                actual = evaluated_volume(ob)
                r["volume_expected_m3"] = round(expected, 4)
                r["volume_actual_m3"] = round(actual, 4)
                if abs(actual - expected) > max(1e-3, expected * 0.005):
                    r["status"] = "discrepancy"
                    r["checks"].append(f"net volume {actual:.4f} m3 vs expected {expected:.4f} m3 (opening cut failed or overlaps)")
        except (G.RegisterError, KeyError, StopIteration) as exc:
            r["status"] = "unverifiable"
            r["checks"].append(f"{type(exc).__name__}: {exc}")
        if r["status"] == "verified" and el.get("classification") != "CONFIRMED":
            r["status"] = "matches_register_unconfirmed"
        results.append(r)

    extra = sorted(set(objs) - reg_ids)
    summary = {}
    for r in results:
        summary[r["status"]] = summary.get(r["status"], 0) + 1
    report = {"blender": bpy.app.version_string, "register_revision": rev, "tolerance_m": tol,
              "summary": summary, "untracked_tagged_objects": extra, "elements": results}
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "validation_report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)

    lines = [f"# Validation report — revision r{rev}", "",
             f"Tolerance: {tol} m · Blender {bpy.app.version_string}", "",
             "## Automated check: model vs register", ""]
    lines += [f"- **{k}**: {v}" for k, v in sorted(summary.items())]
    if extra:
        lines += ["", f"Tagged objects not in register: {', '.join(extra)}"]
    lines += ["", "| Element | Type | Classification | Result | Notes |", "|---|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r['id']} | {r['type']} | {r['classification']} | {r['status']} | {'; '.join(r['checks'])} |")
    lines += ["", "> This section only proves the model matches the register. Checks of the",
              "> register against the drawings are completed below by review.", "",
              "## Verified elements", "", "## Unverified elements", "",
              "## Geometric discrepancies", "", "## Missing information", "",
              "## Assumptions", "", "## Required corrections", ""]
    with open(os.path.join(args.out, "validation_report.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    print("ARCHVIZ_VALIDATION_SUMMARY " + json.dumps({"summary": summary, "untracked": extra}))


if __name__ == "__main__":
    main()
