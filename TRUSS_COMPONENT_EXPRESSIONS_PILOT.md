# Truss: components and expressions pilot

2026-10-28. Local branch `codex/grasshopper-benchmarks`. Nothing committed or pushed.

## What to open

Run MT Studio at http://127.0.0.1:3033/. Search the library for `B2SimpleTruss`,
then open **library / Truss**, rather than the parent B2SimpleTruss assembly.
The exact file is `model_library/User Library/B2SimpleTruss/library/Truss.mt`.

The parent assembly remains the existing caller. Other benchmark MTs have not
been migrated. The later component correction adds the reusable Standard Library
`Collections.Lists.Pack3<T>` and uses the existing MultiplyInteger definition.

## Authored structure

Truss now has `methodSignature`, `configuration`, `components`, and `expressions`.
Ten declarations in `components` instantiate actual Standard Library MTs.
`divisions` is MultiplyInteger; `beams` is Pack3<Curve>. Their implementations
remain in actual library MT files. The `expressions` section binds their inputs
and orders the three beams. Geometry and Collections remain library names;
they do not divide this composition into separate execution sections.

```mt
components {
  module Collections.Math.MultiplyInteger divisions;
  module Geometry.Curves.DivideLine divided;
  module Collections.Lists.DispatchPattern<Point> alternating;
  module Geometry.Points.MovePoints upper;
  module Collections.Lists.Pack3<Curve> beams;
  // Other declared components follow in the actual file.
}
expressions {
  divisions.left = inputs.runCount;
  divisions.right = 2;
  divided.baseline = inputs.baseline;
  divided.divisions = divisions.product;
  alternating.items = divided.points;
  alternating.pattern = [true, false];
  upper.points = alternating.unmatched;
  upper.dz = inputs.height;
  beams.first = bottomBeam.curve;
  beams.second = topBeam.curve;
  beams.third = webBeam.curve;
  // Other instances and bindings are in the actual file.
}
```

This excerpt is illustrative; the actual Truss file is complete and executable.
Execution is explicitly Dataflow, with one producer per symbol/input, typed
ports, configured defaults, and cycle detection. Source order tells the story;
the common dependency scheduler determines evaluation order. There is no
general equation solver and no benchmark-specific Python modelling algorithm.

The parser resolves short component/formula references into qualified typed
references in the derived body. Original declaration and binding source spans
are retained. This is compiler name resolution; the source still supplies all
modelling operations and wiring. New sections cannot be mixed with the legacy
geometry/collections blocks in the same class. Existing classes remain readable.

## Two presentations, one source

- **Nodes** presents actual component instances, signature boundaries and
  connections derived from expression bindings. Truss has no `let` declarations
  and no standalone formula cards. Both divisions and beams open real MT files.
- In other definitions, scripted expressions stay in the **Scripted expressions**
  code panel. Dependency paths through that code are dashed and labelled script;
  they are not presented as direct typed value wires or extra MT instances.
  This applies to both compact and detailed component presentations. Loop/branch
  containers and signature boundaries remain explicitly identified as language
  structure rather than MT components.
- **Script** shows the exact section bodies. **Edit expressions script** updates
  the same MT draft. No graph model or translated MT file is saved separately.
- Dragging a compatible output to a component input patches that input's binding
  in `expressions`. Missing optional bindings can be added; blank optional inputs
  in the instance editor remove bindings and restore the configured defaults.
- **Open connection** selects the exact assignment in the Source tab. Component
  source links select the declaration; public output links select the signature.
- **Add MT statement / MT call template** can insert a declared component. The
  template uses LineAlongX, whose defaults make it independently executable.
  Components requiring inputs must be supplied with valid bindings before a
  draft is accepted; this pilot does not add a general incomplete-graph editor.
- Saving persists MT; reopening recompiles the graph and geometry from source.
- Body nodes can now be dragged. Positions use the existing layout state and
  MT `annotation { diagram { place ... } }` persistence, including nested loop
  node identities. Dragging does not change expressions or geometry. Save the
  MT file to persist layout; Undo/Redo also restores layout. Saved positions
  override automatic placement when the graph is rebuilt or resized.
  Layout correction checks: 130 selected backend tests and 31 focused UI tests
  pass, and the production build passes. Browser verification dragged beams,
  exercised Undo/Redo, saved and reopened the MT, and confirmed the persisted
  position. The demonstration layout was restored afterwards. Evidence is in
  `output/body-layout-focused-tests.log`, `output/body-layout-ui-tests.log`,
  `output/body-layout-build.log` and `output/body-layout-reopened.png`.
  Two older DiagramSourceTests still depend on the absent PointLineExample
  fixture noted below; the new tests cover current Truss and MovePoints sources.

## Loops and conditions

Open **upper → Open MT definition** to inspect the existing Standard Library
MovePoints implementation. Its loop contains an actual PointOffset MT instance
and an append statement. Open its **body**, then switch **Nodes / Script** to
inspect the same loop in either representation. **Edit body script** edits the
owning loop statement; it does not invent a new MT class for the language block.
An if/else authored inside that loop produces expandable Then/Else regions.

This pilot does not add an `algorithm` section, top-level imperative loops to
Dataflow compositions, automatic conversion between formula calls and Math MT
instances, or a drag-and-drop toolbox for constructing every control statement.
Existing ordered loops/branches remain in the reusable MTs. Conditions can also
be used as typed conditional value expressions in the new expression bindings.

## Checks for review

1. Open Truss. Expect ten component instances, no formula cards, and class
   input/output boundaries. Every Polyline has an incoming point-list connection.
2. Switch to Script. Read declarations and modelling steps without alternating
   between geometry and collection sections.
3. Change `divisions.right = 2;` to `divisions.right = 3;` in Script, or change
   right to `3` in the divisions instance binding editor.
   Apply the draft. Nodes and 3D should show 25 joint centers and native spheres.
   Undo restores 17. Applying is a draft change; Save persists it.
4. In Nodes, connect **web.results → topBeam.points**. Open the topBeam connection
   source link. It selects `topBeam.points = components.web.results;`. The top
   beam now follows the web path. Undo restores `upper.points`.
5. In upper's instance bindings, set optional `dx` to `1 m`; upper points shift
   along X. Clear it to restore its default. A list-to-scalar or cyclic connection
   is rejected. Removing a required input is rejected.
6. Inspect upper's loop as Nodes and Script. Language blocks are identified as
   such; only PointOffset is an instantiated geometric MT inside the loop.
7. Save a deliberate draft change, reopen, and verify source/graph/3D agree.
8. Open beams. Its three Curve inputs and List<Curve> items output are declared
   by Pack3<Curve>. Rewire first/second/third to change the public beam order;
   list order is authored in MT and survives save/reload. Pack3 preserves repeated
   items. It has exactly three inputs; variadic ports and nested collection ports
   are not part of this implementation.

## Verification evidence

`tests/test_component_expressions.py` exercises name resolution, dependency
ordering, typed condition expressions, duplicate/unknown/output-target/missing
input/type/cycle rejection, exact source spans, LF and CRLF wiring edits,
optional binding insertion/removal, draft isolation, save/reopen equality,
component insertion, section-boundary rejection, loop/if execution and visual
regions, and indexing of actual component declarations and expression targets.
The Truss curves and sphere measurements match the captured pre-refactor B2
geometry: three polylines, 31 segments and 17 native sphere joints at defaults.

Browser verification exercised the script formula edit, 25-joint 3D preview,
an actual wire drag and exact source selection, expanded loop Nodes/Script,
and an unsaved if/else generating visible branch nodes. Demonstration edits
were undone; no demonstration source was saved. Screenshots are in `output/`
with the `truss-expressions-` prefix.

The declared-component correction was also verified in the browser: divisions
opens MultiplyInteger, beams opens Pack3, and Pack3's list-construction `let` is
shown as script between its class boundaries, not an extra component node.
Changing divisions.right to 3 through its node binding editor produced 25 native
joints in 3D. Dragging webBeam.curve to beams.first wrote and selected the exact
statement `beams.first = components.webBeam.curve;`. Both demonstration changes
were undone. Current screenshots use the `truss-declared-components-` prefix.

Current checks are logged in `output/truss-expressions-focused-tests.log`,
`output/truss-expressions-ui-tests.log`, `output/truss-expressions-build.log`,
and `output/truss-expressions-library-audit.json`.
The initial pilot passed 121 backend and 53 UI helper tests. For the declared-node
correction, use `output/truss-declared-components-tests.log`,
`output/truss-declared-components-ui-tests.log`,
`output/truss-declared-components-build.log`, and
`output/truss-declared-components-library-audit.json`. The audit now covers 118
Collections / Geometry MT files with zero errors. All 125 selected backend tests
and 54 UI helper tests pass; the production build passes with its existing size
warning. `tests/test_pack3.py` covers typed packing,
order/repeated items, required inputs, nested-port rejection, real definition
links, and reordering connections through save/reload. No native pack opcode or
Truss-specific Python modelling logic was added.

A broader legacy run is also recorded in `output/truss-expressions-full-tests.log`:
154 tests, 3 failures and 15 errors. That run includes old knowledge/extraction
tests expecting the absent `User Library/Examples/Geometry/01PointAndLine/PointLineExample.mt`
and `house` fixtures, a 59-template standard library, and an earlier rib-frame
matching fixture. Those expectations have not been rewritten to make this pilot
green. The current B2 indexing/source/API tests and new pilot tests are included
in the focused run. Do not describe the entire repository test suite as passing.

## Immediate next step

Review whether Truss reads clearly in both presentations. If accepted, specify
the ordered algorithm boundary and its result contract before migrating Range,
Map, MovePoints or Wall. Keep the migration incremental, preserve benchmark
geometry and source round-trips, and fix the outdated legacy test fixtures as
separate maintenance work. ThreeSectionWingLoft remains paused.
