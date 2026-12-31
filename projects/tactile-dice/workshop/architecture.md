# Geometry review for The Little Dice Workshop

## Edge and corner implementation

The new edge patterns repeat a half-edge on both sides of a six-unit contact strip in the 24 mm construction frame. Use the fillet for a round shoulder and the actual bevel rise for Beveled. Corner stamps sit in the diagonal tangent plane with an axis pointing along an adjoining edge. Recesses leave crests inside the original envelope. Shorter half-edges leave room for gathers. These details occupy the shoulders, so the existing marking and full-face clearance logic stays independent.

The catalogue prunes illegal prefixes before adding textures. Batch changes look up bodies by their unchanged traits. The export menus index valid prefixes. The designer indexes each setting with a bit mask of matching bodies. It tries the largest subsets of unchanged settings first (at most 16 subsets for four other traits), keeping catalogue order for ties. Each proposed side effect is explained by checking what would happen if that setting stayed unchanged. The 25,257 structural choices include 99 new pairings on each of Classic, Mochi and Pillow. They are legal compositions, not individual physical evaluations.

## Original design studies

**Pillow with Buttons** combines a shallow collar and three short folds. Compare a smooth face, a textured face and a border on that same corner. This tests the hardest shared problem cheaply. Can a corner change how an adjacent pattern ends without teaching every pattern what a button is?

Keep the Workshop independent of the designer. A named study may inspire several reusable characteristics. Its name, narrative and unfinished combinations stay outside saved designs, random selection and production builds.

## Where the construction order matters

Source references are relative to `src/tactile_dice`. Geometry modules live in `blueprints/d6`.

- `project._build` already serves preview and export. Keep that single CadQuery path. Preview and paper illustrations record the supporting surfaces introduced by each operation through `Illustration`. A later cut can trim or split an earlier face. Its pieces retain the same surface handle, so they keep their original colour. Keep the handles alive through the build, group only the final boundary, then scale. Any operation that replaces an existing surface with a new one needs a check for correct colouring. The viewer changes only the palette of cached groups. Export does not collect illustration data.
- `body.build_body_spec` applies edges, corners, panels and borders before `die._cut_counts` lays out the marking tools. Full textures can check those tools in `texture._clearance`. Borders rely on predetermined spacing. A fold or seam crossing either region needs the same exclusions. Moving all surface work earlier would lose the most useful information in this pipeline.
- `geometry.FaceProfile` samples the original rounded or crowned foundation. It cannot describe a later quilt, pocket or button. `body.count_surface_plane` separately handles crowns and panel offsets. Sampling a deformed marking site using the original tangent could cut a shallow or incomplete count. Keep those sites undeformed in the first study.
- `manufacturing.orient_showcase_die` puts the lowest point of the rotated solid at contact height. A pearl elsewhere along that edge could lift its middle clear of the rail. The rail length scales with die size while its width stays fixed. Protect its actual footprint, including penetration, on the 1–2 edge and repeat the same smooth contact treatment on all equivalent edges.

## Whole-face patterns and narrow borders

The designer registers each texture once. Repeated stamps use physical dimensions and a containing circle. The layout tries translations before a smaller repeat, and keeps a smooth margin around the same solids used for the numbers. Corduroy and Sandstone use continuous runs instead. Topographic follows each mark in rings and stops short of the next mark’s territory. Crowded faces use closer rings or contours around the group. On curved faces the inner solid sets the depth.

A 16 mm Nested Steps border has only 1.10 mm of space across it. The border version uses one row of simplified details. The paper samples render one actual unmarked face instead of building the remaining five faces or shrinking the full design into a band.

The 39 textures share compatibility rules. Check each structural family once from the smooth and textured sides and verify that their union covers the public catalogue. Enumerating every pair of textures on each body would grow quadratically with the number of patterns.

## Adaptive geometry proposal

Aim to keep every selected characteristic at all three sizes. Start with the hardest case at 16 mm. A combination succeeds when each feature is recognizable, the count reads clearly, and the finished die can rest and print. A successful Boolean cut alone cannot establish any of these.

### What limits choice today

The five menus in `blueprints/d6/body.py` describe 7 × 17 × 12 × 6 × 40 = 342,720 possible bodies. Enumerating `public_body_specs()` admits 25,257 before size, markings, intensity, placement or strength. These counts describe menu rules, not verified solids.

| Shape | Admitted bodies | First physical assumption to revisit |
|---|---:|---|
| Classic | 11,436 | Fixed perimeter widths |
| Pillow | 5,362 | Flat panel floors on a crown |
| Mochi | 4,883 | Pockets at fixed distances from the tips |
| Beveled | 3,372 | Spherical corner tools on a bevel |
| Barrel | 122 | Constant edge sections beside cylindrical faces |
| Extra round | 42 | Straight edge length after shoulder rounding |
| Pebble | 40 | All edge and corner detail excluded upfront |

`validate_body_spec` excludes texture on four panel types and beside perimeter grooves, even when the user wants texture only inside the panel. New corner ornaments exclude earlier edge treatments. Buttons require Pillow. Five foundations exclude every panel and Pockets. These rules protect specific cutters and dimensions. Remove each restriction as its geometry is replaced.

### Fit the actual spaces

Keep one CadQuery build path. Work in physical millimetres for printable widths, depth and clearance. Convert once when entering the 24 mm construction frame. Preserve successful existing dimensions when they already fit.

1. **Start with framed faces and full texture.** In `surfaces.decorate_face`, expose the inner floor boundary and depth already used to form each panel. Use this boundary in `texture.full_face_tools` instead of choosing between two fixed extents. Include clipped corners and rolled margins. Place grooves and complete cells at the floor height. Keep the actual six marking layouts computed by `die._cut_counts` as exclusions. Try shifting rows and reducing repeats before narrowing a stroke. Test the six on a Beveled Panel with Knit.
2. **Share the perimeter.** In section, lay out the count field, panel transition, requested border, edge channels and intervening smooth strips together. Move the border inside the panel or onto a terrace. Fit one complete row and retain both grooves for Soft Ridges. Couple the channel offset to the frame width. Border cuts currently happen before marking tools exist in `build_body_spec`. Extract their layout from `_cut_counts` for finished builds that need it. Keep the unmarked body build independent of number style.
3. **Follow curved faces.** Use `geometry.FaceProfile` to locate the uncut skin. Form inset steps between concentric surfaces, preserving high points that establish size and resting contact. Derive `count_surface_plane`, texture floor and depth limit from the same inset. On Barrel check both directions of curvature. On Pillow compare Buttons, Cushioned Panel and Quilted together. A planar inset over a dome can erase the crown.
4. **Fit corners and edges together.** Determine the actual tip, local tangent and three approach directions on the uncut body. Adapt the spherical template in `ornaments.corner_tools` to the measured shoulders. Keep a crest for Pockets, three petals for Rosettes and a collar for Buttons. Reserve each corner's reach on the adjoining edges. Place edge motifs between that limit and the central support region. Replace the uniform 0.84 shrink in `half_edge` with fewer whole repeats and adjusted spacing. Sample the edge along its length where a single bisector height misses the surface. Check Pebble with Rope and Buttons, Barrel with Saddle and Pockets, and Beveled with Ribs and Rosettes.
5. **Keep the contact real.** Reserve equivalent center regions on all twelve edges. The print rail touches the 1–2 edge. Its length scales while its width stays fixed. Check the intersection after `manufacturing.orient_showcase_die` positions the lowest point. A raised-looking bead at either end can lift the center clear. Recess the surroundings to retain relief within the envelope.

Where space genuinely runs out, identify the affected region and offer the smallest change for confirmation. For example, a crowded six may fit at 20 mm or with a border. Never silently discard texture, flatten the chosen base or change the numbers.

### Keep the designer responsive

Keep unknown options and meaningless settings invalid. Move size-dependent fit decisions out of catalogue membership. Prefix pruning in `public_body_specs` is sound only when no later choice could rescue a rejected prefix. If all five structural choices become independent, generate a one-setting edit directly with `replace` and iterate the product only when listing the entire catalogue. Materializing every combination into `body_index` and `_trait_masks` would duplicate work. Keep the existing closest-match behavior while restrictions remain. Use the same fit decisions for guided edits, random choices, saved designs, batches, preview and export.

### Evidence before opening each family

Enumerate the structural choices cheaply and report remaining exclusions by reason. Exercise size and placement boundaries using section and footprint calculations. Build representative solids where the limiting geometry changes, including both compact and full-size cases and crowded count layouts. Verify that every selected treatment changes its intended region, minimum lands survive, count cuts alone receive marking color, and preview and export agree. Check one valid solid before and after support attachment, the 26 resting positions and the unchanged controls. Keep tactile distinction, rail removal and roll observations separate from CAD evidence.

## Five studies and the decisions they test

| Study | First experiment | Evidence needed before expansion |
|---|---|---|
| Upholstered cushion | Pillow with Button corners, then add piping and short tension folds. Use the smooth face as a control for a future curved Cushioned Panel. | The collar reads by touch without clipping a border or crowding the six. Compare against a button without folds. |
| Little treasure chest | Place paired half-runs of Pearls or Rope around a central binding on Beveled. Start with one edge and a plain corner, then terminate against a gemstone. | The binding joins the support across its intended span. No extra stable corner rest or isolated bead appears. |
| Knitted sweater | Repeat rounded V loops inside one face. End complete stitches at a braided seam. | At 16 mm enough stitches survive around the six to distinguish Knit from Woven. Reduce repeats before shrinking strands. |
| Dragon egg | Give one row of scales a shallow ramp and a rounded lip formed by recessing its surroundings. Mirror on opposing faces. | Stroking in opposite directions feels distinct. Inspect sliced layers for unsupported lips. If only arcs survive, keep it as a flat pattern. |
| Carved wooden block | Sample concentric growth rings around one axis fixed in the solid. Intersect the same rings with two end faces and four side faces. | Corresponding grain lines meet across a rounded edge. Compare with existing face-local Wood grain. Check mass distribution and face rests because the two ends differ from the sides. |

Face-local loops, edge paths, corner folds and grain in solid coordinates need different placement rules. Share clearance and depth calculations. A single flattened map would introduce avoidable seams at corners. For wood, clip only rings reaching the surface layer so interior voids cannot form.
