# render_ecopark.py

A Blender script that turns a SketchUp model into rendered images. It runs from the command line on macOS, Windows and Linux.

It imports the exported model, assigns materials based on their names, sets up a sky and a sun, and creates one camera per reference screenshot. Each screenshot is shown as an overlay in its camera, so you can line the view up. A second command then renders every camera.

> The script never moves or reshapes the imported geometry. It only adds materials, lights, cameras and an optional ground plane under the model.

---

## Features

- **Imports** `.fbx`, `.obj`, `.glb`/`.gltf` and `.usd`/`.usdz` files. It also imports `.dae` if your Blender build still includes Collada.
- **Assigns materials by name.** It matches English and Portuguese keywords such as thatch/palha, grass/grama, asphalt/asfalto, wood/madeira, glass/vidro and wall/parede. Existing image textures are kept.
- **Lists unmatched materials** in the console, along with a **material report** showing each material's area, colour and whether it has a texture.
- **`key` mode** renders flat, colour-coded images (one per camera plus a top view of the whole site), so you can see which material is the grass, the roads or the roofs.
- **`MATERIAL_ASSIGN`** maps exact SketchUp material names (e.g. `_auto_4`, `FrontColor`) to a material type.
- **Lighting:** a physical sky plus a sun lamp. You can set the sun's azimuth and elevation.
- **Reference-matched cameras:** each screenshot becomes a semi-transparent camera overlay. The field of view is preset to SketchUp's default 35° (vertical).
- **GPU rendering** where available: Metal on Apple Silicon, then OptiX/CUDA, HIP and oneAPI, with CPU as the fallback.
- **Preview mode** for quick framing checks before the final renders.
- **Blender versions:** written for Blender 4.2+ and 5.x, used with Blender 5.3 on Windows.

---

## Requirements

- [Blender](https://www.blender.org/download/) 4.2 or newer
- A SketchUp model exported as **.fbx** or **.obj**, with units set to **metres**
- Optional: screenshots of the views you want to reproduce

### Exporting from SketchUp

`File → Export → 3D Model →` choose **FBX** (or OBJ). In the export options, set units to metres and tick **Export texture maps**.

---

## Usage

The workflow has three steps:

1. **Setup:** import the model, assign materials, add the sky, sun and cameras, and save a `.blend` file.
2. **Key** (optional): render colour-coded images to identify materials, then map them in `MATERIAL_ASSIGN` and run setup again.
3. **Align the cameras** in the Blender UI. This is the only manual step.
4. **Render** every camera whose name starts with `CAM_`.

See **[WORKFLOW.md](WORKFLOW.md)** for the full step-by-step guide, with a worked example and troubleshooting.

Recommended folder layout:

```
ecopark/
├── render_ecopark.py
├── ecopark.fbx
├── view1.jpg
└── view2.jpg
```

### macOS

```bash
B=/Applications/Blender.app/Contents/MacOS/Blender
cd ~/ecopark

# 1. Setup
$B -b -P render_ecopark.py -- setup --model ecopark.fbx --refs view1.jpg view2.jpg --out render

# 2. Identify materials (optional)
$B -b render/ecopark.blend -P render_ecopark.py -- key

# 4. Render (after aligning cameras)
$B -b render/ecopark.blend -P render_ecopark.py -- render --preview
$B -b render/ecopark.blend -P render_ecopark.py -- render --samples 256
```

### Windows (PowerShell)

```powershell
# Find your Blender executable
Get-ChildItem "C:\Program Files\Blender Foundation" -Recurse -Filter blender.exe

$B = "C:\Program Files\Blender Foundation\Blender 4.2\blender.exe"   # adjust version
cd "$HOME\Documents\ecopark"

# 1. Setup
& $B -b -P render_ecopark.py -- setup --model ecopark.fbx --refs view1.jpg view2.jpg --out render

# 2. Identify materials (optional)
& $B -b render\ecopark.blend -P render_ecopark.py -- key

# 4. Render
& $B -b render\ecopark.blend -P render_ecopark.py -- render --preview
& $B -b render\ecopark.blend -P render_ecopark.py -- render --samples 256
```

In **Command Prompt (cmd)**, drop the `&` and quote the full path to `blender.exe`.

### Linux

```bash
blender -b -P render_ecopark.py -- setup --model ecopark.fbx --refs view1.jpg view2.jpg --out render
blender -b render/ecopark.blend -P render_ecopark.py -- render --samples 256
```

> Keep the standalone `--` before `setup` / `render`. Blender passes everything after it to the script.

### 3. Aligning the cameras

1. Open `render/ecopark.blend` in Blender.
2. Select a camera, for example `CAM_V01_ground`, and press **Numpad 0** to look through it.
3. Press **N**, open the **View** tab and enable **Lock Camera to View**.
4. Orbit, pan and zoom until the model lines up with the screenshot overlay.
5. Repeat for each camera, then **save**.

Renders are written to `render/renders/` as `CAM_<name>_<engine>_<samples>spp_<preview|final>.png`.

---

## Options

### `setup`

| Option | Default | Description |
|---|---|---|
| `--model` | *(required)* | Path to the exported model |
| `--refs` | none | Reference screenshots, one camera each |
| `--out` | *(required)* | Output folder for the `.blend` and the renders |
| `--name` | `ecopark` | Name of the saved `.blend` |
| `--no-ground` | off | Skip the ground plane added under the model |
| `--sun-azimuth` | `225` | Sun direction in degrees (0 = +Y, the model's north) |
| `--sun-elevation` | `35` | Sun height above the horizon, in degrees |

### `key`

| Option | Default | Description |
|---|---|---|
| `--top` | `12` | How many of the largest materials to colour |
| `--out` | `<blend folder>/renders` | Where to save the key images |

### `render`

| Option | Default | Description |
|---|---|---|
| `--engine` | `cycles` | `cycles` (quality) or `eevee` (fast) |
| `--samples` | `256` | Render samples (Cycles; EEVEE is capped at 128) |
| `--preview` | off | Half size, 32 samples, for checking the framing |
| `--scale` | `3.0` | Output size = reference image size × scale |
| `--cameras` | all `CAM_*` | Comma-separated camera names to render |
| `--out` | `<blend folder>/renders` | Where to save the images |
| `--exposure` | `0.0` | Exposure adjustment (e.g. `0.5` if too dark) |
| `--cpu` | off | Force CPU rendering |

---

## Customising materials

Two places at the top of the script control materials.

**`MATERIAL_RULES`** defines the material types and the keywords that select them:

```python
"thatch": (["thatch", "palha", "sape", "roof", "telhado"],
           dict(color=(0.20, 0.11, 0.04), roughness=0.95, bump=0.6, bump_scale=60.0, keep_texture=True)),
```

Available types: `thatch`, `grass`, `asphalt`, `glass`, `wood`, `plaster`, `concrete`, `green_roof`, `metal`, `water`.

**`MATERIAL_ASSIGN`** maps exact material names to a type. Use it when names carry no keyword; it wins over the keywords:

```python
MATERIAL_ASSIGN = {
    "_auto_4": "grass",
    "istockphoto_134098730_612x612": "thatch",
}
```

| Key | Meaning |
|---|---|
| `color` | Base colour (linear RGB, 0–1) |
| `roughness` | 0 = mirror, 1 = fully matte |
| `metallic` | 1 for metals |
| `bump`, `bump_scale` | Strength and scale of a procedural noise bump |
| `transmission`, `ior` | For glass |
| `keep_texture` | Keep an existing SketchUp image texture instead of replacing it with `color` |

Materials that match nothing keep their SketchUp colour, made matte. Run setup again after editing (before aligning cameras).

If SketchUp used a different field of view, change `SKETCHUP_FOV_DEG`.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `ASCII FBX files are not supported` | Re-export FBX with "Export to ASCII file" unticked, or use OBJ |
| `Cannot load image file` / everything grey after OBJ import | Keep `name.obj`, `name.mtl` and the `name/` texture folder together with their original names |
| `This Blender has no Collada (.dae) import` | Export `.fbx` or `.obj` from SketchUp instead |
| `WARNING: model looks huge` | The model was exported in mm or inches. Re-export in metres |
| Console says `rendering on CPU` | Check that your GPU is listed in *Edit → Preferences → System*. Older GPUs may not be supported |
| Images too dark or too bright | Use `--exposure`, or change the sun with `--sun-elevation` |
| Model appears rotated after OBJ import | Re-export with SketchUp's "Swap YZ coordinates" option toggled, or use FBX |

---

## Limitations

- Camera alignment to the screenshots is done by hand. SketchUp scenes are not imported as cameras.
- Materials are matched by name only. Results depend on how materials are named in the SketchUp file.
- These are visualisation renders, not a validated BIM model.
