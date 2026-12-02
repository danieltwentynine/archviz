# Blender Conventions

## Project folder layout

```
<project>/
|-- drawings/                 # architect's originals (never modified)
|-- archviz/
|   |-- project.json          # register: source of truth
|   |-- history/              # project.revN.json snapshots, previous .blend files
|   |-- reports/              # interpretation, dimensions, validation, materials
|   |-- model/                # <name>_rN.blend, .glb, .obj, .stl
|   `-- renders/              # <view-id>_<name>_rN.png
```

## Scene organization

Collections created by `build_from_register.py`, in construction order:

`01_Terrain`, `02_Slabs`, `03_Walls`, `04_Columns`, `05_Openings` (hidden cutters),
`06_Roofs`, `07_Stairs`, `08_Generic`, `09_Environment`, `10_Cameras_Lights`.

- Object name = `<element id>_<name>` (e.g. `W-012_Parede_eixo_A`).
- Every generated object carries custom properties: `archviz_id`, `archviz_type`,
  `archviz_classification`, `archviz_source`, `archviz_revision`.
- Material names = register material ids. Placeholder materials start with
  `PLACEHOLDER_` and render in a flat neutral color so they are visibly provisional.
- Openings are Boolean DIFFERENCE modifiers on the host wall, left unapplied so the
  model stays editable. Exporters apply modifiers on export.
- Environment objects (trees, cars, people) go only in `09_Environment` and must not
  carry an `archviz_id` (they are not project elements).

## Running headless

```bash
blender -b -P build_from_register.py -- --register archviz/project.json --out archviz/model/proj_r0.blend
blender -b archviz/model/proj_r0.blend -P validate_model.py -- --register archviz/project.json --out archviz/reports
blender -b archviz/model/proj_r0.blend -P render_views.py -- --register archviz/project.json --out archviz/renders --engine cycles --samples 128
blender -b archviz/model/proj_r0.blend -P export_model.py -- --out archviz/model --formats glb,obj
```

The scripts also run with the `bpy` Python module (`pip install bpy`, matching the
Python version it supports) via `python script.py -- <args>`.

## Live Blender (MCP)

When the `blender` connector is available and Blender is open with the
"Blender MCP" addon connected:

- Inspect the scene (object list, viewport screenshot) to confirm the state.
- Run the same scripts by executing their contents in Blender, passing arguments by
  setting `sys.argv` first. Do not hand-edit geometry through ad-hoc commands; update
  the register and rebuild, so the register stays the source of truth.
- Save the .blend to `archviz/model/` with the revision suffix.

## Version notes

Scripts target Blender 4.2+ and handle engine names that changed between versions
(`BLENDER_EEVEE`, `BLENDER_EEVEE_NEXT`). If an API call fails on the installed
version, report the version (`bpy.app.version_string`) and the error instead of
silently degrading geometry.
