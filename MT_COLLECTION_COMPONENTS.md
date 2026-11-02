# MT collection library components

Historical implementation report: Range has since been replaced by the
[explicit Collections/real MT instance implementation](MT_EXPLICIT_COLLECTIONS_RANGE.md).
The correction audit documents unresolved legacy Map specialization and record-schema
limitations; this report is not evidence that those limitations have been fixed.

2026-10-26, local branch `codex/grasshopper-benchmarks`. This supersedes the
source-only map authoring boundary in the earlier language audit. Changes are
local and uncommitted; no push was attempted for this revision.

## What is implemented

`Collections.Map` is an MT library definition backed by a general collection
invocation primitive. It is not a wrapper around an authored `map` statement and
does not dispatch on CircularSection, VariablePipe or another model name.
`Collections.Count` closes an ordered input type at its call site. Both use
ordinary `module` syntax. `Collections.Range` and six small Math primitives provide
the calculation nodes. `Math.SinusoidalFactor` composes four of those primitives
in MT; Python does not contain the sinusoidal station-radius law.

Example from CircularSections.mt:

```mt
module Collections.Map sections {
  itemType = Station;
  items = inputs.stations;
  method = Geometry.Profiles.CircularSection;
  bindings = {
    position: item.position,
    radius: item.radius,
    nx: item.normal[0], ny: item.normal[1], nz: item.normal[2]
  };
};
```

`item` is scoped to one element. The selected MT method supplies the contract:
the above call exposes `profile: List<Profile>`. A selected method with several
item outputs exposes a separately named ordered list for every output. There is
no implicit flattening, list pairing or repeat-last matching. Item/Result in the
generic Map.mt definition are compiler type parameters, not runtime geometry.

Bindings without `item` become ordinary shared inputs. For example, mapping
ScaleLength with `{length: inputs.length, factor: item}` exposes a connectable
Length input and a List<Real> items input. Mixed item/external expressions must
be separated into shared bindings or reusable MT methods; the compiler rejects
an unresolved external reference inside a per-item expression.

## Node authoring and durable source

- Drag Map or Count from the library. Map can also be added with the Node toolbar
  **Add collection Map** button.
- Choose an MT method and item type, set the ordered input and input bindings,
  then **Apply to MT draft**. Invalid contracts are rejected before applying.
- Select a collection component and choose **Edit collection bindings** to change
  the method, item type, items or per-item formulas. Shared inputs and list outputs
  use the existing typed connection controls and canvas wiring.
- Save persists the MT file. Reload reconstructs the same types, bindings and
  graph from that source. There is no additional canvas model or generated Map
  class saved to disk.

The compiler creates bounded, deterministic specialized contracts in the temporary
catalogue. Their IDs/classes are never emitted to MT. Unbound formal template
inputs get derived input nodes so CircularSections can be inspected and edited
without inventing default stations; evaluation honestly reports the unbound input.
Collection nodes use the ordinary method-card/port/connection palette. Remaining
inline expression definition graphs use that palette too and explicitly identify
their source-only editing boundary.

The browser check created `uiProof` from the Node toolbar, changed its factor to
`item * item`, and connected its items input to `fractions.quotient`. Source showed:

```mt
module Collections.Map uiProof {
  items = geometry.fractions.quotient;
  itemType = Real;
  method = Collections.ScaleLength;
  bindings = {factor: (item * item), length: 2.0 m};
};
```

That browser draft was discarded without saving a library change. Save/reload
tests use temporary copies of the library instead.

## B1 changes and native geometry

LinearStations now contains ordinary module calls for Range, SubtractInteger,
four Maps, StationPairs and Count. The radius factor is composed from ScaleAngle,
Sin, MultiplyReal and AddReal in Math/SinusoidalFactor.mt. CircularSections uses
the library Map to invoke the existing three-node CircularSection class.

VariablePipe now connects `LinearStations.stations` directly to SortStations,
removes its duplicate StationPairs call, counts the resulting ordered records,
and uses explicit `loft.surface` for the skin. Its redundant geometry output and
legacy compositePointLine marker are removed. Its top-level body still contains
five module calls. Compiled internals are a fixed 15 recipe methods for the B1
instance, not one recipe/canvas node for every generated circle.

The default seven-station model still produces a valid Open CASCADE open ruled
shell with six faces and area **63.33773628762535 m²**. The 12-station benchmark
proof still produces 11 faces, **31.483704719924475 m²**, and a native BRep that
reloads as valid; its independent frustum-area result is 31.48370471992447 m².
The backend constructs/tessellates supplied circles; MT chooses their positions,
radii, normals, ordering and ruled/open options. Three.js displays the mesh.

## Evidence

- Focused backend suite: **84 cases, 80 passed, four intentional B2–B5 skips**.
  `output/collection-components-tests-final.log`.
- Frontend ports/selection/layout/collection authoring helpers: **29 passed**.
  `output/collection-components-ui-tests.log`.
- Production build passed. Existing upstream use-client and bundle-size warnings
  remain. `output/collection-components-build-final.log`.
- `library_language_audit.py` now checks **59 Collections/Geometry/Math files**:
  zero language errors and zero catalogue problems. The original interface and
  unsupported geometry declarations remain included.
- `verify_b1.py`: native shape, area, tessellation and BRep export/reload passed.
  `output/collection-components-native-proof.log`.
- Browser: component creation, per-item edit, typed input reconnection and actual
  MT source projection verified. The binding dialog also fits a 390×844 mobile
  viewport without horizontal clipping. Local screenshots are in `output/collection-components-*.png`.
- The source-backed removal check also passed after adding the new deletion
  assertion to the existing Map creation test: `output/collection-components-delete-check.log`.
- Three targeted KG checks passed after checking individual Map binding fields:
  `output/collection-components-kg-check.log`. Mapped item calls also remain visible
  in the inspector trace when their instance paths start with an indexed Map call.

The broader repository suite was not claimed green. The preceding audit recorded
three failures and 17 errors in its additional 92-case baseline run; this change
does not assert those unrelated failures are resolved.

Function evidence: `mt_collection_components.specialize/specialize_calls` closes
generic contracts; `collection_callable` rejects unsupported legacy bodies;
`mt_compute.ComputeRuntime.call` implements bounded ordered invocation;
`mt_model_source.model_source` writes ordinary public library calls;
`studio_collection_editing.edit_collection_call` validates unsaved source patches;
`CollectionCallEditor.jsx` supplies Node authoring. KG extraction indexes binding
record fields and method references; its version is bumped to invalidate stale indexes.

## Remaining boundaries and immediate follow-up

- Supported mapped targets are the bounded interpreter primitives and direct MT
  bodies composed from supported calls. Legacy object/property composites such
  as RectangleProfile2 and aircraft templates are not generally callable by Map;
  the picker excludes them rather than promising execution.
- Nested list outputs, trees, shared legacy geometry-object inputs and runtime
  selection of a different method per item are unsupported.
- StationPairs, SortStations and ScaleLength retain MT expressions/checks inside
  their library definitions. Their call instances are editable; arbitrary visual
  authoring of those internal expressions is not implemented. Old inline `map`
  syntax remains readable for compatibility.
- Collection binding editors accept MT expressions in fields; per-item field
  choices are not yet a graphical field-picker. Ordinary list/shared connections
  are available as typed connections.
- A structured collection-call replacement containing comments is rejected to
  preserve those comments; Source editing remains available. Comments elsewhere
  in the document survive the patch.
- No additional geometry operations, wall thickness, capped pipe solids or B2–B5
  models were implemented. Numerical Rhino/GH comparison remains pending.

The immediate next authoring improvement is typed field selection inside the Map
binding editor, followed by a reusable collection/record construction component
to make StationPairs' internal composition visually editable too.
