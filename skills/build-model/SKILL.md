---
name: build-model
description: "This skill should be used when the architect asks to \"build the 3D model\", \"generate the geometry\", \"model it in Blender\", \"create the .blend\", \"gerar o modelo 3D\", \"modelar no Blender\", or after drawing analysis is complete and the register has elements. Generates Blender geometry from archviz/project.json.\n"
metadata:
  version: "0.1.0"
---

# Build the 3D Model from the Register

Follow `archviz-core` principles. Geometry comes only from `archviz/project.json`.

## 1. Pre-flight

- Run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/validate-model/scripts/register_check.py
  archviz/project.json`. Fix structural errors before building.
- If any open issue blocks modeling (see the missing-information rule), ask first.
- Choose the execution path: headless Blender (`which blender`, or the `bpy` module),
  or the live `blender` connector if the architect has Blender open. If neither is
  available, try installing Blender in the workspace; if that fails, deliver the
  register + scripts and state clearly that no model was executed.

## 2. Fill the register, not the scene

Translate the analysis into elements following the construction order:
terrain → footprints/slabs → walls → columns → openings → roofs → stairs → generic
(equipment, external infrastructure) → environment last.

Element geometry types are in `archviz-core/references/register-schema.md`. For
something no type covers, use `box` as a labeled placeholder and note it, or extend
the script — never sculpt untracked geometry by hand.

## 3. Build

```bash
blender -b -P ${CLAUDE_PLUGIN_ROOT}/skills/build-model/scripts/build_from_register.py -- \
  --register archviz/project.json --out archviz/model/<slug>_r<N>.blend
```

(or `python3 build_from_register.py -- ...` with the `bpy` module). The script:
- creates the collections and names from `blender-conventions.md`;
- sets scene units to metric/meters;
- tags each object with `archviz_id`, classification, source and revision;
- cuts openings as unapplied Boolean modifiers;
- renders placeholder materials flat grey-violet so they read as provisional;
- prints a JSON summary (built / skipped elements with reasons).

Treat any skipped element as a bug or a register error: fix and rebuild.

## 4. After building

- Render a quick check view (Workbench or low-sample EEVEE) from the default aerial
  and look at it to catch gross errors (inverted walls, roof at the wrong height).
- Proceed to `validate-model` before any presentation renders.
- Report: file produced, element counts, how many are INFERRED/PENDING, and that this
  is an **editable geometric model**, not a validated BIM model.
