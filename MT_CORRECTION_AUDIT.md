# MT correction audit

2026-10-26. Audited local branch `codex/grasshopper-benchmarks`, HEAD `59673e2`.
**This report records defects and retained capabilities; it does not mark a repair complete.**
The companion [language proposal](MT_LANGUAGE_CONTRACT_PROPOSAL.md) is a design for review.

## Scope and preservation

The implementation was already extensively modified and uncommitted at the start of this audit.
Git cannot attribute every dirty line to a particular turn or author. I inspected the collection
revision and its compiler/runtime/UI integration rather than assuming all dirty files were mine.
The untracked user project `model_library/User Library/gbgf/` was present and is outside this task.

A SHA-256 snapshot of 332 tracked/untracked non-ignored files was taken before this work.
This task adds only this report and the proposal. No MT library, Python, UI, tests, earlier
reports, Git state or server configuration is intentionally changed. No save endpoint, push,
commit, branch reset or server restart is part of this audit. Final file-hash verification
is reported at the end of the task.

I re-read the benchmark roadmap and next-chat instructions and inspected actual source,
not only the previous reports. The scope remains eight benchmarks: RibFrameRectangles,
StraightWall, ThreeSectionWing and GH B1–B5. This correction concerns B1's authoring
architecture; it does not start B2–B5.

## Finding and correction to my previous claims

The runtime can execute useful MT compositions and a real B1 geometry backend. It does
not yet provide the consistent source-declared, visually editable library abstraction
I presented as substantially resolved.

The decisive defect is not simply that Python implements operations. Any executable
language needs an implementation, and a CAD kernel must construct geometry. The defects
are **undeclared interface changes, policies hidden behind under-specified declarations,
and different authoring capabilities behind similarly presented nodes**.

| Previous claim or implication | Evidence-based correction |
|---|---|
| Map's Item/Result markers are a proper generic MT contract | They are recognized names in a closed Python type registry. There is no general generic-class/type-parameter grammar. |
| A Map instance's outputs follow its explicit MT signature | False: `specialize` replaces `results` with the selected method's output names and manufactures shared input ports. |
| Putting Range in Range.mt makes its sequence policy MT-authored | False: Python selects zero start, unit step and count-exclusive enumeration. The MT file declares only count. |
| The collection workflow is now ordinarily editable throughout | Call instances are editable, but StationPairs, SortStations and ScaleLength definitions still route to a disabled expression graph. |
| Station is a general MT-defined record type | False: its fields and extra radius/normal checks are registered in Python. Parsed interface files do not supply that schema. |
| The tests establish the requested architecture | They establish selected execution, geometry and persistence properties. Some explicitly endorse the disputed conventions. |
| Removing named B1 Python factories solves the whole issue | It removes an important failure mode, but does not solve generic contracts, record types or authoring parity. |

The previous report already disclosed some source-only and legacy-composite limits.
That disclosure does not make the incomplete generic/public-contract design acceptable.
The correction here narrows the claims without pretending the real geometry is fabricated.

## Fresh read-only observations

These were reproduced during this audit, using current source and in-memory catalogues.

1. Map.mt declares one output: `results: List<Result>`.
2. Specializing it for PointXYZ produces `point: List<Point>`, with no `results` output.
   It also produces shared `y: Length` and `z: Length` inputs in addition to items.
3. Range(count=3) produces `[0, 1, 2]`. No start or step input exists in Range.mt.
4. Changing StationPairs' list element type to CustomStation in memory fails with
   `Unsupported list element type CustomStation`.
5. The illustrative proposed declaration `MT Map<T,C,R> ...` fails in today's parser
   with `Expected '{', found '<'`. Proposed generic syntax below is not runnable today.
6. Opening current definitions reports:

| Definition | Actual authoring route | Compiled recipe methods | Observation |
|---|---|---:|---|
| LinearStations | recipe | 8 | Ordinary calls editable; their generic contracts are specialized in Python |
| StationPairs | source/body_graph | 1 | Internal expression graph is read-only |
| SortStations | source/body_graph | 1 | Internal check/sort graph is read-only |
| ScaleLength | source/body_graph | 1 | Multiplication is in MT; internal expression graph is read-only |
| CircularSection | recipe | 3 | Real PointXYZ, PlaneThroughPointNormal and CircleProfile calls |
| CircularSections | recipe | 2 | One Map plus a derived unbound formal-input node; standalone evaluation warns |
| VariablePipe | recipe | 14 | Includes expanded fixed internals; standalone source has five direct module calls |

The B1 instance adds its enclosing pipe call, making 15 compiled recipe methods.
It generates seven profiles, not seven separately authored circle recipe instances.

The default B1 evaluation has no warnings and returns a valid Open CASCADE **open ruled
shell**, six faces, area **63.33773628762535 m²**. Seven positions are 0, 1.6667,
3.3333, 5, 6.6667, 8.3333, 10 m; radii are approximately 1, 1.2598, 1.2598, 1,
0.7402, 0.7402, 1 m. This proves current execution, not the proposed language.

## MT-by-MT audit

Paths below are relative to `model_library/Standard Library/`, except the two benchmark files.

| MT definition | What MT actually declares/controls | What Python supplies or assumes | Actual boundary |
|---|---|---|---|
| Collections/Map.mt | items, itemType, method, binding record; schematic results output | Infers per-item vs shared expressions, resolves target, replaces ports, iterates calls and gathers named outputs | Runtime primitive with special compiler treatment; public contract is not faithful |
| Collections/Range.mt | count and List<Integer> values | Start=0, step=1, exclusive upper bound, bounds and list generation | Under-specified primitive declaration |
| Collections/Count.mt | items, itemType, Integer count | Specializes a closed-list type and returns length | Output name is faithful; generic type mechanism is ad hoc |
| Collections/StationPairs.mt | strict pairing, indices, field assignment and +X normal | zip/enumerate/comprehension semantics; Station schema and additional validity rules | Real MT composition, internally source-only |
| Collections/SortStations.mt | distinct positions and sorting by position | Numeric comparison, stable Python sorting and distinct implementation | Real MT policy, internally source-only |
| Collections/ScaleLength.mt | multiply length by factor | Expression evaluation/unit handling; a separate legacy scaleLength primitive also remains | Real MT calculation, internally source-only |
| Collections/LinearStations.mt | eight calls; division by count−1; shared length/radius; selected scalar law; station pairing | Range policy and Map interface rewriting; legacy-composite expansion | Real composition over inconsistent contracts |
| Math/AddReal.mt | typed left/right and sum | Addition | Honest low-level primitive declaration; no formula body in MT |
| Math/MultiplyReal.mt | typed left/right and product | Multiplication | Same primitive boundary |
| Math/SubtractInteger.mt | typed left/right and difference | Integer subtraction | Same primitive boundary |
| Math/DivideInteger.mt | typed numerator/denominator and quotient | Division and zero rejection | Same primitive boundary |
| Math/ScaleAngle.mt | angle/factor and scaled angle | Multiplication with Angle type | Same primitive boundary |
| Math/Sin.mt | Angle input and Real value | Radian conversion through typed inputs and sine | Same primitive boundary |
| Math/SinusoidalFactor.mt | angle=360 deg, sine, variation multiplication and +1 as four module calls | Calls primitive operations | Genuine model-specific scalar law in MT |
| Geometry/05Profiles/CircularSection.mt | three calls, center at (position,0,0), explicit normal and radius bindings; only profile exported | Point/plane/circle implementations and geometric validity | Genuine editable composition worth retaining |
| Geometry/05Profiles/CircularSections.mt | selected CircularSection class and station-field bindings; profiles export | Map specializer creates the actual profile list port | Editable call but depends on defective generic contract |
| Geometry/07Operations/LoftSurface.mt | ordered profiles and definition-wide ruled=true/solid=false arguments | Circle wire construction, OCC loft, validation, area/bounds and tessellation | Real constrained geometry primitive; options are not instance input ports |
| User Library/GrasshopperBenchmarks/library/VariablePipe.mt | five calls and four public outputs: skin, stations, sections, count | Generic specialization, expansion, evaluation | Genuine high-level composition, authoring parity incomplete below it |
| User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt | four configuration values and one pipe call | Compilation, runtime and preview | Real example, not full GH equivalence proof |

PointXYZ, PlaneThroughPointNormal and CircleProfile are native primitive declarations.
They do not need invented MT implementations of Cartesian points or CAD algorithms.
Their primitive status and input/output contracts must be explicit and consistent.
The problem is claiming a composition where only an operation declaration exists.

## Dataflow: source, compiler products, draft and save

Current saved flow:

```mermaid
flowchart LR
    S[Saved MT files] --> P[Parser and catalogue]
    P --> X[Specialization and composite expansion]
    X --> R[Derived typed recipe]
    R --> V[Value evaluator and MT interpreter]
    V --> K[OCC native loft]
    K --> M[Derived preview mesh]
    M --> T[Three.js]
    R --> N[Editable method graph]
    P --> B[Read-only expression graph]
```

Current draft/save flow:

```mermaid
flowchart LR
    N[Node edit] --> W[Recipe-to-source projection]
    D[Map dialog] --> C[Collection source patch]
    E[Source editor] --> S[Unsaved MT draft]
    W --> S
    C --> S
    S --> P[Parse, specialize, validate and evaluate]
    P --> G[Derived graph and geometry]
    S --> H[Save with expected file hash]
    H --> F[Saved MT plus backup]
    F --> L[Reload and rebuild]
```

The derived recipe and geometry are compiler/evaluation products, not separately saved
authoring models. That is a retained strength. However, the public Map contract and the
way it is reconstructed depend on Python conventions outside the authored signature.

`useModelEditing.js` runs asynchronous source projection/recompilation and tracks pending,
invalid and last accepted state. `ThreeWireframe.jsx:596` labels a pending edit while
showing the last valid model. This audit inspected the code and ran in-process evaluations;
it did not re-run a browser session or claim to independently re-verify every stale-result case.

`save_source` checks the expected file hash, validates source, writes a backup, and replaces
the file atomically. This audit did not exercise a real save or write a test model.
Prior save/reload tests are retained evidence, not fresh writes from this task.

## Specific failure mechanisms and evidence

| Finding | File/function evidence | Test evidence and limitation |
|---|---|---|
| Public output contract replaced | `mt_collection_components.py:75 specialize`; output collection at 110 and signature replacement at 128 | `test_map_is_a_library_component_and_lists_each_named_output` expects the replacement; it cannot prove signature fidelity |
| Extra shared input ports manufactured | `specialize` identifies captures and copies selected-method inputs into a new signature | Shared-input roundtrip test proves persistence of this convention, not a source-declared generic interface |
| No general generic grammar | `mt_descriptor.py:Parser.parse/module`; `kg2_methods.py:149 _method_signature`; `mt_port_types.py:29 port_type` | List type regex permits a single bare element name; fresh generic declaration rejection recorded above |
| Closed record registry | `mt_compute.py:14 SCHEMAS`; `mt_port_types.py:5 ELEMENTS` | CustomStation list rejection reproduced; no general record-definition test exists |
| Station-specific runtime policy | `mt_compute.py:48 cast` validates Station radius/normal; `mt_value_evaluator.py:11 validate_value` repeats Station rules | Existing typed-record tests validate built-in Station, not MT-authored schemas |
| Range policy in runtime | `mt_compute.py:296 primitive` uses `range(raw['count'])`; `mt_port_types.py:19` fixes count-only contract | Current range bounds tests do not establish editable start/step policy |
| Read-only internal graph | `ui/src/MTBodyGraph.jsx:42`; `LibraryWorkspace.jsx:254`; `studio_source_editing.py:145` | `test_collection_and_map_definition_graphs_come_from_executable_ast` explicitly expects source mode for StationPairs/SortStations |
| Map dialog is structured source authoring, not field wiring | `CollectionCallEditor.jsx`; `studio_collection_editing.py:17 edit_collection_call` | Current browser evidence and creation/edit tests cover string expressions; no typed record-field picker |
| Class-specific authoring endpoint | `edit_collection_call` recognizes only Map/Count and emits hard-coded collection syntax | Good preview isolation but not a universal node-edit protocol |
| Special serializer dependencies | `mt_model_source.py:method_lines` restores authoring_class, per_item, capture_names and bindings | Roundtrip tests genuinely pass for covered cases; removing conventions would break compatibility |
| Two execution routes | `mt_value_evaluator.py:44 ValueEvaluator`; `mt_compute.py:89 ComputeRuntime`; ordinary composites expanded separately | `collection_callable` uses an operation allowlist and rejects legacy bodies such as RectangleProfile2 |
| Geometry is real, constrained | `geometry_backend.py:29 loft_shape`, OCC ThruSections; 53 mesh/area; 98 loft_circles | Native section/area/BRep tests are meaningful geometry evidence |
| Loft contract broader than backend | `List<Profile>` declaration vs circle-specific `_sections` | Arbitrary profile loft is unsupported; primitive metadata must say so |
| Primitive options not instance ports | `kg2_methods.py:401` extracts ruled/solid from definition arguments | Kernel-option MT mutation test passes, but Node caller cannot supply these options per instance |
| All geometrical results not general-purpose | Profiles currently use center/normal/radius dictionaries; mapper supports a bounded set of values | New class names alone do not extend execution support |

## Tests: what remains valid and what must change

Historical logs inspected:
- `output/collection-components-tests-final.log`: 84 cases, 80 passed, four intentional B2–B5 skips.
- `output/collection-components-ui-tests.log`: 29 passed.
- Earlier additional 92-case regression run: three failures and 17 errors, documented in the
  prior report. This audit does not claim those are resolved or unchanged under every later edit.
- Previous build/native BRep logs remain historical evidence; the proposed grammar has not been built.

Fresh, read-only run: **seven tests passed** in 3.921 seconds:
- MT radius-law mutation changes independently checked native area.
- MT spacing-law mutation changes actual kernel sections.
- MT low-level coordinate edit changes the mesh position.
- MT-only axis change produces the same model along Z.
- MT definition options reach the kernel.
- Mapped low-level call inputs and provenance match generated sections.
- CircularSection has three actual editable methods and real port connections.

These checks use in-memory source overrides and do not save a library file. They show that
some modelling intent really is in MT. They do not establish complete visual authoring.

The following **new acceptance tests must fail the current architecture** before a repair:
1. Every Map instance retains the literal output name results, substituting types only.
2. A new record schema is added only in an MT file and is usable in lists, calls and field pins.
3. Range start and step can be changed through MT/Node inputs with no Python edit.
4. StationPairs and SortStations are created and rewired through ordinary component nodes.
5. All canonical B1 declarations roundtrip through the same authoring IR; no body becomes read-only.
6. A callable with multiple outputs requires an explicit result record/adapter or explicit MT
   export declarations; the compiler cannot silently add output names.
7. A comment-preserving edit changes one binding without regenerating unrelated source.
8. Source, graph, catalogue and runtime compare the same instantiated contract, including
   direction, units, shape and field type.

## Ranked repair priorities

1. **P0: stop public-signature rewriting.** Define real type parameters and a fixed Map contract.
2. **P0: define data schemas in MT.** Remove Station-specific schema/policy dispatch from Python.
3. **P0: establish one editable composition model.** No special read-only route for required B1 logic.
4. **P1: make primitive policies explicit.** Range start/step, sort direction/duplicates, loft flags.
5. **P1: unify invocation.** Native and authored methods use one typed call contract and evaluator path;
   unsupported backend capabilities remain explicit.
6. **P1: replace class-specific source patching with AST edits that preserve source trivia.**
7. **P1: add independent contract/authoring acceptance tests rather than only structural snapshots.**
8. **P2: broader geometry, nested trees and numeric GH comparison.** Keep these distinct from B1 repair.

## Keep, replace, extend

Keep the real native loft backend and its independent invariant tests; retain CircularSection's
three low-level methods; retain explicit exports, strict list matching, source persistence,
hash checks, pending-result labels, provenance and the absence of a separately saved canvas.

Replace Map signature/capture rewriting, magical Item/Result names, the Station schema registry,
and the read-only route for canonical B1 library composition. Keep old files readable during
migration; do not globally reset the dirty branch or rewrite unrelated user projects.

Extend the parser/type system and normal source-backed graph authoring only after the proposed
contract is reviewed. The exact proposed MT files, primitive boundary, multiple-output handling,
Node interactions and implementation stages are in the companion proposal.

**Current status: audit complete; implementation repair not started or approved by these documents.**

## Preservation verification

After writing both documents, all **332 pre-existing tracked/untracked non-ignored files**
matched their starting SHA-256 hashes. The only added non-ignored files were
`MT_CORRECTION_AUDIT.md` and `MT_LANGUAGE_CONTRACT_PROPOSAL.md`. This verifies file-content
preservation, not provenance of earlier dirty changes. No implementation source was changed.
