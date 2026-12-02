# Project Register Schema (`archviz/project.json`)

The register is the single source of truth for geometry, materials, views and
revisions. All Blender geometry is generated from it by
`build-model/scripts/build_from_register.py`. Field names stay in English.

## Coordinate system

- Units: meters. Record the drawings' original unit in `project.units_source`.
- Axes: +X = drawing right (or east), +Y = drawing up (or north), +Z = up.
- Origin: a named, documented point (e.g. "intersection of grid A/1", "site corner
  P1"). Record it in `project.origin_note`.
- `project.north_angle_deg`: angle of true north from +Y, counter-clockwise. Used for
  sun orientation only.
- Z values inside elements are **relative to their `level`** unless the field name
  ends in `_abs`.

## Top-level structure

```json
{
  "schema_version": "1.0",
  "project": {
    "name": "Galpão Logístico Lote 12",
    "type": "industrial",
    "units_source": "cm",
    "origin_note": "Grid A/1, finished floor level of ground floor",
    "north_angle_deg": 0,
    "revision": 0
  },
  "documents": [],
  "levels": [],
  "materials": [],
  "elements": [],
  "views": [],
  "issues": [],
  "revisions": []
}
```

`project.type`: `industrial | residential | commercial | condominium | subdivision |
infrastructure | other`.

## documents

```json
{ "id": "D01", "file": "A-101_planta_terreo.pdf", "kind": "plan",
  "title": "Planta baixa térreo", "scale": "1:100", "sheet": "A-101", "notes": "" }
```

`kind`: `plan | site | section | elevation | detail | spec | reference_image | other`.
Reference images never serve as a geometric source.

## levels

```json
{ "id": "L0", "name": "Térreo", "elevation": 0.0,
  "classification": "CONFIRMED", "source": ["D03"] }
```

`elevation` is absolute (m) relative to the project origin.

## materials

```json
{ "id": "M_CONC_EXPOSED", "name": "Concreto aparente", "kind": "concrete",
  "base_color": [0.62, 0.62, 0.60], "roughness": 0.8, "metallic": 0.0,
  "transmission": 0.0, "classification": "CONFIRMED", "source": ["D07"],
  "placeholder": false }
```

Unspecified materials: `"placeholder": true`, id prefixed `PLACEHOLDER_`, a neutral
color, classification `PENDING`.

## elements

Common fields for every element:

| Field | Type | Notes |
|---|---|---|
| `id` | string | Stable, unique, never reused (e.g. `W-012`). Keep across revisions. |
| `type` | string | One of the types below. |
| `name` | string | Meaningful name, e.g. `Parede externa eixo A`. |
| `level` | string | Level id. |
| `geometry` | object | Type-specific, below. |
| `material` | string | Material id. |
| `source` | string[] | Document ids. |
| `classification` | enum | Overall: CONFIRMED / INFERRED / PENDING / CONFLICTING. |
| `field_status` | object | Optional per-field classification, e.g. `{"height": "INFERRED"}`. |
| `confidence` | enum | `high / medium / low`. |
| `notes` | string | Assumptions, reading method ("scaled from scan, ±5 cm"). |

### Geometry by type

**terrain** — `{"polygon": [[x,y],...], "z": 0.0}`
(optionally `"points_z": [[x,y,z],...]` for documented spot heights).

**slab** — `{"polygon": [[x,y],...], "top": 0.0, "thickness": 0.15}`
(`top` relative to level).

**wall** — `{"start": [x,y], "end": [x,y], "thickness": 0.20, "height": 3.00,
"base_offset": 0.0, "justification": "center"}`
`justification`: `center | left | right` (side relative to the start→end direction).
Optional `"top_profile": [[s, h], ...]` for gable ends, shed walls or stepped tops:
`s` = distance along the wall from `start` (first 0, last = wall length), `h` = height
above the wall base. Example gable end, 20 m wall, ridge at 8 m:
`[[0, 6.0], [10, 8.0], [20, 6.0]]`. `height` is still required (eave/base height).

**column** — `{"center": [x,y], "shape": "rect", "size": [0.30, 0.30],
"height": 3.00, "base_offset": 0.0, "rotation_deg": 0}`
or `"shape": "round", "diameter": 0.40`.

**opening** — `{"host": "W-012", "offset": 1.20, "width": 0.90, "sill": 0.0,
"height": 2.10, "kind": "door"}`
`offset` = distance along the host wall from its `start` point to the near jamb.
`kind`: `door | window | void`. Openings cut their host wall.

**roof** — `{"kind": "gable", "origin": [x,y], "size": [w,d], "eave_abs": 6.0,
"ridge_abs": 8.5, "ridge_axis": "x", "thickness": 0.10, "overhang": 0.5}`
`kind`: `flat | shed | gable`. For `shed`, `ridge_abs` is the high side, at +Y when
`ridge_axis` is `x`. `slope_deg` may be given instead of `ridge_abs`.

**stair** — `{"origin": [x,y], "width": 1.20, "run": 3.60, "rise": 2.88,
"steps": 16, "direction_deg": 90}`

**box** — generic block for equipment, parapets, planters, placeholders:
`{"origin": [x,y], "size": [w,d,h], "base_offset": 0.0, "rotation_deg": 0}`
(`origin` = min corner before rotation; rotation about the origin).

## views

```json
{ "id": "V01", "kind": "aerial", "name": "Aérea sudeste",
  "position": [60, -50, 40], "target": [20, 15, 3], "lens_mm": 35,
  "resolution": [3000, 2000] }
```

`kind`: `aerial | isometric | exterior | interior | entrance | elevation_front |
elevation_side | site`. For orthographic kinds (`isometric`, `elevation_*`) give
`ortho_scale` instead of `lens_mm`. If `views` is empty, the render script creates
default aerial, isometric and front-elevation views from the model bounding box.

## issues

```json
{ "id": "I-004", "kind": "conflict",
  "description": "Pé-direito 3,00 m no corte AA vs 3,20 m na fachada norte",
  "affects": ["W-001", "W-002"], "documents": ["D03", "D05"],
  "status": "open", "resolution": "" }
```

`kind`: `pending | conflict | assumption | discrepancy`.

## revisions

```json
{ "rev": 1, "date": "2026-12-02", "summary": "Janela J-03 alargada para 1,50 m",
  "changed_elements": ["O-003"], "requested_by": "architect",
  "snapshot": "archviz/history/project.rev0.json" }
```
