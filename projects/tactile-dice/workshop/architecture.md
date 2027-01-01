# Geometry review for The Little Dice Workshop

## Edge and corner implementation

The new edge patterns repeat a half-edge on both sides of a six-unit contact strip in the 24 mm construction frame. Use the fillet for a round shoulder and the actual bevel rise for Beveled. Corner stamps sit in the diagonal tangent plane with an axis pointing along an adjoining edge. Recesses leave crests inside the original envelope. Shorter half-edges leave room for gathers. These details occupy the shoulders, so the existing marking and full-face clearance logic stays independent.

Each choice replaces a single field. The 342,720 structural choices are a lazy product of seven shapes, 17 edges, 12 corners, six faces and 40 texture choices. Menus read each dimension directly. Texture placement and strength apply when a pattern is present.

## Original design studies

**Pillow with Buttons** combines a shallow collar and three short folds. Compare a smooth face, a textured face and a border on that same corner. This tests the hardest shared problem cheaply. Can a corner change how an adjacent pattern ends without teaching every pattern what a button is?

Keep the Workshop independent of the designer. A named study may inspire several reusable characteristics. Its name, narrative and unfinished combinations stay outside saved designs, random selection and production builds.

## Where the construction order matters

Source references are relative to `src/tactile_dice`. Geometry modules live in `blueprints/d6`.

- `project._build` already serves preview and export. Keep that single CadQuery path. Preview and paper illustrations record the supporting surfaces introduced by each operation through `Illustration`. A later cut can trim or split an earlier face. Its pieces retain the same surface handle, so they keep their original colour. Keep the handles alive through the build, group only the final boundary, then scale. Any operation that replaces an existing surface with a new one needs a check for correct colouring. The viewer changes only the palette of cached groups. Export does not collect illustration data.
- `body.build_body_spec` applies edges, corners, panels and borders before `die._cut_counts` lays out the marking tools. Full textures can check those tools in `texture._clearance`. Borders rely on predetermined spacing. A fold or seam crossing either region needs the same exclusions. Moving all surface work earlier would lose the most useful information in this pipeline.
- `geometry.FaceProfile` samples the original rounded or crowned foundation. It cannot describe a later quilt, pocket or button. `fields.count_surface_plane` separately handles crowns and panel offsets. Sampling a deformed marking site using the original tangent could cut a shallow or incomplete count. Keep those sites undeformed in the first study.
- `manufacturing.orient_showcase_die` puts the lowest point of the rotated solid at contact height. A pearl elsewhere along that edge could lift its middle clear of the rail. The rail length scales with die size while its width stays fixed. Protect its actual footprint, including penetration, on the 1–2 edge and repeat the same smooth contact treatment on all equivalent edges.

## Whole-face patterns and narrow borders

The designer registers each texture once. Repeated stamps use physical dimensions and a containing circle. The layout tries translations before a smaller repeat, and keeps a smooth margin around the same solids used for the numbers. Corduroy and Sandstone use continuous runs instead. Topographic follows each mark in rings and stops short of the next mark’s territory. Crowded faces use closer rings or contours around the group. On curved faces the inner solid sets the depth.

A 16 mm Nested Steps border has only 1.10 mm of space across it. The border version uses one row of simplified details. The paper samples render one actual unmarked face instead of building the remaining five faces or shrinking the full design into a band.

The 39 textures share compatibility rules. Check each structural family once from the smooth and textured sides and verify that their union covers the public catalogue. Enumerating every pair of textures on each body would grow quadratically with the number of patterns.

## Adaptive geometry

The shared dimensions in `fields.py` locate edge bands, border runs and marking planes. Rounded shoulders use their fillet radius. Barrel needs the intersection with each cylinder along the cutting direction because a single edge can change height along its length. Corner details reserve the ends of the edge while the print rail reserves its middle.

A curved panel retains the crown under the markings. Shorter bands share the perimeter with frames. Framed layouts limit both number spacing and motif width. Whole-face textures try smaller repeats in open spaces and check the actual marking tools. If no repeat fits, report the affected face and preserve the design.

Catalogue checks establish selection and identity. For geometry changes, inspect individual cuts as well as final solids. A missing petal can leave a perfectly valid solid. Include crowded 16 mm faces, wider marks at 24 mm, the supported print and the illustrated groups. Physical readability still requires printed samples.

## Five studies and the decisions they test

| Study | First experiment | Evidence needed before expansion |
|---|---|---|
| Upholstered cushion | Pillow with Button corners, then add piping and short tension folds. Use the smooth face as a control for a future curved Cushioned Panel. | The collar reads by touch without clipping a border or crowding the six. Compare against a button without folds. |
| Little treasure chest | Place paired half-runs of Pearls or Rope around a central binding on Beveled. Start with one edge and a plain corner, then terminate against a gemstone. | The binding joins the support across its intended span. No extra stable corner rest or isolated bead appears. |
| Knitted sweater | Repeat rounded V loops inside one face. End complete stitches at a braided seam. | At 16 mm enough stitches survive around the six to distinguish Knit from Woven. Reduce repeats before shrinking strands. |
| Dragon egg | Give one row of scales a shallow ramp and a rounded lip formed by recessing its surroundings. Mirror on opposing faces. | Stroking in opposite directions feels distinct. Inspect sliced layers for unsupported lips. If only arcs survive, keep it as a flat pattern. |
| Carved wooden block | Sample concentric growth rings around one axis fixed in the solid. Intersect the same rings with two end faces and four side faces. | Corresponding grain lines meet across a rounded edge. Compare with existing face-local Wood grain. Check mass distribution and face rests because the two ends differ from the sides. |

Face-local loops, edge paths, corner folds and grain in solid coordinates need different placement rules. Share clearance and depth calculations. A single flattened map would introduce avoidable seams at corners. For wood, clip only rings reaching the surface layer so interior voids cannot form.
