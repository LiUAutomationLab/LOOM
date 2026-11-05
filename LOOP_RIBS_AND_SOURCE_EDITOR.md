# Loop, repeated wing ribs, and the MT source editor

## Reusable loop MT

`Standard Library/Collections/Loop.mt` is the canonical ordered iteration MT.
Its typed interface is `Loop<T,R>`: an ordered `items` list, a selected
`Method<T,R>`, and an ordered `results` list. Its own MT algorithm contains
`for each`, `invoke`, and `append`; there is no model-specific Python loop
implementation. `bind` supplies shared typed context to a selected adapter.

New callers use `Collections.Loop`. `Map` and `MapStationsToProfiles` remain
deprecated compatibility entries, hidden from the normal library/picker.
They retain their public contracts and delegate to Loop. The active
Station-to-Profile wrapper is `Collections.Loops.LoopStationsToProfiles`.
Previous examples retain their filenames to preserve bookmarks.

## WingWithRibs

Open `User Library/SplineWing/WingWithRibs.mt`. There are three top-level MT
instances: the shared wing, `Collections.LengthSeries`, and `Collections.Loop`.
The default six ribs are separate valid native solids from two directed plane
intersections each. The wing is built once. Root/tip placement, sweep, profile
strengths, spacing and thickness remain MT-authored.

Controls include the six wing parameters plus `ribCount` (1–40) and
`ribThickness` (0.001–1 m). For a nominal full span of 10 m, the left half-span
is 5 m. Stations are `-5/7, -10/7, …, -30/7 m` at the default count. The MT
requires thickness less than station spacing, leaving a gap at each end.

Each loop item is an explicit `[station, thickness]` Length pair.
`SplineWing.library.RibFromStationThickness` checks the pair length, gives its
two elements named local values, and calls `Rib`. The wing solid is shared
through the bound method's `context` input. This uses existing list and method
types; it does not introduce implicit record fields or Python design rules.

## Input declarations

New canonical signatures write `input Length span source configuration.span;`
instead of `value Length span …`. Plain typed inputs keep the existing strict
scalar/list contracts. Older `value` declarations are still accepted. Existing
`input Point point cardinality [1,1];` geometry-object connections retain their
existing meaning. Port/property names such as `inputs.value` and `.value` do
not change.

The migration changed declaration keywords in 177 active existing MT files,
with backups under `output/backups/loop_input_*`. It preserved configured
values, expressions, public port names and diagram annotations. Archived user
projects and historical fixture files were not rewritten. Extraction and
migration emitters use the new spelling.

## Source editor

The source view uses CodeMirror with MT syntax highlighting and dark mode by
default. The sun/moon button switches themes and remembers the preference in
the browser. Gutter arrows collapse individual brace blocks. Toolbar buttons
collapse or expand sections. Strings/comments are excluded from brace matching.
Folding does not change MT source or create a model edit. Fold state is retained
while revisiting an unchanged document in the same page session.

Source selection still opens the selected object's source location. Keyboard
editing, model Undo/Redo, Copy, Download, validation, Save, and read-only popouts
use the existing MT draft/save workflow. External updates use minimal text
patches so unaffected folds and selections can be mapped.

## Verification

- `tests.test_loop_ribs_inputs`: new/legacy input equivalence, exact signature
  locations, hidden compatibility names, ordered Loop results, six native ribs,
  independent polynomial volume checks, count changes, spacing rejection,
  source save/reopen and diagram positions.
- Loop/configuration/indexing regressions exercise multiple item/result types,
  bound context, empty lists, method edits and local HTTP save/reopen.
- `ui/test-mt-source-editor.mjs`: lexical highlighting, nested folding with
  comment/string braces ignored, and minimal external source patches.
- Live UI checks cover dark/light switching, individual/all-section folding,
  source editing/undo, rib-count edits, six-rib preview, and visibility persistence.

The older manual browser scripts that address a textarea's `.value` are not
part of these checks and need updated editor helpers for CodeMirror. Full-source
Copy/Download and Save remain available through the normal source toolbar.

Native solid volume integration now uses adaptive Open CASCADE quadrature for
thin trimmed spline solids; preview triangles do not determine rib volume.
This feature produces separate ribs. It does not fuse ribs to the wing, add
spar holes, or add 3D handles for the cutting planes.
