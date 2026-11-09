# MT library structure contract


## Current contract — 2026-11-06

The production Standard Library uses **one executable `algorithm` body**, with
explicit `methodSignature`, `configuration`, and actual `module` instances
declared directly inside `algorithm`, including within loops and branches.
Component input assignments are dependency-resolved bindings; `let`, `for each`,
`if`, `append`, and `check` remain ordered statements. A component consuming an
accumulated list waits for its last writer in the current lexical region.

Native boundaries use `algorithm { operation sphere; arguments { ... } }`.
The operation and its allowed argument routing are explicit. An unknown or
unsupported backend remains definition-only. Native calls cannot be mixed with
procedural statements inside the same definition; compose a backend MT instead.
`implementation Primitive` is optional descriptor metadata, not a second body.

Production executable-form Standard Library files use that contract. This does
not establish full runtime support for every declaration: interfaces and domain
declarations remain non-executable. SplineWing and the active benchmarks use
direct module declarations too. Legacy split forms remain readable for
compatibility; older counts and migration checkpoints are historical below.

Within `algorithm`, references use local names and enclosing lexical scopes:
`wing.solid`, `stationSpacing`, and `rib.solid`. Public source mappings in
`methodSignature` remain qualified, for example `source algorithm.wing.solid`.
Keep the explicit interfaces `inputs.*`, `outputs.*`, and `configuration.*`
where appropriate. Use an explicit `algorithm.*` path inside the body only
when it is necessary to distinguish a root declaration from a shadowing local
name. This is an authoring convention, not removal of qualified-path support.
Diagram annotations keep their full stable node IDs.

The [local-reference audit](LOCAL_REFERENCE_STYLE_AUDIT.md) records the library
cleanup and semantic-equivalence checks. `mt_reference_style.py` checks the
entire Standard Library and SplineWing project without rewriting comments,
strings, public mappings or diagram annotations.

See [implementation, semantics, code and test evidence](MT_UNIFIED_ALGORITHM.md).
The six earlier structure fixtures intentionally retain split forms to exercise
backward compatibility. `validate_structure` accepts those fixtures; the production
unified-body rule is separately asserted for every Standard Library file by
`tests/test_unified_algorithm.py`.

## Historical split-body proposal and migration evidence

**The remainder records the previous checkpoint. Its proposed separate
`expressions`/`algorithm`/`primitive` modes have been superseded by the contract above.**

2026-10-28. Local `codex/grasshopper-benchmarks`. **The production migration is
now implemented for all 135 Standard Library files.** See the
[migration report and current test evidence](MT_STANDARD_LIBRARY_MIGRATION.md).
This page records the contract and the earlier prototype checkpoint. The six
original contract fixtures remain regression tests, outside the application's
library. The production source files are now the migrated definitions.

## What the inventory actually found

The saved library contains 165 MT files: 135 Standard Library and 30 User Library.
At the inventory checkpoint, all 135 Standard Library files used the earlier
domain section layout. The regenerated inventory now reports 135 canonical files.
Truss is a canonical-structure User Library composition; it does not establish
that the rest of the library has already been normalized.

| Current Standard Library role | Files | Migration direction |
|---|---:|---|
| Expression implementation | 37 | `expressions`, with explicit Dataflow execution |
| Composition | 20 | `components` plus `expressions` |
| Ordered algorithm | 13 | `algorithm`, with explicit Ordered execution |
| Primitive operation declaration | 33 | `primitive`, after preserving/verifying its intrinsic contract |
| Interface | 16 | Preserve its connection/data contract; do not invent executable behaviour |
| Other domain declaration | 16 | Preserve analysis/engineering declarations; review separately |

StructuralAttachmentInterface is now correctly classified as an interface;
the prototype inventory originally counted 15 interfaces and 17 domain declarations.

There are no unresolved static class dependencies or static dependency cycles
in this inventory. Dynamic Method inputs are flagged, rather than guessed as
static dependencies. Catalogue support declarations include 16 definition-only
methods and 3 partially supported methods; neither category becomes executable
merely by changing its source sections. Native backend requirements remain
explicit. These counts describe declared capability, not a run of every MT.

There are 15 simple pass-through adapters, including 10 definitions carrying the
ParameterInput editor role. Do not remove these mechanically: their authoring
metadata may provide UI behaviour even when their value calculation is trivial.
Likewise, LegacyMap/Count specialization protocols require compatibility review.

See [the complete per-file inventory and dependency batches](MT_LIBRARY_STRUCTURE_INVENTORY.md)
and [machine-readable source hashes, ports, dependencies and flags](MT_LIBRARY_STRUCTURE_INVENTORY.json).
Reproduce them with:

```powershell
.venv/Scripts/python.exe -B library_structure_inventory.py
```

The inventory reads and parses files; it neither rewrites nor executes them.
An edge means a static MT reference, not proof that a geometric result exists.

## Shared facade, different implementation roles

Every executable canonical MT has an explicit `methodSignature`. Every public
value input maps to a matching typed `configuration` parameter, with a default
or a required caller binding. Private configuration parameters remain possible.
Public outputs are explicit; internal instances do not become public ports.
Annotations hold presentation/editor hints and diagram layout.

The parser/catalogue now recognizes the following executable body forms. A
class chooses one form. It cannot mix canonical forms with legacy
geometry/collections sections, nor combine a top-level algorithm with a
top-level Dataflow composition. This prevents ambiguous execution ordering.
No general Modelica-style equation solver is introduced.

### 1. Expression implementation

[Executable MultiplyInteger fixture](tests/fixtures/mt_structure/MultiplyInteger.mt):

```mt
descriptor { execution Dataflow; }
methodSignature {
  value Integer left source configuration.left;
  value Integer right source configuration.right;
  output Integer product source expressions.product;
}
configuration {
  parameter Integer left required;
  parameter Integer right required;
}
expressions {
  let Integer product = inputs.left * inputs.right;
}
```

No empty components or geometry sections are required. The expression remains
MT source; its interpreter implements ordinary language arithmetic. It is not
automatically promoted into an invented component node.

### 2. Declarative composition

[Executable Range fixture](tests/fixtures/mt_structure/Range.mt) declares actual
IndexSequence and AffineIntegers instances in `components`, then binds their
inputs in `expressions`. Public values and domains remain start=0, step=1,
count=7 with count in [0,4096]. The fixture removes Range's input/output
pass-through calls while preserving its public values; removal of those calls
is an explicit implementation change, not an assertion that the original trace
was identical. The shared called MTs retain their existing source for this proof.

The existing production Truss demonstrates the same structure. Components can
come from Geometry or Collections; those are library locations, not execution
phases. Dependency order determines execution. Duplicate producers, unknown
ports, incompatible types and cycles are rejected.

### 3. Ordered algorithm

[Executable Map fixture](tests/fixtures/mt_structure/Map.mt):

```mt
descriptor { execution Ordered; }
algorithm {
  let List<R> results = [];
  for each item in inputs.items {
    let R result = invoke(inputs.method,item);
    append result to results;
  }
}
```

Its signature maps results to `algorithm.results`. The full fixture declares
the typed static Method<T,R> input and configuration. Map itself owns traversal,
ordering and accumulation. Python does not contain an item-generation or
geometry law selected by this class's name.

Algorithms execute statements in order. Loops preserve ordered input iteration;
if/else executes only the selected branch. Append may update a locally owned
list, not a caller input. Existing bounds and unit/type checks still apply.

When an algorithm constructs MT instances, it declares them in a local component
group, rather than using an anonymous Python implementation. The
[MovePoints fixture](tests/fixtures/mt_structure/MovePoints.mt) contains:

```mt
for each point in inputs.points {
  components {
    module Geometry.Points.PointOffset movedPoint;
  }
  expressions {
    movedPoint.referencePoint = point;
    movedPoint.dx = inputs.dx;
    movedPoint.dy = inputs.dy;
    movedPoint.dz = inputs.dz;
  }
  append movedPoint.point to moved;
}
```

The adjacent local `components`/`expressions` pair is one declarative group
within the surrounding ordered algorithm. Its own calls/immutable expressions
are dependency-ordered locally; it does not reorder the surrounding loop,
condition, or append statements. Its declarations are instantiated in the
current iteration/branch and do not escape that scope. The loop's accumulated
result does escape through its explicit public output mapping.

The compiler lowers this generic syntax to the existing typed body statements.
Original declaration, input-binding, loop and branch source spans survive.
There is no special MovePoints/Truss/Station class-name branch. Repeated
PointOffset runtime paths remain the same as the legacy MovePoints paths in
the contract tests. Local graph connections patch their local expressions block.

This first contract does not support multiple named algorithm result blocks in
one Dataflow class. Use an explicitly instantiated reusable algorithm MT when
a composition needs an ordered calculation. There is no implicit conversion of
cycles into a solver, silent flattening, or variadic/nested-list port extension.

### 4. Primitive declaration

[Executable PointXYZ fixture](tests/fixtures/mt_structure/PointXYZ.mt) and
[Sphere fixture](tests/fixtures/mt_structure/Sphere.mt) explicitly select an
existing intrinsic and route its inputs:

```mt
primitive {
  operation sphere;
  arguments {
    center = inputs.center;
    radius = inputs.radius;
  }
}
```

The signature declares the native result name (`solid: Solid` for Sphere).
No redundant local identity-frame declaration is needed: positioning is supplied
through the primitive's typed inputs. Known intrinsic signatures and argument
routes are checked by the actual catalogue parser. Moving a modelling formula
into an ignored primitive argument is rejected; put the formula on a caller
binding or inside an MT expression implementation instead.

This is a deliberate abstraction boundary. The geometry backend implements
native construction; MT selects and configures it. This contract does not move
kernel algorithms into MT, invent a replacement CAD kernel, or expand native
operation support. An unknown operation remains definition-only and fails
evaluation instead of returning a plausible geometry result.

### 5. Interfaces and domain declarations

The 16 interfaces now use explicit role Interface and a `contract` section.
The 16 domain definitions use role Declaration and preserve their existing
engineering/configuration/mock implementation sections. The structure checker
recognizes these non-executable roles. CurveInterface declares a connection
contract; FEMAnalysis retains a mock request. Neither establishes executable
CAD/analysis behavior. Domain equations and physical units outside the geometry
interpreter remain descriptive and indexed from their original source.

RectangleProfile2 also uses `declarations` for its profile data record alongside
components, expressions and constraints. Data records are not component nodes.
Its existing composite compiler remains the geometry-record adapter.

## Concrete implementation and evidence

- `mt_structure_contract.py::validate_structure` checks canonical role/facade
  structure using the real parser. With a catalogue it also runs typed body
  validation. It is not an independent evaluator.
- `mt_descriptor.py::Parser` parses algorithm/primitive forms and explicit local
  component groups; `mt_component_sections.py` retains real binding source spans.
- `kg2_methods.py::parse_mt` reads **top-level** modes, so local component groups
  cannot be mistaken for an additional top-level composition. Known primitives
  require explicit argument routing.
- The existing `mt_iteration`, `mt_compute`, `mt_control_graph` and body source
  editors handle the new algorithm scope. Local wiring remains an MT source patch.
- SQLite/KG extraction resolves local instance inputs to the actual loop item
  and MT declaration. It does not turn script variables or blocks into MT classes.
- `tests/test_library_structure_contract.py` tests all four executable roles,
  legacy/canonical output equivalence, caller overrides, generic typed Map order,
  empty lists, PointOffset identity, PointXYZ coordinates, native sphere bounds/
  volume/closure, scope, conditions, invalid contracts, source edits, save/reload,
  layout annotations, SQL resolution and missing-backend honesty.
- Tests hash production MT files to ensure the contract fixtures do not rewrite
  them. Another layout test now preserves existing user-authored placements
  rather than assuming the example has no saved diagram annotations.

The existing library-language audit remains a compatibility/sanity check. Its
zero errors do **not** mean that the Standard Library is already canonical.
Geometry equivalence here means the tested measurements and ordering, not a
Rhino/GH numerical equivalence claim or complete support for all library classes.

## Migration sequence and follow-up

The Standard Library batches below have now been implemented. User Library
project normalization and the later B3 capability work remain follow-up work;
see the migration report for the exact boundary and remaining workflow failures.

First triage the broader regression outcomes documented below, especially the
local-frame/composite constraint failure and renamed-class lookup. Establish
the relevant compatibility baseline before changing production library bodies.

1. Merge the six verified representative body changes into the actual Standard
   Library as a reviewable batch; do not copy fixtures over complete files.
   Preserve input/output types, defaults, editor
   metadata and annotations. Keep the original definitions available in test
   fixtures for comparison; record intentional removal of pass-through calls.
2. Migrate the remaining expression definitions and foundational supported
   primitives, then compositions and ordered algorithms in the generated
   dependency-first order. Reclassify an intrinsic wrapper as an MT expression
   only when its arithmetic, unit and error behaviour have been verified.
3. Review compatibility adapters, partial/definition-only geometry operations,
   the 15 interface contracts and 17 domain declarations separately. Syntax
   normalization must not advertise new runtime capabilities.
4. Normalize the independent RibFrameCollections and StraightWallSolid projects
   while retaining the DescriptorReview originals and geometry comparisons.
   B1 retains its bounded native loft regression. ThreeSectionWingLoft stays paused.
5. Complete library-backed component authoring and then resume B3. Structured
   grids, transpose, native triangular faces and richer interpolation remain
   separate B3–B5 capability work, not part of this source-structure contract.

Every migration batch needs saved/draft tests, native measurement comparisons,
node/port/source correspondence, indexing, layout preservation, and explicit
unsupported-operation diagnostics. The full inventory prevents unreviewed
rewrites of unrelated User Library models.

Saved diagram keys containing legacy body namespaces also require a deliberate
old-to-new node-ID mapping during migration. Public port compatibility alone
does not preserve private node placement. Removing adapters must explicitly
account for their saved positions and editor metadata; the fixtures do not
constitute an automatic layout migration tool.

## Historical prototype verification

These counts describe the prototype checkpoint. Current production-migration
results and the isolated old/new workflow comparison are in the migration report.

The focused contract/benchmark regression covers **198 tests**: 191 passed in
the ordinary sandbox run, while seven HTTP tests initially failed with Windows
socket access error 10013. All seven passed when rerun with localhost access.
See `output/library-structure-focused-tests.log` and
`output/library-structure-http-tests.log`; this is a combined result, not a
claim that the first run was green. The frontend helper run has
**56 passing tests**, and the production frontend build succeeds. The existing
Collections/Geometry compatibility audit covers 118 files with zero errors;
this checks compatibility, not canonical migration or universal execution.

A broader run including `tests.test_mt_descriptor` and `tests.test_mt_composites`
ran **250 tests and reported 35 failures and 6 errors** (including subtest
outcomes). Its evidence is in `output/library-structure-regression.log`:

- 34 frame-presence assertions conflict with saved frame-free definitions.
- One Wall assertion expects 10 points while the current result contains 14.
- Four example paths referenced by tests do not exist in the current library.
- The local-frame PointOffset test fails an expanded RectangleProfile positive
  constraint. Its cause remains unresolved; do not claim frame compatibility
  from the new coordinate-equivalence tests alone.
- The renamed composite test reports unavailable `Geometry.Profiles.AnotherProfile`;
  its fixture leaves the original qualified class identity after changing its
  name/path. This requires a fixture/lookup review before claiming rename support.

These outcomes have not been hidden by changing production models or weakening
the older tests. The entire repository test suite is **not** claimed green,
and no baseline comparison proves every broader failure predates this step.
Triage them before treating a large migration as verified.

Browser verification used an **unsaved** canonical MovePoints draft with two
configured points: the loop body displayed a real PointOffset MT instance,
editing its `dx` binding changed the exact MT expression, and the 3D preview
rendered two points. The original saved source was restored in the draft, and
the temporary tab was closed without saving. Screenshots in `output/` document
the prototype; they are not evidence of a migrated production definition.

The prototype step performed no production rewrite. The subsequent migration
converted all 135 Standard Library MTs. No commit or publication was performed;
ThreeSectionWingLoft remains paused.
