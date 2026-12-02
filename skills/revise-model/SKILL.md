---
name: revise-model
description: "This skill should be used when the architect requests a change to an existing ARCHVIZ project: \"change the window\", \"move this wall\", \"update the roof height\", \"the architect revised the plan\", \"new revision\", \"alterar\", \"mudar a altura\", \"revisão\", or confirms/corrects a previously INFERRED or PENDING value.\n"
metadata:
  version: "0.1.0"
---

# Revise the Model

Follow `archviz-core` principles. Change only what was asked.

## Procedure

1. **Identify the modification** precisely. If ambiguous (which window? new value
   in which unit?), ask one focused question.
2. **Snapshot**: copy `archviz/project.json` to
   `archviz/history/project.rev<N>.json` and keep the previous `.blend` in
   `archviz/history/` (or keep its `_r<N>` filename in `model/`).
3. **Identify affected elements** by id, including dependents (openings hosted on a
   moved wall, roofs resting on raised walls, slabs at a changed level). List them
   before editing.
4. **Edit the register only** for those elements. Keep ids unchanged. A value the
   architect states becomes CONFIRMED (note "confirmed by architect, <date>").
   Do not touch unrelated elements, materials or views.
5. Increment `project.revision`; append a `revisions` entry with date, summary,
   changed element ids and snapshot path. Close resolved `issues`.
6. **Rebuild** with `build-model` to `<slug>_r<N+1>.blend`.
7. **Revalidate** the affected dimensions and relationships (`validate-model`; at
   minimum `register_check.py` + `validate_model.py`).
8. **Re-render only the affected views** (views where changed elements are visible),
   with the new revision suffix.

## Report

Two to four lines: what changed (old → new values), elements affected, validation
result, renders regenerated. Mention anything that the change made inconsistent
elsewhere (e.g. a new height now conflicts with a section) as a new issue rather
than silently fixing it.
