"""Structural and geometric sanity check of an ARCHVIZ register (no Blender needed).

Usage: python3 register_check.py archviz/project.json [--json]
Exit code 0 = no errors (warnings allowed), 1 = errors found.
"""
import json
import math
import sys

CLASSES = {"CONFIRMED", "INFERRED", "PENDING", "CONFLICTING"}
TYPES = {"terrain", "slab", "wall", "column", "opening", "roof", "stair", "box"}
REQUIRED_GEOM = {
    "terrain": ["polygon"], "slab": ["polygon", "thickness"],
    "wall": ["start", "end", "thickness", "height"],
    "column": ["center", "height"], "opening": ["host", "offset", "width", "height"],
    "roof": ["origin", "size", "eave_abs"], "stair": ["origin", "width", "run", "rise", "steps"],
    "box": ["origin", "size"],
}


def check(reg):
    errors, warnings = [], []
    E, W = errors.append, warnings.append
    for key in ("project", "documents", "levels", "materials", "elements"):
        if key not in reg:
            E(f"missing top-level key '{key}'")
    docs = {d.get("id") for d in reg.get("documents", [])}
    levels = {lv.get("id") for lv in reg.get("levels", [])}
    mats = {m.get("id") for m in reg.get("materials", [])}
    elements = reg.get("elements", [])
    ids = [e.get("id") for e in elements]
    dup = {i for i in ids if ids.count(i) > 1}
    for i in dup:
        E(f"duplicate element id '{i}'")
    by_id = {e.get("id"): e for e in elements}
    counts = {c: 0 for c in CLASSES}

    for lv in reg.get("levels", []):
        if lv.get("classification") not in CLASSES:
            W(f"level {lv.get('id')}: missing/invalid classification")
    for m in reg.get("materials", []):
        if (m.get("placeholder") or str(m.get("id", "")).startswith("PLACEHOLDER_")) and m.get("classification") == "CONFIRMED":
            E(f"material {m.get('id')}: placeholder cannot be CONFIRMED")

    for e in elements:
        eid, t, g = e.get("id"), e.get("type"), e.get("geometry", {})
        if not eid:
            E("element without id")
            continue
        if t not in TYPES:
            E(f"{eid}: unknown type '{t}'")
            continue
        c = e.get("classification")
        if c not in CLASSES:
            E(f"{eid}: classification must be one of {sorted(CLASSES)}")
        else:
            counts[c] += 1
        for fld, st in (e.get("field_status") or {}).items():
            if st not in CLASSES:
                E(f"{eid}: field_status.{fld} invalid '{st}'")
        if c == "CONFIRMED" and any(v != "CONFIRMED" for v in (e.get("field_status") or {}).values()):
            W(f"{eid}: CONFIRMED overall but some fields are not CONFIRMED")
        for k in REQUIRED_GEOM[t]:
            if k not in g:
                E(f"{eid}: geometry.{k} missing")
        if t == "column" and "size" not in g and "diameter" not in g:
            E(f"{eid}: column needs size or diameter")
        if e.get("level") and e["level"] not in levels:
            E(f"{eid}: unknown level '{e['level']}'")
        if t not in ("opening",) and not e.get("level") and t != "roof":
            W(f"{eid}: no level (elevation 0 assumed)")
        if e.get("material") and e["material"] not in mats:
            E(f"{eid}: unknown material '{e['material']}'")
        for s in e.get("source", []):
            if s not in docs:
                E(f"{eid}: unknown source document '{s}'")
        if not e.get("source") and c == "CONFIRMED":
            W(f"{eid}: CONFIRMED without a source document (architect statement? note it)")
        for k in ("thickness", "height", "width", "run", "rise", "diameter"):
            if k in g and not (isinstance(g[k], (int, float)) and g[k] > 0):
                E(f"{eid}: geometry.{k} must be > 0")
        if "polygon" in g and len(g["polygon"]) < 3:
            E(f"{eid}: polygon needs >= 3 points")
        if t == "wall" and "start" in g and "end" in g and g["start"] == g["end"]:
            E(f"{eid}: wall start == end")
        if t == "opening" and {"host", "offset", "width", "height"} <= g.keys():
            host = by_id.get(g["host"])
            if not host or host.get("type") != "wall":
                E(f"{eid}: host '{g['host']}' is not a wall")
            else:
                hg = host.get("geometry", {})
                try:
                    L = math.dist(hg["start"], hg["end"])
                    if g["offset"] < 0 or g["offset"] + g["width"] > L + 1e-6:
                        E(f"{eid}: opening [{g['offset']}, {g['offset'] + g['width']}] exceeds wall length {L:.3f}")
                    top = max([hg["height"]] + [h for _, h in hg.get("top_profile", [])])
                    if g.get("sill", 0) + g["height"] > top + 1e-6:
                        E(f"{eid}: sill+height {g.get('sill', 0) + g['height']:.3f} exceeds wall height {top}")
                except (KeyError, TypeError):
                    pass
        if t == "roof" and "ridge_abs" not in g and "slope_deg" not in g and g.get("kind", "flat") != "flat":
            E(f"{eid}: pitched roof needs ridge_abs or slope_deg")

    open_issues = [i for i in reg.get("issues", []) if i.get("status", "open") == "open"]
    for i in open_issues:
        for a in i.get("affects", []):
            if a not in by_id:
                W(f"issue {i.get('id')}: affects unknown element '{a}'")
    return {
        "errors": errors, "warnings": warnings,
        "elements": len(elements), "classification_counts": counts,
        "open_issues": len(open_issues),
        "placeholder_materials": sorted(m for m in mats if m and m.startswith("PLACEHOLDER_")),
    }


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    with open(sys.argv[1], encoding="utf-8") as fh:
        try:
            reg = json.load(fh)
        except json.JSONDecodeError as exc:
            print(f"ERROR: invalid JSON: {exc}")
            sys.exit(1)
    r = check(reg)
    if "--json" in sys.argv:
        print(json.dumps(r, indent=2, ensure_ascii=False))
    else:
        print(f"Elements: {r['elements']}  |  " + "  ".join(f"{k}: {v}" for k, v in sorted(r["classification_counts"].items())))
        print(f"Open issues: {r['open_issues']}  |  Placeholder materials: {len(r['placeholder_materials'])}")
        for e in r["errors"]:
            print(f"ERROR: {e}")
        for w in r["warnings"]:
            print(f"WARN:  {w}")
        print("OK" if not r["errors"] else f"FAILED ({len(r['errors'])} errors)")
    sys.exit(1 if r["errors"] else 0)


if __name__ == "__main__":
    main()
