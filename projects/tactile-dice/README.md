# Tactile Dice

Parametric CAD for a family of tactile d6 designs intended for simple FDM printing and kid-friendly handling.

## Start here

After [workspace setup](../../README.md#getting-started), run this from the repository root.

```sh
uv run cad
```

Choose Tactile Dice from the project menu. The command is identical on Windows,
macOS and Linux.

Choose Design in 3D, Make print files, Create prototype batch, Review physical roll results or Print The Little Dice Workshop (PDF).
Use B to return to project selection or Q to quit.

### Design in 3D

[Start the OCP viewer in VS Code](../../README.md#live-cad-preview-in-vs-code)
on port 3939. Stop any Preview Blueprint Changes watcher first so it won't replace your view.
Run **Tasks → Run Task → CAD: Open Designer**, select Tactile Dice and Design in 3D, or run `uv run cad design tactile-dice`.

- **Illustrated** uses copper edges, plum corners, blue frames, gold texture and teal numbers on ivory.
  The detail you edit stands out while other decorations fade. Finishing the guided builder
  restores the full palette. A pinned reference keeps its normal colours.
- Press **V** in a step or in **Design your die**. Choose **Natural** for ivory with teal
  numbers, **Single colour** for plain ivory, or **Illustrated** to see all the details again.
  Switching views keeps your camera and design. Workshop PDFs use the full palette in every mode.
- Numbered choices echo their name, including when you pick a number on another page.
- The Numbers menu uses the same numbers across pages and designs. Enter any
  style number directly, use **N** or **P** to browse, or type `/whale` to search.
  A search filters the list without changing the available numbers.
- Change any characteristic directly; **Surprise me** inside its menu randomizes that
  characteristic. Top-level **Surprise me** generates a fresh compatible design.
- **New design** guides you through a Classic die one setting at a time.
  Press **Enter** to keep the current setting or **B** for the previous step.
  **G** lists the steps and current settings. Jump by number (**G2**) or name
  (**G shape**), including from Design your die.
  Steps 9 and 10 control texture placement and depth when a texture is selected.
  Revisiting a step keeps your other choices. If a choice needs another change,
  the builder explains why and shows **Current** and **Next**. Press **B** to
  decline and try another option. **Finish now** saves the design as shown.
  From Design your die, **B** revisits the last completed step until you change
  designs or edit a setting directly.
  The viewer shows a proposed combination before you confirm a linked change.
  A failed build leaves the last working die in place. Try the same choice again
  or press **B** to choose something else at that step.
  The builder saves one unfinished die and its step in `~/.tactile-dice/history.draft.json`.
  Use **Resume unfinished design** at startup or in History after quitting mid-build.
  If a History save fails, you can retry or keep working. The designer uses
  the unfinished slot for recovery when available and asks before replacing
  another draft. **Save to History** saves an open die again after removal.
  If the viewer loses its connection during a change, check the settings
  shown in the terminal and press **V** to refresh the preview.
  Completed designs stay in history. Intermediate previews do not.
  Later sessions offer **New design** and the saved designs, with **Last viewed** marked.
  **History** stores distinct designs in discovery order in `~/.tactile-dice/history.json`.
  **Remove a design** and **Clear history** ask before deleting saved entries.
  Your unfinished die, open preview and exported files stay intact. Design numbers
  follow the remaining entries in order.
  Previous and Next revisit discoveries. A previous favorite is imported once.
  Close an existing design session before opening another, so discoveries cannot
  overwrite each other.
- **Set reference** keeps a design beside the current die. Replace, restore or clear
  it at any time. Only the current die is exported.
- **Export print files** creates canonical STL/STEP and a separate print-ready STL
  with a removable rail. Preview colors and comparison positions do not enter these files.
- Numbered options and displayed letter shortcuts work in the terminal. Large menus
  support `/search`, N/P for pages, and B for Back.

Sizes are 16 mm (standard/default), 20 mm (large) and 24 mm (extra large).
Chinese numerals, bamboo (bird on one), ringed circles and Ace markings supplement
the pip motifs. Small bamboo marks simplify their joints at 16 mm. Test printed
samples for tactile clarity, especially detailed designs. Restart after source changes.

### Make print files

Pick one of six starting designs or choose **Build your own** to select each detail.

- **Shape** — Classic, Mochi, Extra round, Beveled, Pillow, Pebble, or Barrel.
- **Edges** — Smooth edges, Channels, Wide Channels, Scallops, Ribs, Soft Ridges, or one of the eleven patterned edges below.
- **Corners** — Smooth corners, Pockets, Buttons or one of the nine sculpted tips below.
- **Faces** — Smooth faces, Nested Steps, Recessed Frame, Cushioned Panel, Contour Frame or Beveled Panel. On Classic and Beveled, use `--face frame`, `cushioned`, `contour` or `beveled` with plain, scalloped or ribbed edges. The panel centers remain flat for the marks. The cushioned profile rounds the transition, while the bevel uses an angular slope.
- **Texture** — leave the surface smooth or choose one of 39 patterns. Enter its number from any page, or search with a slash and a word such as `/knit`. The same numbers work when you come back to change the texture.
- **Texture placement** — Whole face fills the usable flat area and leaves space around the number markings. Around the edges adds four narrow decorative bands. Previously saved bands keep their original appearance.
- **Texture depth** — Light, Medium or Deep. This changes surface depth independently of number depth.

| Look for | Patterns |
|---|---|
| Original textures | Satin, Ripples, Woven, Grain, Fluted, Hammered, Linen, Wood grain, Pebbled leather, Honeycomb, Knurled, Stippled |
| Cloth | Herringbone, Knit, Twill, Burlap, Basket weave, Quilted, Corduroy |
| Nature | Bark, Leaf veins, Scales, Sandstone, Cracked earth, Seeds |
| Craft | Chiseled, Brushed, Crosshatched, Mosaic, Tooled leather, Parquet, Cells, Tiles |
| Sky and sea | Topographic, Waves, Constellations, Clouds, Raindrops, Sunbursts |

Try **Topographic** with Dots to trace rings around the numbers. **Knit** leaves whole V stitches wherever they fit. **Quilted** outlines little diamonds, while **Scales** uses rows of curved grooves. These are recessed patterns. The narrow **Around the edges** version uses smaller, simpler shapes. Use **Print The Little Dice Workshop → Pick and choose → Texture** for a face-on comparison.

New designs start untextured. In Design in 3D, pick size and shape first, then numbers and number depth. Choose a texture to reveal texture placement and depth. Textures start at Whole face and Medium. Both coverage options work on all seven bases with smooth edges. Where available, scallops and ribs also work. Channels and other face frames need the same space. Nested Steps remain available on Classic and Beveled. On Nested Steps the full pattern stays inside the inner panel.

The designer leaves a smooth outer land and omits pattern elements near markings. On a small, crowded face this can leave just a few elements. Try a larger size for more detail. These are engraved interpretations of materials. Full-face Wood grain bends around an off-center whorl. Woven leaves broad ribbons between paired grooves, while Linen uses finer thread pairs. Pebbled leather leaves rounded islands at the original surface. Knurled crosses diagonal channels to form raised diamonds. Narrow borders use simplified motifs.

Crowded faces try alternative pattern positions before reducing cell size. When a pattern cannot fit safely, the 3D designer offers Around the edges. Press **B** to keep editing without switching. For example, some Mahjong characters on a 16 mm Nested Steps die need more room. Scripted exports report the affected face without changing the design. Full-face depth targets are 0.14, 0.22 and 0.30 mm. The six original border patterns retain their original middle depth and leave at least 0.06 mm between settings. These are geometric differences. Their feel depends on the print.

Pillow and Pebble have domed faces. Barrel curves in one direction per face. Mochi and Extra round have flat centers and rounded shoulders. The engraving follows these surfaces while leaving the transitions between faces smooth. On domed faces the pattern also leaves space at the center for contact with the table. Number markings can still occupy that center.

For a first sample, try `uv run cad design tactile-dice --base pillow --texture wood-grain --numbers leaves --size 16`. Use **Set reference** and change the texture to None to compare.

**Physical sample check**

1. Print the smooth and textured versions with the same material, layer height and supplied 1–2 edge orientation. Inspect the slicer preview for missing grooves near the rail. Check the shoulder after removing it.
2. Without looking, distinguish the one, five and six by touch. Record mistaken counts separately from difficulty feeling the background. Compare the five and six under side lighting as well.
3. Set each face down in turn. Record rocking, persistent edge or corner rests and damage at the rail. The CAD tilt screen does not establish roll fairness.
4. If the pattern overwhelms the marks, compare texture depths with `uv run cad batch tactile-dice --base pillow --numbers leaves --texture wood-grain --size 16 --vary strength`. If detail disappears, try 20 mm. Record the size, texture, depth setting, material, nozzle and layer height with the observations.

- **Numbers** — Dots, Paws, and other recessed motifs from the list below.
- **Size** — 16, 20 or 24 mm.
- **Number depth** — Shallow, Medium, or Deep.

The CAD-facing dimensions behind those choices stay internal. For example, users choose **Channels**, not a groove width in millimeters. In the 3D designer, choosing Pockets on a rounded base such as Mochi shows why it needs a different shape. Review the proposed changes and confirm them together, or press **B** to keep your current shape. The print-only builder lists compatible treatments for the shape you chose.

You can use any numbers and number depth with your chosen shape. The default depth is Medium.

A neutral print handoff looks like:

```text
build/tactile-dice/handoffs/mochi-soft--paws--bold--16mm/
  manifest.json
  step/die.step
  stl/die.stl
  print/showcase.stl
```

The manifest records the full design selection, including size, and the CAD quality report. The canonical STEP/STL stay unchanged. The recommended print file is `print/showcase.stl`: the die is rotated onto the shared **1–2 edge** and attached to a narrow sacrificial rail on a small bed foot, so no numbered face is used as the build-plate face.

The support is deliberately a manufacturing derivative, not part of the canonical die. Snap/cut it off after printing and lightly deburr the contacted edge if needed.

### Post-processing and painting

The default target is **usable straight from the printer**. Sanding is not part of the normal workflow. After removing the showcase support, only spot-deburr the contacted edge if it is actually rough; do not sand whole faces or tactile marks just to make the design work.

Painting is optional and should stay similarly low-friction. For the next production run, useful comparisons are:

- **Unpainted** — the control; judge the print as-produced.
- **Recessed paint fill** — dab acrylic paint into recessed pips/grooves and wipe the surrounding face clean.

No primer/full-body sanding pipeline is assumed. Future CAD should prefer clean support removal, printable surfaces, and features that can accept selective paint without depending on hand finishing.

### Create prototype batch

Choose a starting design or build your own die, then pick one setting to change.

- **Shape** — compare shapes.
- **Edges** — compare compatible grooves, scoops and ridges.
- **Corners** — compare all compatible corner treatments.
- **Faces** — compare compatible panels and frames.
- **Texture** — compare 39 textures with the smooth control on a compatible body.
- **Texture placement** and **Texture depth** — compare positions or depths on an already textured baseline.
- **Numbers** — compare all number styles (a large batch; use individual handoffs for a smaller trial).
- **Size** — compare all three sizes with the same treatments and markings.
- **Number depth** — compare Shallow, Medium, and Deep.
- **Surprise me** — pick one of the available traits to explore.

Die **A** is your starting design. Each other die changes just the setting you chose. The menu and **Surprise me** only offer options that fit without changing anything else. Scripted requests for unavailable options stop before generating files.

A failed candidate leaves any previously completed batch in place. A successful rebuild replaces the batch for that design and comparison.

A batch looks like:

```text
build/tactile-dice/prototype-batches/mochi-soft--paws--standard--16mm--vary-intensity/
  batch.json
  README.md
  candidates/
    A/
      manifest.json
      step/die.step
      stl/die.stl
    B/
    C/
  plate/
    A.stl
    B.stl
    C.stl
```

The letter on each file matches its candidate folder and the full settings in `batch.json`. The `plate/` directory is intentionally flat: select all of its STLs and open or drag them into Bambu Studio together. Batch plate files use the same edge-down showcase geometry so the next comparison run exercises the support/orientation strategy consistently.

There is **no `.3mf` generation** and no Bambu-specific project encoding. The CAD workspace owns geometry and neutral manufacturing handoff; the slicer owns slicing and plate state.

## What the files mean

- **CadQuery `.py` source** — the parametric CAD definition and the actual design authority in this repository.
- **STEP (`.step` / `.stp`)** — precise solid/B-rep interchange geometry; appropriate when another CAD program needs an editable solid.
- **STL (`.stl`)** — a triangulated surface mesh for slicing/printing. `stl/die.stl` is the canonical die mesh.
- **`print/showcase.stl`** — a derived STL for manufacturing: same die geometry, rotated and carrying the sacrificial support base.

Other formats exist (OBJ for general meshes, DXF/SVG for 2D geometry, IGES as older CAD interchange), but this project intentionally needs only source + STEP + STL for this workflow.

## Current design choices

Select **Choose a starting design** to use one of these six shapes with its matching details:

- **Mochi** — soft and rounded
- **Extra round** — very round and smooth
- **Beveled** — crisp angled edges
- **Edge Channels** — grooves around the edges
- **Corner Pockets** — three recessed shoulders around each preserved convex corner
- **Nested Steps** — layered tactile faces

Each preset uses the same composable body engine. In particular, **Corner Pockets** is the Classic base with the Pockets treatment. Each pocket sits near the end of an edge, clear of the numbered faces.
The three scoops around each corner leave the convex tip intact. On a flat
table, the straight edge on either side of each scoop bridges the opening.

Build-your-own bodies use the bounded Base + Edge + Corner + Face + Texture grammar above.

Three experimental shapes extend the original silhouettes:

- **Pillow** — a softly rounded body with shallow spherical crowns on all six faces.
- **Pebble** — deeper rounding and a gentle face crown; preserves the six nominal count-bearing regions.
- **Barrel** — each face has a shallow cylindrical crown with cyclic orientation; no raw curvature controls.

The existing Beveled base is the chamfered alternative. The new crowns keep the
selected nominal unmarked body size, but a centered recessed mark can remove the exact
tangent point. Nested Steps are unavailable on these curved faces; corner pockets
are unavailable on the new crowns, and the current edge treatments have insufficient defined edge area on Pebble. These are experimental silhouettes; compare grip, count
recognition, rolling and edge-down support removal before choosing a default.

### Edges and corners

Start with **Classic**, **Mochi** or **Pillow** to mix any of the eleven patterned edges with any of the nine sculpted corners. The designer previews your selection and asks before changing other settings. In the Workshop, print the Edges or Corners sheets to compare one feature at a time.

| Try this motion | Patterned edges |
|---|---|
| Follow a strand | Rope has slanted cuts, Braid alternates direction, Stitching uses short dashes and Chain has a crossed oval link. |
| Count the ridges | Reeding has close grooves, Bamboo has paired bands and Pearls leaves rounded beads. |
| Slide along an edge | Fluting has three parallel hollows, Piping frames a smooth cord, Scales uses curved lips and Saddle has a broad thumb rest. |

| Feel at the tip | Sculpted corners |
|---|---|
| Broad changes | Cushions, Dimples, Gemstones and Stepped caps |
| Gathered lines | Pinches, Shells and Knots |
| Petals | Rosettes have three petal recesses. Blossoms have six cups. |

Beveled also takes the eleven patterned edges and Gemstones. Buttons use Pillow. Pockets stay on Classic and Beveled. The new tips and Buttons work with natural or patterned edges. The patterned edges shorten near sculpted tips and leave the middle of every edge smooth for the breakaway rail. At 16 mm inspect fine relief in the slicer and try 20 or 24 mm if grooves merge.

Try these from the repository root.

```powershell
uv run cad design tactile-dice --base pillow --edge piping --corner buttons --numbers hearts
uv run cad design tactile-dice --base faceted --edge rope --corner gemstones --numbers stars
uv run cad design tactile-dice --base mochi --edge pearls --corner rosettes --numbers flowers
```

The original edge treatments remain available:

- **Wide Channels** — wider, deeper perimeter grooves than the original Channels.
- **Scallops** — two smooth scoops per physical edge, with the center preserved.
- **Ribs** — interrupted rounded notches leaving untouched finger-tracking ribs.
- **Soft Ridges** — two shallow channels with a low untouched strip between them.

Only bases with enough surface area for the treatment expose it. The deepest
rounding rules out some choices. Scallops follow the physical edge surface, including the Beveled bevel; no added edge features intrude on the nominal
count locations or the central edge-down support contact. Physical handling and
printing remain the decisive tests. Raw radii, groove depths, pocket dimensions, and panel depths are deliberately not user-facing controls.

Numbers:

- **Dots** — classic dice
- **Paws** — broad paw-print impressions with integrated toes
- **Hearts** — a rounded heart outline
- **Flowers** — five rounded petals in one continuous mark
- **Stars** — five rounded tips
- **Beans** — one smooth kidney-shaped outline
- **Shells** — a simple scallop-shell outline without separate ridges
- **Reeds** — softly rounded bamboo-like stems
- **Leaves** — simple tapered leaf silhouettes
- **Droplets** — rounded teardrops
- **Diamonds** — softened diamond silhouettes
- **Fish** — a rounded body and broad connected tail, without separate eyes or scales
- **Acorns** — broad shoulders and tapered bases
- **Clouds** — soft continuous cloud outlines
- **Crescents** — broad rounded open concavities
- **Teddy bears, Kittens, Bunnies, Puppies and Foxes** — gentle animal-head silhouettes with distinctive ears and cheeks
- **Ducklings, Whales and Turtles** — familiar little creatures with integrated beaks, fins or flippers
- **Balloons and Rockets** — soft caricatures with no thin strings, windows or separate details
- **Comets, Ringed planets, Novas and Suns** — celestial shapes with broad, rounded features
- **Mountains, Waves, Flames, Lightning, Evergreens, Feathers, Mushrooms and Cacti** — nature and outdoor silhouettes
- **Music notes, Chess knights, Controllers, Paper planes, Cameras, Books, Guitars and Skateboards** — familiar interests and objects
- **Compass arrows, Hourglasses, Shields and Crystals** — restrained graphic silhouettes

All count marks are recessed. The motif outlines are solid, continuous
profiles without internal decorative holes or tiny disconnected islands.

The motif options are prototype hypotheses, not validated physical designs. For a
small comparison, export only a few individual handoffs on the same body and
intensity (for example classic pips, stars, beans, and shells).
Use the same print settings and compare count recognition, feel, finish and support
removal before committing to a preferred motif or intensity. The complete
number-style batch is available when a larger comparison is useful.

At 16 and 20 mm, Medium recesses are 0.65 and 0.80 mm deep respectively. The following dimensions describe the 24 mm design.

- **Shallow** — shallow, subtle impressions (0.65 mm)
- **Medium** — familiar default feel (0.90 mm)
- **Deep** — deep, pronounced impressions (1.15 mm)

Depth is measured inward along the local surface normal at each count center, including crowns and nested panels. Motif cutters follow the local tangent plane, preserving their outlines and face-local orientation. The pip opening in that tangent plane stays 3.75 mm at every level; the actual opening on a curved face can vary slightly. A flat motif floor still differs slightly from the curved surface: across a 3.75 mm circular footprint the crown sag is at most 0.028 mm on the current crowned faces. These are design targets pending physical print comparison.

Every design keeps the same d6 rules:

- nominal body size: **16, 20 or 24 mm per side**
- values **1 through 6**, once each
- opposite faces **1↔6, 2↔5, 3↔4**
- no numerals
- one solid per die

## Advanced / scripted use

Scripted exports and batches default to 16 mm Mochi with Dots at Medium depth. Choose a starting design with `--body` or compose a custom body with individual traits. Custom bodies start with Classic and plain treatments. Equivalent preset and custom selections share a raw export directory. Handoffs and batches retain descriptive preset names.

Use [developer preview](../../README.md#watching-blueprint-changes) to follow source changes. For interactive editing, `uv run cad design tactile-dice` offers a choice of new or saved designs unless you specify starting traits.

```sh
# Show names, descriptions, and ids
uv run cad list tactile-dice

# Export a preset combination; omitted settings use blueprint defaults
uv run cad export tactile-dice --body mochi-soft --numbers paws --intensity bold

# Compose a body without exposing CAD dimensions
uv run cad export tactile-dice --base balanced --edge channels --face nested --numbers paws
uv run cad export tactile-dice --base faceted --corner pockets --numbers pips --intensity bold
uv run cad design tactile-dice --base balanced --texture wood-grain --numbers leaves --size 20
uv run cad design tactile-dice --base faceted --texture honeycomb --coverage border --strength subtle
uv run cad batch tactile-dice --base balanced --vary texture
uv run cad batch tactile-dice --texture linen --vary strength

# Create one neutral print handoff
uv run cad export tactile-dice --body mochi-soft --numbers paws --intensity bold --handoff

# Create baseline-first one-trait comparison batches
uv run cad batch tactile-dice --body mochi-soft --numbers paws --vary base
uv run cad batch tactile-dice --base balanced --edge channels --numbers paws --vary corner
uv run cad batch tactile-dice --body mochi-soft --numbers paws --vary numbers
uv run cad batch tactile-dice --vary size
uv run cad batch tactile-dice --body mochi-soft --numbers paws --vary intensity
uv run cad batch tactile-dice --body mochi-soft --numbers paws --vary surprise

```


Raw combinations are written under:

```text
build/tactile-dice/d6/<design-id>/
  design.json
  quality.json
  step/die.step
  stl/die.stl
```

## Size trial

Run `uv run cad batch tactile-dice --body mochi-soft --numbers pips --size 24 --vary size` from the repository root.
This baseline-first batch compares A (24 mm control), B (20 mm) and C (16 mm).
All use Mochi with recessed pips. The smaller bodies have their own corner radii,
pip spacing, cutter radii and depths. The bed foot and rail length follow the
body size while the breakaway contact width and penetration stay fixed.

Import the three separate STLs from the reported batch's `plate/` directory.
Arrange them separately at 100% scale and keep the edge-down orientation.
Use the same filament and slicer settings. Record estimated time and filament
per die in the slicer. The volume in each candidate's manifest describes the solid design,
not actual filament consumption.

After removing the rails, measure opposite flat faces. Compare pip readability
on the six, fingertip comfort, rail scars and how each die rolls on the same
surface. The explicit 24 mm baseline keeps this comparison order regardless of the designer default.

## Mass balance and rolling assessment

Design in 3D and dice exports check whether
its center of mass is near the middle, and whether it appears likely to tip
off its edges and corners and settle on a face. If it finds a concern, it
suggests what to check when you roll the printed die. You can still use any
valid design. A quiet CAD check does not prove fair rolling.

Print handoffs include the full report in `manifest.json`. Prototype batches
list any notes by candidate in their summary, and raw exports save
`quality.json`. These checks run on the finished solid without print supports
and assume uniform density. Printing and finishing can affect the result.

### How the CAD check works

The report gives the finished volume and center of mass in the die coordinate
system (+X=3, +Y=2, +Z=1), including the distance from the center. A displacement
of 0.5% of the side length or more (0.08 mm at 16 mm) prompts a balance note.
This is an advisory threshold, not a predicted roll bias.

To check resting positions, the model is tilted five degrees in eight
directions from each face, edge and corner-down position. A decrease in
center-of-mass height beyond the height band is labeled downhill; an increase
beyond the band in every sampled direction is labeled restoring. The band is
0.03 mm at 24 mm and scales proportionally with size. Other results are inconclusive. The tessellation uses CadQuery's
deflection setting of 0.01 and angular tolerance of 0.08 radians. The height
band is a practical tolerance, not a certified error bound. Other resting
positions, friction and smaller tilts may be missed.

The report records the face values on the underside. For face landings, the
CLI notes use the number facing up (a face-down 1 means a face-up 6).

### Physical comparison

Select the control and contrasting candidates using the CAD report. Print under
the same settings, material, orientation and finishing, preferably with dense
infill for comparisons. Remove the rails consistently. Alternate blocks of 60
attempts per candidate, three blocks each, using the same flat tray and cup or
tower. Record each attempt once. If it leaves the tray, count it as off-tray; otherwise,
if it stops without a clear top face, count it as cocked. Record the top face
for all other rolls. Do not silently reroll excluded attempts. Keep separate tallies for each
physical specimen.

| Candidate | 1 | 2 | 3 | 4 | 5 | 6 | Cocked | Off tray |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Control | | | | | | | | |
| Variant | | | | | | | | |

Choose **Review physical roll results** and enter six space-separated counts in face order from 1 through 6. Optionally append two more counts for unclear rolls and off-tray rolls, in that order. For example, `30 30 30 30 30 30 0 0` records 180 readable rolls. The equivalent scripted command is below.

```powershell
uv run cad rolls tactile-dice 30 30 30 30 30 30 --cocked 0 --off-tray 0
```

The result shows counts and percentages of readable rolls, with approximate
95% ranges for each face. A fair die would show each face about 16.7% of the
time over many rolls. Even 30 of 180 gives a range of about 12–23%, so this
trial can identify large differences and trouble settling flat, but cannot
prove fairness. Repeat with separately printed specimens if a discrepancy
appears. If no rolls have a clear top face, the percentages are unavailable
and the unsuccessful attempts are still reported. Actual infill, air gaps,
rail scars, paint and friction can affect rolling. Physical results remain
pending in #31 as part of the comparison program in #29.

### Initial geometric screen

The initial comparison used CadQuery 2.7 locally. The values below are rounded
CAD estimates, not measurements of printed specimens. All six face samples
were restoring for each candidate.

| Design | Size (mm) | Volume (mm³) | Center-of-mass offset (mm) | Edge/corner samples |
| --- | ---: | ---: | ---: | --- |
| Mochi standard pips | 16 | 3821 | 0.022 | All downhill |
| Mochi standard pips | 20 | 7443 | 0.027 | All downhill |
| Mochi standard pips | 24 | 12893 | 0.029 | All downhill |
| Mochi gentle pips | 16 | 3833 | 0.015 | 2 inconclusive edges |
| Mochi bold pips | 16 | 3808 | 0.029 | All downhill |
| Mochi bold paws | 16 | 3796 | 0.045 | All downhill |
| Mochi bold books | 16 | 3790 | 0.039 | All downhill |
| Beveled standard pips | 16 | 3905 | 0.020 | All downhill |
| Corner Pockets standard pips | 16 | 3901 | 0.021 | All downhill |
| Pebble standard pips | 16 | 3315 | 0.023 | All inconclusive |
| Barrel standard pips | 16 | 3701 | 0.024 | All downhill |

No sampled offset reaches 0.5% of the side length. Pebble is a priority for
physical rest checks, with gentle Mochi as another useful comparison.

## [The Little Dice Workshop](workshop/README.md)

In `uv run cad`, choose **Tactile Dice → Print The Little Dice Workshop (PDF)** for the inspiration book or pick-and-choose sheets. In Design your die use **Print this design** for the current die. Choose Print in the PDF viewer.

Browse creative studies, design cards and the geometry review. Concept cards may include ideas still awaiting development.

### The Button Cushion

Choose **Pillow → Smooth edges → Buttons**. The rounded tip stays at its original height.
A recessed ring surrounds it and three short folds run out along the edges. Try Piping to add a cord between the gathered ends. The existing Cushioned Panel needs a flatter face.

```powershell
uv run cad design tactile-dice --base pillow --corner buttons --size 16
```

Set a reference and switch to Smooth corners to compare. Try Wood grain across the face
or Fluted as a border to see where the gathers end. To compare all compatible tips, use
`uv run cad batch tactile-dice --base pillow --corner buttons --numbers pips --size 16 --vary corner`.
Check that the ring feels separate from the six pips and the folds survive slicing.
