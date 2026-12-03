# ARCHVIZ — Architectural Intelligence & 3D Visualization
 
Turns 2D architectural drawings (PDF, images, scans, CAD exports) into faithful,
editable Blender models and renders. The guiding rule: reproduce the architect's
project, never redesign it. Every value is classified as CONFIRMED, INFERRED,
PENDING or CONFLICTING.
 
## Skills
 
| Skill | What it does |
|---|---|
| `archviz-core` | Always-on principles: fidelity first, classification, missing-info rule, deliverable levels |
| `start-project` | Asks the project type, collects documents, sets up the folder and register |
| `analyze-drawings` | Reads drawings, extracts dimensions/levels/materials, flags conflicts, writes the interpretation and dimensions reports |
| `build-model` | Generates Blender geometry from the register (headless or live) |
| `validate-model` | Register sanity check + model-vs-register check (bounding boxes, wall net volumes, revision tags) and the validation report |
| `render-views` | Materials, cameras, sun/world, Cycles/EEVEE/Workbench renders; GLB/OBJ/STL export |
| `revise-model` | Change requests: snapshot, edit only affected elements, rebuild, revalidate, re-render affected views |
 
## Source of truth
 
`archviz/project.json` in each project folder (schema in
`skills/archviz-core/references/register-schema.md`, sample in
`skills/archviz-core/examples/sample-project.json`). Geometry is always regenerated
from it, so every camera view comes from the same model.
 
Supported element types: terrain, slab, wall (with optional gable/shed top
profile), column (rect/round), opening (boolean cut in its host wall), roof
(flat/shed/gable), stair, generic box.
 
## Blender
 
- **Headless (default):** needs Blender 4.2+ (`blender -b -P ...`) or the `bpy`
  Python module. Scripts were tested with bpy 5.3.0.
- **Live (optional):** the plugin includes the `blender` MCP server
  (`uvx mcp-for-blender`, third-party, by ahujasid). It requires `uv` installed and
  the Blender MCP addon enabled in an open Blender. Telemetry is disabled through
  `DISABLE_TELEMETRY=true`. If you don't use live mode, the connector simply stays
  idle.
## Limits
 
- IFC export is not produced without a real BIM workflow (e.g. Bonsai).
- The automated validator proves the model matches the register; checking the
  register against the drawings remains a review step, reported as such.
- Drawing reading from scans is approximate; such values are marked INFERRED with
  their tolerance.
 
