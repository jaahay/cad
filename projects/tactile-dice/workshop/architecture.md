# Geometry review for The Little Dice Workshop

## Edge and corner implementation

The new edge patterns repeat a half-edge on both sides of a six-unit contact strip in the 24 mm construction frame. Use the fillet for a round shoulder and the actual bevel rise for Faceted. Corner stamps sit in the diagonal tangent plane with an axis pointing along an adjoining edge. Recesses leave crests inside the original envelope. Shorter half-edges leave room for gathers. These details occupy the shoulders, so the existing marking and full-face clearance logic stays independent.

The catalogue prunes illegal prefixes before adding textures. Batch changes look up bodies by their unchanged traits. The export menus index valid prefixes. The designer indexes each setting with a bit mask of matching bodies. It tries the largest subsets of unchanged settings first (at most 16 subsets for four other traits), keeping catalogue order for ties. Each proposed side effect is explained by checking what would happen if that setting stayed unchanged. The 25,257 structural choices include 99 new pairings on each of Balanced, Mochi and Pillow. They are legal compositions, not individual physical evaluations.

## Original design studies

**Start with a button on Pillow.** Give it a shallow collar and three short folds. Compare a smooth face, a textured face and a border on that same corner. This tests the hardest shared problem cheaply. Can a corner change how an adjacent pattern ends without teaching every pattern what a button is?

Keep the Workshop independent of the designer. A named study may inspire several reusable characteristics. Its name, narrative and unfinished combinations stay outside saved designs, random selection and production builds.

## Where the construction order matters

Source references are relative to `src/tactile_dice`. Geometry modules live in `blueprints/d6`.

- `project._build` already serves preview and export. Keep that single CadQuery path. Preview and paper illustrations record the supporting surfaces introduced by each operation through `Illustration`. A later cut can trim or split an earlier face. Its pieces retain the same surface handle, so they keep their original colour. Keep the handles alive through the build, group only the final boundary, then scale. Any operation that replaces an existing surface with a new one needs a check for correct colouring. The viewer changes only the palette of cached groups. Export does not collect illustration data.
- `body.build_body_spec` applies edges, corners, panels and borders before `die._cut_counts` lays out the marking tools. Full textures can check those tools in `texture._clearance`. Borders rely on predetermined spacing. A fold or seam crossing either region needs the same exclusions. Moving all surface work earlier would lose the most useful information in this pipeline.
- `geometry.FaceProfile` samples the original rounded or crowned foundation. It cannot describe a later quilt, pocket or button. `body.count_surface_plane` separately handles crowns and panel offsets. Sampling a deformed marking site using the original tangent could cut a shallow or incomplete count. Keep those sites undeformed in the first study.
- `manufacturing.orient_showcase_die` puts the lowest point of the rotated solid at contact height. A pearl elsewhere along that edge could lift its middle clear of the rail. The rail length scales with die size while its width stays fixed. Protect its actual footprint, including penetration, on the 1–2 edge and repeat the same smooth contact treatment on all equivalent edges.

## Smallest useful change

1. Extract the existing six marking layouts from `_cut_counts` so a finished build can plan them once after choosing the foundation and panel. Keep `project.build_body` usable without a number style. Any treatment that depends on the numbers belongs in finishing. Preserve the existing independent border path until a design needs marking clearance.
2. Have a corner supply a protected footprint and a surrounding transition width in physical millimetres. Reuse the actual marking tools and contact regions as hard exclusions. Let a groove stop before the collar and a whole knit loop be omitted if it cannot fit. Fade only where the remaining relief is printable. Do not trim cells into fragments. Convert lengths once at the boundary with the 24 mm construction frame.
3. Cut around a retained crest to suggest positive relief within the original envelope. Keep independent cutters when their footprints are disjoint. Where folds actually reshape a marking site, either provide the final surface and normal to the marking layout or reject that combination with a specific explanation. Defer a general deformation engine until a second study needs the same operation.

## Five studies and the decisions they test

| Study | First experiment | Evidence needed before expansion |
|---|---|---|
| Upholstered cushion | Pillow with Button corners, then add piping and short tension folds. Leave the existing flat Cushioned Panel off Pillow. | The collar reads by touch without clipping a border or crowding the six. Compare against a button without folds. |
| Little treasure chest | Place paired half-runs of Pearls or Rope around a central binding on Faceted. Start with one edge and a plain corner, then terminate against a gemstone. | The binding joins the support across its intended span. No extra stable corner rest or isolated bead appears. |
| Knitted sweater | Repeat rounded V loops inside one face. End complete stitches at a braided seam. | At 16 mm enough stitches survive around the six to distinguish Knit from Woven. Reduce repeats before shrinking strands. |
| Dragon egg | Give one row of scales a shallow ramp and a rounded lip formed by recessing its surroundings. Mirror on opposing faces. | Stroking in opposite directions feels distinct. Inspect sliced layers for unsupported lips. If only arcs survive, keep it as a flat pattern. |
| Carved wooden block | Sample concentric growth rings around one axis fixed in the solid. Intersect the same rings with two end faces and four side faces. | Corresponding grain lines meet across a rounded edge. Compare with existing face-local Wood grain. Check mass distribution and face rests because the two ends differ from the sides. |

Face-local loops, edge paths, corner folds and grain in solid coordinates need different placement rules. Share clearance and depth calculations. A single flattened map would introduce avoidable seams at corners. For wood, clip only rings reaching the surface layer so interior voids cannot form.

## Cost and verification

Structural choices use prefix pruning and indexed matching as described above. Keep size, number style and depth outside the body catalogue. Only build the chosen solid.

For the first comparison, hold size and marks constant and vary only the corner. Probe the busiest face at 16 mm and repeat the chosen design at 20 and 24 mm. Check local depth, count clearance, one valid finished solid, the rail intersection and fused print, preview groups and the existing 26 resting positions. Preserve unchanged designs as controls. Record tactile recognition, snagging, support removal and actual rolls separately. This review evaluates code and design feasibility. No new study has been built or physically tested here.


## Whole-face patterns and narrow borders

The designer registers each texture once. Repeated stamps use physical dimensions and a containing circle. The layout tries translations before a smaller repeat, and keeps a smooth margin around the same solids used for the numbers. Corduroy and Sandstone use continuous runs instead. Topographic follows each mark in rings and stops short of the next mark’s territory. Crowded faces can use isolated contour arcs. On curved faces the inner solid sets the depth.

A 16 mm Nested Steps border has only 1.10 mm of space across it. The border version uses one row of simplified details. The paper samples render one actual unmarked face instead of building the remaining five faces or shrinking the full design into a band.

The 39 textures share compatibility rules. Check each structural family once from the smooth and textured sides and verify that their union covers the public catalogue. Enumerating every pair of textures on each body would grow quadratically with the number of patterns.
