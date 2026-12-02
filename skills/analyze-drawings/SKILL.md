---
name: analyze-drawings
description: "This skill should be used when the architect asks to \"analyze the drawings\", \"read the plans\", \"interpret this floor plan / section / elevation\", \"extract the dimensions\", \"what's missing\", \"check for inconsistencies\", \"analisar as plantas\", \"levantar as cotas\", or after start-project when drawings are available. Produces the interpretation report, dimensions register and populates archviz/project.json.\n"
metadata:
  version: "0.1.0"
---

# Analyze Architectural Drawings

Follow `archviz-core` principles. Read every available drawing before modeling.

## 1. Read each document

- PDFs: extract text/vector content where possible (dimension strings, level marks,
  title blocks); rasterize pages at ≥200 dpi and view them for graphical content.
  For vector PDFs exported from CAD, try extracting line geometry (e.g. PyMuPDF
  `page.get_drawings()`) — it can give exact coordinates once a scale reference is
  established.
- Images/scans: view at full resolution; zoom into dimension strings and title blocks
  by cropping. Note skew or distortion.
- Record per document: kind, scale, units, sheet, legibility.

## 2. Technical analysis sequence

1. Determine drawing units (title block, dimension magnitudes, "cotas em cm").
2. List explicit dimensions (these are the primary geometric reference).
3. Determine scale (stated scale, or calibrate from ≥2 known dimensions; report the
   residual error between them).
4. Fix the coordinate origin and axes; record them in the register.
5. Identify the footprint and structural grid.
6. Identify levels, floor-to-floor and floor-to-ceiling heights, roof heights/slopes.
7. Cross-check plans ↔ sections ↔ elevations (heights, opening positions, roof).
8. Record inconsistencies as `CONFLICTING` with both values and their documents.
9. Record missing information as `PENDING`.

Never estimate visually when a dimension is available. When a value had to be scaled
from the drawing, mark it INFERRED and note the method and expected tolerance.

## 3. What to extract

- **Site/plans**: boundaries, footprints, dimensions, walls (axis, thickness),
  structure (columns, grids), access, circulation, parking, external areas,
  landscaping, levels and topography.
- **Sections/elevations**: wall, ceiling, roof and structural heights; slopes;
  openings (sill, head); ground levels and terrain differences.
- **Materials**: concrete, steel, wood, glass, masonry, flooring, roofing, paint,
  cladding, textures — only from legends, notes, specs or the architect.
- **Reference images**: appearance intent only; never geometry.

## 4. Write results

Update `archviz/project.json`: documents, levels, materials (placeholders where
unspecified), elements with ids, sources, classification, confidence and notes, and
issues. Run `register_check.py` after writing.

Write to `archviz/reports/`:
- `interpretation_report.md` — what was read from each drawing, origin/axes/scale
  decisions, reading limitations (distortion, illegible areas).
- `dimensions_register.md` — table: element · dimension · value (m) · source · status.
- `pending_and_conflicts.md` — every PENDING / CONFLICTING / assumption item.

## 5. Report to the architect

Give a short summary: counts per classification, the conflicts (with both values),
and only the questions whose answers **block** accurate modeling. Group questions by
topic, max ~5 at once. For non-blocking gaps, say a provisional representation will
be used. Then offer to proceed to `build-model`.
