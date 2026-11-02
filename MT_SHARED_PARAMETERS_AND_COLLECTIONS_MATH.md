# Shared MT parameter controls and Collections math

2026-10-27. Local branch `codex/grasshopper-benchmarks`. This is the current implementation report, following `MT_GENERIC_MAP_CONFIGURATION.md`. Changes are uncommitted; no publishing was attempted.

## Delivered behavior

Collection input MT instances, Configure, and the 3D inspector now use one `ParameterControl` renderer and the same source-edit transaction. Scalar fields commit on Enter or blur; Escape cancels the uncommitted field edit. Station lists have typed record tables, explicit row addition, removal and reordering, and an advanced MT-expression view. The 3D inspector presents record fields vertically and focuses the authored row of a selected generated profile when provenance can identify it unambiguously.

Input definitions live in `model_library/Standard Library/Collections/Inputs`. IntegerInput, RealInput, RatioInput, LengthInput, AngleInput, generic ListInput, and existing concrete list inputs explicitly declare matching value inputs and outputs. Their descriptor contains `role ParameterInput;`. The catalogue checks that role against the public contract; the canvas reads the role rather than inventing a component from an editor widget.

The input MT owns the typed pass-through contract and its reusable default. A containing model's configuration supplies its particular defaults and domains. Editing its input instance follows the actual binding:

| Binding | Behavior |
|---|---|
| `inputs.count` exported from `configuration.count` | Patch that containing model's configuration default |
| `configuration.count` | Patch that configuration default |
| Explicit instance literal | Patch only that instance's value binding |
| Connected output or calculated expression | Show it as driven; editing requires going to the upstream source or explicit advanced binding editor |
| Symbolic generic type | Inspectable; configure after binding the type arguments |
| Required/unbound parameter | Show required state; an explicit default may be authored in the advanced editor |

Computed fields within record literals are also marked driven and cannot be overwritten through the simple cell editor. The advanced MT expression remains available for deliberate source changes.

No edit of a containing instance silently changes the reusable input MT file. No browser control, geometry mesh, canvas graph or SQLite row is a second durable model.

## Source and evaluation path

```mermaid
flowchart LR
  MT[Saved MT file] --> Draft[Current MT draft]
  Node[Actual input MT instance control] --> Edit[Resolve source binding]
  Configure[Configure control] --> Edit
  Three[3D parameter control] --> Edit
  Edit --> Patch[Validated source-span patch]
  Patch --> Draft
  Draft --> Compile[Parse / types / domains / runtime]
  Compile --> Views[Node values and parameter controls]
  Compile --> Geometry[Evaluated geometry / 3D preview]
  Draft -->|Explicit Save with content-hash check| MT
  MT --> Callers[Other callers on reopening]
  MT --> KG[Derived catalogue / SQLite / KG]
```

`studio_configuration.edit_configuration` handles configuration edits. `studio_parameter_controls.edit_input_control` resolves the current node's binding again on the server before choosing a configuration or instance patch. Cell edits patch a single expression span, preserving neighboring units and comments. Row moves preserve authored record expressions; row insertion requires an explicit MT record rather than JavaScript-generated modelling defaults.

Numeric domains and units are checked on the source-edit path. Invalid edits return an error without replacing the valid draft. A workspace-wide parameter transaction prevents competing control edits and rejects a response if the source/file changed while it ran. Save is disabled during that transaction. `useModelEditing.acceptDraft` accepts the already-validated workspace directly, records Undo history, and avoids an additional parse request for every successful parameter edit. The existing 3D request cancellation ignores superseded results. Full dependency-based evaluation caching is not implemented.

Undo/Redo also locks parameter editing until the restored source's projections have refreshed, and ignores superseded restore responses. This prevents controls from briefly editing stale row metadata during a source restore.

The node graph measures editor heights and reserves space between components. Its positions remain a derived presentation. The browser check caught an initialization-order error during that layout change; it was corrected and the final graph was rechecked before handoff.

## Geometry provenance

`generated_parameter_origins` traces root output dependencies and compares actual invocation `source_item` records with directly authored configured records. It does not assume output index equals input row. A reverse-order Map test proves selected output rows still locate input rows 2, 1, 0 correctly. Ambiguous or computed origins do not receive an invented editable row. Dependency reporting through composed methods is conservative; it is not symbolic differentiation or an inverse geometry solver.

`geometrySelection.js` also follows value-port connections and composite parents instead of exposing every numeric parameter for every generated element. Directly authored station records can be edited through their source row. Formula-generated B1 stations continue to be controlled by the authored count/length/radius/variation law. There is no silent per-station override or guessed reverse calculation. Geometric drag handles are not implemented.

## Math and typed callable context

General math now lives in `Standard Library/Collections/Math`:

- AddReal, MultiplyReal, SubtractInteger, DivideInteger, ScaleAngle, ScaleLength and Sin.
- SinusoidalFactor, whose composed radius law remains explicit MT.
- FractionAtIndex, ScaleLengthItem and SinusoidalFactorItem, which adapt item/context methods for mapping.

Their computations and module composition are in `collections {}`. Arithmetic is authored as expressions in MT; sine uses the existing angle-aware `sin` language intrinsic. These files contain no Python-dispatched modelling operation and no geometry frames. Workspace references/tests were migrated from `Math.*` and `Collections.ScaleLength` to `Collections.Math.*`. External files using the old namespaces need that explicit migration; no hidden compatibility alias was introduced.

The method type system now supports `Method<Item,Context,Result>` in addition to unary `Method<Item,Result>`. The expression `bind(method, context)` validates and captures one context value, returning a unary callable. `invoke` still performs one checked call. Map's traversal and gathering remain in the existing Map MT comprehension.

LinearStations now contains, for example:

```mt
module Collections.Map<Integer, Real> fractions {
  items = collections.indices.values;
  method = bind(Collections.Math.FractionAtIndex, collections.steps.difference);
};
module Collections.Map<Real, Length> positions {
  items = collections.fractions.results;
  method = bind(Collections.Math.ScaleLengthItem, collections.lengthInput.value);
};
```

Its count, length, radius and variation pass through actual input MT instances. All four former LegacyMap calls now use the same generic Map. The public station/position/radius/count outputs remain unchanged. `CountItems<T>.mt` provides an MT-authored count through the generic count intrinsic. No installed MT caller currently instantiates LegacyMap; the definition, old Count specialization and explicitly labeled legacy creation editor remain as compatibility paths. They have not been claimed deleted.

KG extraction records BoundMethod elements, selected adapter definitions, and explicit context bindings. The index version was advanced so derived records rebuild. The catalogue uses existing qualified class names during lookup to avoid repeated filesystem resolution during invocation.

## Verification

- Selected Python regression: **126 tests, 122 passed, four B2–B5 acceptance tests skipped**. Log: `output/shared-parameters-tests-final.log`.
- UI helper tests: **40 passed**. Log: `output/shared-parameters-ui-tests.log`.
- Production build passed with the existing bundle-size warning. Log: `output/shared-parameters-build.log`.
- The library language audit covers 80 Collections/Geometry definitions, including relocated math, with no audit errors.
- Source tests cover identical configuration/node edits, domains, dimensions, required inputs, instance literals, driven-input protection, record-field comments and units, row operations, copied-library save/reopen, and the exact HTTP preview payload.
- Geometry tests verify that math/context migration preserves B1's valid six-face Open CASCADE shell, baseline area **63.33773628762535 m²**, and that saved MT law/adapter changes still change native geometry. B1 remains an open ruled shell, not a solid or wall-thickness pipe; Rhino/GH numerical equivalence is not established.
- Browser checks confirmed Range node count 4 → `[0,1,2,3]` → Configure count 4 → source default 4; Configure station-radius edits reflected in 3D; 3D edits reflected in Configure/source; selected-row provenance; and Undo restoring original source and geometry. The final input layout was rechecked after the initialization fix.
- Desktop and 390×844 mobile views render the curves and shared record controls. The mobile inspector is scrollable. Temporary viewport overrides were reset. Demonstration edits were undone without saving.

Screenshots: `output/shared-range-node-edit.png`, `output/shared-station-configure.png`, `output/shared-station-3d-editor.png`, `output/shared-station-mobile.png`.

The existing three MT benchmarks and ConceptAircraft regressions remain in the selected suite. The benchmark set is still eight; the small Map examples are language proofs. This is not a full-repository test claim; wider knowledge tests have historical missing-fixture/stale-count issues described in earlier reports.

## What to check now

1. Reload `http://127.0.0.1:3033/` to load the latest UI.
2. Open Range → Node; edit count on the actual countInput instance, press Enter, inspect the class result, Configure and Source. Try a fractional or negative count and confirm rejection. Undo.
3. Open StationProfileMapExample → Configure; edit row 1 radius from 1.5 m to 2 m and press Enter. Check the middle circle in 3D. Select profiles 1, edit its selected row in the inspector, and verify the same value in Configure and Source. Undo.
4. Test row order/removal/addition, then Undo. Addition takes an explicit record such as `{index:40, position:8 m, radius:1 m, normal:[1,0,0]}`. Required bindings and raw expressions remain in the advanced section.
5. Inspect Collections/Math and LinearStations source. Their calculations/captured parameters should be visible in MT. Check B1 still renders a valid six-face shell.
6. For persistence, save only an intentional test model change and reopen it; restore and save the original if you changed a reusable dependency.

## Remaining scope and recommended next step

2026-10-27 follow-up: [readable loops and RibFrameCollections](RIBFRAME_COLLECTIONS_IMPLEMENTATION.md)
implements the subsequently agreed loop syntax and first independent benchmark. The record-schema
work below remains pending; it was not required to construct this frame from explicit Point/Line ports.

Record schemas (including Station field definitions) remain interpreter-defined. The table renderer reads those existing schemas; this work does not pretend they were moved into MT. The immediate next language step is an explicit, reviewed MT record-schema contract in the library, so record fields, units and constraints can drive both validation and the shared editor from MT declarations.

After that, add generic Map creation/type-argument/bound-method authoring in the canvas and retire the legacy creation path when migration tests cover existing users. Generic calls and bound context can currently be authored/edited in source and instance binding editors. Nested list ports, arbitrary multi-argument partial application, geometric drag handles, and full dependency caching remain unsupported. B2–B5 have not been started.
