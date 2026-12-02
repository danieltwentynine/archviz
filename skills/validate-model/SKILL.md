---
name: validate-model
description: "This skill should be used when the architect asks to \"validate the model\", \"check the model against the drawings\", \"run a validation report\", \"verify dimensions\", \"validar o modelo\", \"conferir com o projeto\", and always before final renders. Compares the Blender model with the register and source documents.\n"
metadata:
  version: "0.1.0"
---

# Validate the Model

Follow `archviz-core` principles. Never claim technical approval the evidence does
not support.

## 1. Register check (no Blender needed)

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/validate-model/scripts/register_check.py archviz/project.json
```

Checks schema, unique ids, references (levels, materials, hosts, documents),
geometric sanity (positive sizes, openings inside walls, sill+height within wall
height, closed polygons) and counts classifications.

## 2. Model vs register

```bash
blender -b archviz/model/<file>.blend -P ${CLAUDE_PLUGIN_ROOT}/skills/validate-model/scripts/validate_model.py -- \
  --register archviz/project.json --out archviz/reports --tol 0.01
```

Compares each element's built bounding dimensions and position with the register
(tolerance in meters, default 1 cm), reports missing or extra tagged objects, and
writes `validation_report.json` + `validation_report.md`.

## 3. Model vs documents (judgment)

The scripts prove the model matches the register; they cannot prove the register
matches the drawings. Re-check against the drawings by hand:
overall dimensions, building positions, footprint, wall thicknesses, heights,
structural positions, openings, roof geometry, ground levels, external circulation.
Render orthographic plan/elevation views from the model and compare them visually
with the source sheets at the same scale when useful.

## 4. Validation report

Complete `archviz/reports/validation_report.md` with sections:
**Verified elements** · **Unverified elements** · **Geometric discrepancies** ·
**Missing information** · **Assumptions** · **Required corrections**.

State the validation level reached: e.g. "Model matches register within 1 cm;
register matches drawings for all CONFIRMED items; 7 INFERRED items unverified."
Do not call the model "approved" or "BIM-validated".
