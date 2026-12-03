# SketchUp → Blender rendering workflow

A step-by-step guide for turning a SketchUp model into rendered images with `render_ecopark.py`. It follows the steps of a real project, an eco-park site of about 1 km² with thatched huts and green-roofed round buildings, and includes every problem we hit along the way and how we fixed it.

```
SketchUp ──export──▶ OBJ/FBX ──setup──▶ .blend ──key──▶ identify materials
                                          │                    │
                                          │◀── MATERIAL_ASSIGN ┘
                                          ▼
                              preview ──▶ align cameras ──▶ final render
```

---

## 0. What you need

- **Blender** 4.2 or newer. This workflow ran on Blender 5.3 on Windows.
- **SketchUp**, with the model open.
- **Reference screenshots** of the views you want, taken from SketchUp. Each one becomes a camera.
- `render_ecopark.py`.

Put everything in one folder:

```
ecopark/
├── render_ecopark.py
├── ecopark.obj        ← exported model
├── ecopark.mtl        ← created with the OBJ (materials)
├── 3d/                ← created with the OBJ (textures) — name must match the .mtl
├── 1.jpeg             ← reference screenshot, view 1
└── 3d.jpeg            ← reference screenshot, view 2
```

---

## 1. Export from SketchUp

`File → Export → 3D Model`, then choose one of these formats.

**OBJ (recommended)**
- SketchUp writes **three things**: `name.obj`, `name.mtl` and a `name/` texture folder. **Keep all three together and don't rename them.** The `.obj` and `.mtl` refer to each other, and to the texture folder, by their original names.

**FBX**
- In **Options**, **untick "Export to ASCII file"**. Blender only imports binary FBX.
- Tick **Export texture maps**.

For either format, set units to **metres**.

> **What we hit:** the OBJ was renamed after export, so Blender looked for `3d.mtl` and a `3d/` folder that weren't there. Every material came in plain grey and no textures loaded. **Fix:** keep the original names, or rename the texture folder back to the name the `.mtl` uses. To check which names the files expect:
> ```powershell
> Select-String -Path ecopark.obj -Pattern "^mtllib" | Select-Object -First 1
> Select-String -Path ecopark.mtl -Pattern "map_Kd" | Select-Object -First 3
> ```

---

## 2. Find Blender on the command line

**Windows (PowerShell)**
```powershell
$B = (Get-ChildItem "C:\Program Files\Blender Foundation", "C:\Program Files (x86)\Steam\steamapps\common\Blender", "$env:LOCALAPPDATA\Programs" -Recurse -Filter blender.exe -ErrorAction SilentlyContinue | Select-Object -First 1).FullName
$B   # should print a path
cd "$HOME\Documents\ecopark"
```
If it prints nothing, open Blender → **Scripting** tab → Python console → `bpy.app.binary_path` gives the exact path. Then `$B = "<that path>"`.

`$B` only exists in the PowerShell window where you set it. Set it again in every new window.

**macOS**
```bash
B=/Applications/Blender.app/Contents/MacOS/Blender
cd ~/ecopark
```

In the commands below, Windows uses `& $B ...` and macOS uses `$B ...`.

---

## 3. Setup: import, materials, sky, cameras

```powershell
& $B -b -P render_ecopark.py -- setup --model ecopark.obj --refs 1.jpeg 3d.jpeg --out render
```

This step:
- imports the model into the `01_Model` collection, without changing the geometry
- prints the **model size**. Check that it makes sense: ours was about 990 × 840 × 43 m. A huge number means the export was in mm or inches.
- applies the material rules and lists the `UNMATCHED` materials
- prints a **MATERIAL REPORT** with every material's area, colour and whether it has a texture
- adds a physical sky, a sun lamp and a ground plane under the model (`09_Environment`)
- creates one camera per screenshot (`08_Cameras`), with the screenshot as an overlay
- saves `render/ecopark.blend`

> **What we hit:**
> - **`Cannot read '...\1.jpg'`.** Windows hides file extensions, and the files were actually `1.jpeg`. Run `dir *.jpg, *.jpeg, *.png` to see the real names. The script now warns about a missing screenshot and continues, instead of stopping.
> - **`DeprecationWarning: use_nodes`.** Harmless. It's now silenced in the script.

---

## 4. Identify materials with the `key` mode

SketchUp material names often say nothing about what they are: `_auto_4`, `FrontColor`, `D07_Ochre_Flame`, `istockphoto_134098730_612x612`. Instead of guessing, render a colour key:

```powershell
& $B -b render\ecopark.blend -P render_ecopark.py -- key
```

This renders flat images where each of the 12 largest materials gets a loud colour (red, blue, yellow…) and everything else is dark grey. You get one image per camera plus a **straight-down view of the whole site** (`KEY_KEY_top.png`). The console prints the legend:

```
MATERIAL KEY (colour = material, largest first; everything else dark grey):
   RED       1,020,027.2 m2  FrontColor
   BLUE        836,543.8 m2  _auto_5
   YELLOW      613,322.1 m2  _auto_4
   ...
```

The key images are meant to look garish. They don't change the `.blend`.

**Blotchy patterns** in the key images, two colours mixed in patches, mean two surfaces overlap in the same place. In our model, the site-plan zones were drawn directly on the terrain. The fix is to give both surfaces the **same** material, so the overlap doesn't show.

---

## 5. Map the materials

Edit `MATERIAL_ASSIGN` near the top of the script. Exact material names win over the keyword rules:

```python
MATERIAL_ASSIGN = {
    "_auto_4": "grass",          # main terrain            (yellow in key)
    "_auto_5": "grass",          # zones overlapping it    (blue)  -> must match _auto_4
    "_auto_7": "grass",
    "FrontColor": "grass",       # unpainted faces, shown green in the SketchUp style
    "D07_Ochre_Flame": "asphalt",  # winding paths         (purple)
    "_auto_1": "asphalt",        # outer roads             (brown)
    "istockphoto_134098730_612x612": "thatch",  # hut roofs (navy) — texture kept
    "F01_Seafoam_Drift": "green_roof",          # flat roofs (pink)
    "Brick_05_1K": "plaster",    # walls                   (orange) — texture kept
    "M03_Pewter_Shine": "concrete",  # hut bases           (lime)
    "_auto_2": "water",          # ponds                   (cyan)
}
```

Available types (`MATERIAL_RULES`): `thatch`, `grass`, `asphalt`, `glass`, `wood`, `plaster`, `concrete`, `green_roof`, `metal`, `water`. Change their colour, roughness or bump there, or add new ones.

Materials with `keep_texture=True` keep the SketchUp image texture and only get roughness and bump added.

Then **run setup again** so the mapping is applied. Setup rebuilds the `.blend`, so do this **before** aligning the cameras.

---

## 6. Preview render

```powershell
& $B -b render\ecopark.blend -P render_ecopark.py -- render --preview
```

Half size, 32 samples, fast. Check the colours and lighting here, not the framing; the cameras aren't aligned yet. Images go to `render/renders/`.

Adjustments, if needed:
- `--exposure -0.3` or `0.5` (render step) for darker or brighter
- `--sun-azimuth` and `--sun-elevation` (setup step) to move the sun

---

## 7. Align the cameras (in the Blender UI)

1. Open `render/ecopark.blend` in Blender.
2. In the **Outliner**, expand `08_Cameras` and click a camera.
3. Hover over the 3D view and press **Ctrl + Numpad 0**, or use *View → Cameras → Set Active Object as Camera*. The screenshot appears as an overlay.
4. Press **N** → **View** tab → **View Lock** → tick **Camera to View**.
5. Navigate until the model matches the overlay:

   | Action | Mouse | No middle button |
   |---|---|---|
   | Orbit | middle-drag | drag the axis ball, top-right of the view |
   | Pan | Shift + middle-drag | drag the ✋ icon |
   | Zoom | scroll | drag the 🔍 icon |

   Match the horizon height first, then one building, then the rest. Overlay opacity: Camera properties → **Background Images** → Opacity.
6. **Untick Camera to View**, repeat for the next camera, then **Ctrl + S**.

The cameras use SketchUp's default 35° field of view. If the SketchUp model used a different one, change `SKETCHUP_FOV_DEG` before setup.

> **Don't run `setup` after this point.** It recreates the cameras.

---

## 8. Final render

```powershell
& $B -b render\ecopark.blend -P render_ecopark.py -- render --samples 256
```

- Output size is the screenshot size × 3 (`--scale`).
- It uses the GPU when one is available. If the console says `rendering on CPU`, check *Edit → Preferences → System*.
- `--cameras CAM_V01` renders a single view.
- `--engine eevee` is much faster but lower quality.

---

## Troubleshooting (all from this project)

| Message / symptom | Cause | Fix |
|---|---|---|
| `& : O termo '...blender.exe' não é reconhecido` / `is not recognized` | Wrong Blender path | Step 2 |
| `ASCII FBX files are not supported` | FBX exported as text | Untick "Export to ASCII file", or use OBJ |
| `cannot read from MTL file` | `.mtl` missing or renamed | Keep the `.obj` and `.mtl` together with their original names |
| `Cannot load image file: '3d/...'` | Texture folder renamed | Rename it back to what the `.mtl` expects |
| `Cannot read '...\1.jpg'` | Wrong screenshot name or extension | `dir *.jpg, *.jpeg, *.png` |
| `invalid choice: 'key'` | Old copy of the script | Replace it. Check with `Select-String -Path render_ecopark.py -Pattern "def do_key"`; browsers may save `render_ecopark (1).py` |
| Everything grey | `.mtl` not loaded | See above |
| Blotchy two-tone ground | Overlapping coplanar surfaces | Map both materials to the same type |
| Cameras reset | `setup` was run after aligning | Re-align; only run `render` after alignment |
| Hazy, low contrast | Lighting balance | `--exposure`, sun elevation |

---

## Deliverable level

These are **rendered images** made from the architect's model. Geometry is untouched, and materials are assigned by name and checked visually. They are not a validated BIM model. Anything not confirmed by the architect, such as the ponds identified from colour, should be checked with her before the images are presented.
