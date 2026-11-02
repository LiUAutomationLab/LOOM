# One executable MT algorithm body

Current update: [direct module declarations and performance fixes](MT_DIRECT_MODULES_AND_PERFORMANCE.md).
The implementation below records the earlier delivery; components wrappers have
now been removed from the canonical Standard Library and B2–B5 compositions.


Follow-up: `User Library/B2SimpleTruss/library/Truss.mt` now also uses
`components` + `algorithm`. Its former Dataflow descriptor was removed; all ten
MT instances, public outputs, geometry and eleven saved node positions are
preserved. Only this User Library file was migrated in the follow-up. Statements
below about all 30 User files remaining unchanged describe the initial delivery.
Follow-up validation: 56 Truss, high-level modelling, layout, unified-algorithm
and language-contract tests passed (`output/truss-unified-regression.log`). The
running Studio API also reports `components` + `algorithm`, three native beam
curves and seventeen native joints. Other User Library byte hashes are unchanged.

2026-10-29, local `codex/grasshopper-benchmarks`. This is implemented, not a proposal.

All **103 executable-form Standard Library MTs** now use one `algorithm` body.
The other **32 files** remain 16 interfaces and 16 domain declarations. Their
source bytes are unchanged. All 30 User Library MTs were outside the initial
migration. The Truss follow-up above changes only that file; the other 29 remain
unchanged, and all saved Truss positions are preserved. No commit or push was performed.

## Source structure and execution

`methodSignature` declares public inputs and outputs; `configuration` declares
parameter defaults/requirements. `components` declares actual reusable MT instances.
Library folder names do not determine execution phases.

There is one executable body form:

```mt
components {
  module Collections.Outputs.IntegerListOutput output;
}
algorithm {
  output.value = algorithm.results;
  let List<Integer> results = [];
  for each i in range(3) {
    append i to results;
  }
}
```

`output.value = ...` binds a declared component input. Its source position is not
an imperative assignment time. It resolves by dependency and consumes `[0,1,2]`
after the loop. Component calls can therefore be wired in either textual order.

Procedural statements retain their order: a `let Integer before = count(results);`
between the initialization and loop would evaluate to zero. A procedural use
before a later `let` cannot be satisfied by silently reordering those statements.
The planner rejects cycles, including a loop reading a component that itself
needs the list produced by that loop.

Local `components` blocks can appear inside an algorithm, loop or branch. Their
bindings are written directly in that lexical region; no nested `expressions`
wrapper is required. Each binding targets one component declared in the same
region. Loops instantiate local modules per item; branch-local modules execute
only in the selected branch. Type checking still checks both branches and empty
loop bodies. The planner schedules declared components; it does not implement
an on-demand lazy execution model or a general equation solver.

The implementation remains in MT:

- [Map](<model_library/Standard Library/Collections/Map.mt>) binds its input node,
  initializes `results`, invokes the selected typed MT per item, appends each
  result, and binds the output node directly in the same algorithm.
- [Range](<model_library/Standard Library/Collections/Range.mt>) declares six real
  MT instances and connects them in one algorithm. Its arithmetic still lives
  in [AffineIntegers](<model_library/Standard Library/Collections/AffineIntegers.mt>).
- [MultiplyInteger](<model_library/Standard Library/Collections/Math/MultiplyInteger.mt>)
  has an ordinary MT arithmetic expression in its algorithm.
- [MovePoints](<model_library/Standard Library/Geometry/02Points/MovePoints.mt>)
  declares a local PointOffset component inside the loop and directly binds it
  from each loop item.
- [CircularSection](<model_library/Standard Library/Geometry/05Profiles/CircularSection.mt>)
  retains its three actual point/plane/circle MT instances.

## Explicit backend boundary

[Sphere](<model_library/Standard Library/Geometry/06Solids/Sphere.mt>) now uses:

```mt
algorithm {
  operation sphere;
  arguments {
    center = inputs.center;
    radius = inputs.radius;
  }
}
```

There is no `primitive` body. `implementation Primitive` may remain descriptor
metadata identifying a backend boundary. It does not hide another executable
block. Known backend arguments must use the declared direct input routing;
modelling formulas belong in an MT caller or component binding. A backend body
cannot also contain scripted statements; compose a backend MT when additional
calculations are needed. The native kernel implementation remains in the backend.

Changing syntax does not implement missing geometry. Existing definition-only
operations, partial support, the bounded B1 open ruled shell, and RectangleProfile2's
descriptive Profile warning retain their previous capability boundaries. No new
smooth loft, arbitrary surface, Boolean or native planar face is claimed.

## Nodes, source and indexing

The node modeller remains a projection of the MT declarations. Bindings create
wires; scripted expressions remain inspectable/editable source and dependency
paths. Loop/branch boundaries remain labelled language constructs rather than
invented MT library classes. Unified algorithms accept forward typed connections
and reject cycles. Existing declaration-only node dragging still writes MT diagram
annotations. There is no second canvas model.

```text
saved .mt -> parser/catalogue -> typed dependency + procedure plan -> evaluator
    |                                      |                         |
    +-> rebuildable SQLite/KG              +-> source-backed graph   +-> 3D

node/configure/source edit -> unsaved MT draft -> same parse/plan/evaluate path
                                |
                                +-> Save -> .mt -> reparse on reopen
```

Binding edits patch their actual algorithm source spans. Optional bindings are
inserted into the same region. Local index references resolve to the lexical loop
item or declared component. Saved and draft paths share the parser/evaluator;
source offsets retain their actual newline/comment widths.

## Implementation and verification

- `mt_descriptor.py::Parser` reads direct bindings, local declarations and explicit
  backend algorithms. `mt_algorithm.py::finish_algorithm` attaches bindings to
  lexical declarations; `ordered_algorithm` plans component calls and ordered
  procedure barriers. Neither contains model-specific construction logic.
- `kg2_methods.py::parse_mt` classifies scripted and backend algorithms and retains
  runtime support status. `mt_dataflow.py::ordered_body` routes unified bodies to
  the planner. The existing `ComputeRuntime` interprets the resulting statements.
- `studio_body_editing.py`, `mt_control_graph.py`, `ui/src/mtInstanceGraph.js`,
  and `mt_index_extract.py` preserve source edits, graph connections and lexical
  index resolution. Catalogue/index versions were bumped to rebuild stale data.
- `unify_mt_algorithms.py` migrates Standard Library files only. It preserves
  public names/types/defaults, arithmetic, operation/argument contracts, editor
  metadata and diagram coordinates. A second dry run changes zero files.
- `tests/fixtures/standard_library_pre_unified.zip` contains the exact prior
  Standard Library sources for comparison. Legacy `expressions`, local wrappers,
  `primitive`, geometry/collections forms and saved User projects remain readable.
- `tests/test_unified_algorithm.py` checks forward wiring, cycles, completed
  accumulations versus procedural snapshots, lexical calls, empty lists, invalid
  units/scopes, backend geometry equivalence, unsupported operations, all 135
  source contracts, migration idempotence, diagram coordinates, draft/save/reload,
  loop graph edits and SQLite resolution.

Final verification:

| Check | Result |
|---|---|
| Affected backend regression group | **197/197 passed**, including the final 9 unified-algorithm tests |
| UI helper tests | **57/57 passed**, including completed loop-list forward wiring/cycle rejection |
| Frontend production build | Passed; existing bundle-size warning remains |
| Language audit | 118 Collections/Geometry files, **zero errors** |
| Library catalogue | Zero parse problems; all public port/type/support comparisons pass |
| Migration repeat | Zero further file changes |
| User Library byte hashes | All 30 unchanged |
| Full Python suite snapshot | **407 run: 358 passed, 3 skipped, 8 failures, 38 errors** |

The full run retains 45 exact failing test IDs/results from the earlier migration
baseline, mainly older matching/reuse/chat/extraction workflows and missing example
fixtures. One additional localhost PUT test aborted with WinError 10053; it passed
on an isolated rerun, along with the source-read test. The previously failing
PointXYZ source-read/newline test now passes. The full suite is **not green**.
The full-suite snapshot preceded the final insertion/defaulted-port test; that
test and final editor changes are covered in the 197-test final regression group.
See `output/unified-algorithm-summary.json`, `unified-algorithm-full-suite.log`,
`unified-algorithm-regression-final.log`, `unified-algorithm-http-recheck.log`,
and `unified-algorithm-ui-tests.log` under `output/`.

Browser checks on the restarted Studio at <http://127.0.0.1:3033/> verified Map's
saved single-body source, CircularSection's three connected MT instances, and
MovePoints' actual PointOffset instance inside its loop. A circle binding edit
changed `circle.radius` directly in `algorithm`; the temporary draft was undone.
B1 rendered a valid Open CASCADE open ruled shell: seven sections/six faces,
area 63.3377 m². A draft count of five produced five sections/four faces, area
63.2826 m². This temporary edit was also undone. Original MT files were not saved
from the browser. Screenshots are under `output/unified-algorithm-*.png`.
The final rebuilt UI also inserted a real Collections.Logic.Not instance using
the MT call template: a local `components` declaration followed by
`negated.value = false;`, with no expression wrapper. The new node appeared
after validation, and the temporary insertion was undone. The final browser
state contains the original three CircularSection component instances.

## What to test in Studio

1. Open Standard Library → Collections → Map → Source. Confirm one algorithm,
   direct input/output bindings, and the explicit per-item loop. Range should
   show one wiring algorithm; Sphere should show one explicit backend algorithm.
2. Open CircularSection → Node modeller. Confirm its three actual component
   nodes and point/plane/circle connections. Edit a binding and confirm the MT
   draft changes. Save only intentional changes; reopen to check persistence.
3. Open MovePoints → Node modeller → Implementation view → loop body. Confirm
   its real PointOffset node and direct per-item bindings. A scripted expression
   is source code, not an additional invented component.
4. Open B1VariableThicknessPipe; alter a parameter and inspect the native mesh.
   Changing count from 7 to 5 should change the shell from 6 to 4 faces. Undo
   temporary edits. Existing User source may retain compatibility section names.

After these checks, normalize User Library projects only as a separate explicit
source migration. Repair the older workflow regression failures before expanding
B3 structured collection support. ThreeSectionWingLoft remains paused.
