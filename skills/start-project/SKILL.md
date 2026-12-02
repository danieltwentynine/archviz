---
name: start-project
description: "This skill should be used when an architect starts a new ARCHVIZ project or says \"new archviz project\", \"start a 3D model of my project\", \"I have plans to model\", \"novo projeto\", \"quero modelar esse projeto\", \"start archviz\", or uploads architectural drawings with no existing archviz/project.json.\n"
metadata:
  version: "0.1.0"
---

# Start an ARCHVIZ Project

Load the `archviz-core` skill principles first if they are not already in context.

## 1. Ask the project type (one question)

Ask: "What type of architectural project are we working with?" (in the architect's
language), offering: Industrial / factory / warehouse · Residential · Commercial /
institutional · Condominium / buildings · Land subdivision / urban planning ·
Infrastructure / civil engineering · Other. Use AskUserQuestion when available.
Skip if the architect already said it.

## 2. Request the available documentation

Ask for whatever exists now — do not require a complete set. Accept PDF, PNG, JPG,
scans, screenshots, CAD exports, plans, sections, elevations, site plans,
specifications and reference images. Mention that more can be added later.

If files are already attached, skip the request and continue.

## 3. Set up the project folder

Choose the working location:
- If the architect's computer folder is connected, create the structure there
  (alongside their drawings).
- Otherwise use the workspace and deliver files back.

Create the layout from `archviz-core/references/blender-conventions.md`. Copy
drawings into `drawings/` untouched.

## 4. Initialize the register

Create `archviz/project.json` following
`archviz-core/references/register-schema.md` with:
- `project` block (name from the title block if legible, else ask once; type from step 1;
  `revision: 0`).
- One `documents` entry per file received (kind, scale and sheet when legible; mark
  anything unread as `"notes": "not yet analyzed"`).
- Empty `levels`, `materials`, `elements`, `views`, `issues`, `revisions`.

Run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/validate-model/scripts/register_check.py
archviz/project.json` to confirm the file is well formed.

## 5. Hand off

State in two or three lines what was received and what is missing that matters for
this project type (e.g. for industrial: sections with eave/ridge heights, structural
grid). Then proceed directly to `analyze-drawings` unless the architect wants to
pause.
