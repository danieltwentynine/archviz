---
name: render-views
description: "This skill should be used when the architect asks to \"render\", \"make the visualizations\", \"aerial view\", \"exterior perspective\", \"interior perspective\", \"isometric\", \"elevation render\", \"export the model\", \"export GLB/OBJ/STL\", \"renderizar\", \"gerar as imagens\", \"vista aérea\", \"perspectiva\". Applies materials, sets cameras and lighting, renders views and exports model files.\n"
metadata:
  version: "0.1.0"
---

# Materials, Rendering and Export

Follow `archviz-core` principles. Rendering must preserve the approved geometry —
never move, hide or reshape project elements for a better picture.

## 1. Preconditions

- The model was built from the current register revision and validated
  (`validate-model`). If not, say so and validate first, or label renders
  "unvalidated preview".
- Materials: use register materials. Ask about unspecified finishes that affect
  appearance significantly; otherwise keep `PLACEHOLDER_` materials and say so in
  the caption. Never pick finishes that change the design.

## 2. Views

Add requested views to `views` in the register (kinds: aerial, isometric, exterior,
interior, entrance, elevation_front, elevation_side, site). Every view renders the
same built model. With no views defined, the script creates default aerial,
isometric and front elevation from the bounding box.

## 3. Render

```bash
blender -b archviz/model/<file>.blend -P ${CLAUDE_PLUGIN_ROOT}/skills/render-views/scripts/render_views.py -- \
  --register archviz/project.json --out archviz/renders --engine cycles --samples 128
```

Options: `--engine cycles|eevee|workbench`, `--samples N`, `--views V01,V03`,
`--res 3000x2000` (overrides views). Sun direction uses `project.north_angle_deg`
plus `--sun-azimuth`/`--sun-elevation` (degrees). Start with a low-sample preview,
look at it, then render finals.

Environment context (vegetation, vehicles, people, street furniture, neighbors) goes
in `09_Environment` only and must not obstruct key architectural elements.

## 4. Export

```bash
blender -b archviz/model/<file>.blend -P ${CLAUDE_PLUGIN_ROOT}/skills/render-views/scripts/export_model.py -- \
  --out archviz/model --formats blend,glb,obj,stl
```

IFC: only with a real BIM workflow (e.g. Bonsai/BlenderBIM installed and elements
authored as IFC entities). Otherwise state IFC is not available rather than
producing a pseudo-IFC.

## 5. Deliver

Send the renders and files. For each image, caption: view, revision, engine, and
whether placeholders or unvalidated elements are visible. Always state which
deliverable level each file is: rendered image / editable geometric model /
validated BIM model. AI-generated imagery, if requested, is labeled
"exploratory — not geometrically authoritative".
