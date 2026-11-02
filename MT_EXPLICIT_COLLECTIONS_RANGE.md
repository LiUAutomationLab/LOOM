# Explicit Collections scope and Input/Output MT instances

Follow-up: [executable generic Map and typed configuration](MT_GENERIC_MAP_CONFIGURATION.md)
now implements Map<T,R> with actual MT I/O instances, geometry adapters and
source-persisted Configure controls. The Range snapshot below remains historical.

This is the implemented Range proof, updated after the user identified that the previous Class inputs / Class outputs canvas nodes had no library MT definitions. Those synthetic interface nodes have now been removed from this Collections view. The class signature remains explicit MT metadata, displayed in a separate panel outside the component canvas.

This report supersedes the earlier two-component Range description. Legacy Map, its specialization rules, Python-defined record schemas, and other Collections files have not been migrated or claimed fixed.

## Actual Input and Output library definitions

Three concrete typed MT definitions are installed:

* `model_library/Standard Library/Collections/Inputs/IntegerInput.mt`
* `model_library/Standard Library/Collections/Inputs/IntegerListInput.mt`
* `model_library/Standard Library/Collections/Outputs/IntegerListOutput.mt`

These are typed pass-through components implemented in MT. For example:

```mt
MT IntegerInput {
  descriptor { version "0.6"; usage Template; }
  naturalLanguage { summary "Expose an explicitly bound Integer as an input component. The typed value passes through unchanged."; }
  methodSignature {
    value Integer value;
    output Integer value source collections.bound;
  }
  collections {
    let Integer bound = inputs.value;
  }
}
```

The two list definitions use `List<Integer>` for their input, output and binding. They do not have Python operation dispatch implementations. They receive explicitly bound values; they do not infer or create public class ports. `methodSignature` remains the class's public contract. Only Integer and List<Integer> I/O components are supplied in this slice; no generic `Input<T>` implementation is claimed.

## IndexSequence instantiates its I/O components

`IndexSequence.mt` explicitly exports `output List<Integer> values source collections.valuesOutput.value;` and contains:

```mt
collections {
  module Collections.Inputs.IntegerInput countInput {
    value = inputs.count;
  };
  check greaterOrEqual(collections.countInput.value, 0);
  let List<Integer> values = range(collections.countInput.value);
  module Collections.Outputs.IntegerListOutput valuesOutput {
    value = collections.values;
  };
}
```

Its canvas has exactly those two actual module instances: countInput and valuesOutput. Each opens its real MT library definition. The check and calculation remain in the separate implementation editor; no synthetic Expression, Check, Class inputs or Class outputs component nodes are created.

The calculation is scripted. There is deliberately no direct wire falsely suggesting countInput.value is the computed Integer list. The valuesOutput binding shows `collections.values`, whose definition is visible in the implementation editor.

## Range and AffineIntegers use the same pattern

Range now instantiates six real components: IntegerInput startInput, stepInput and countInput; IndexSequence indices; AffineIntegers series; and IntegerListOutput valuesOutput. Bindings between these components are explicitly in Range.mt. Its public result maps to `collections.valuesOutput.value`.

AffineIntegers instantiates IntegerListInput indicesInput; IntegerInput startInput and stepInput; and IntegerListOutput valuesOutput. Its law is authored in MT:

```mt
let List<Integer> values = [collections.startInput.value + collections.stepInput.value * i for i in collections.indicesInput.value];
```

The generic Python interpreter continues to provide bounded iteration, arithmetic, type checking and MT invocation. The sequence policy, formula, I/O transit and instance composition are in MT. There is no Range-specific Python implementation.

## Node correspondence and persistence

Every canvas node in this explicit Collections view must have an actual module declaration, class identity, definition path and method ID. The class signature panel is not a component node. A leaf Input/Output definition has its signature and scripted body, with no invented child instances.

```mermaid
flowchart LR
    S[Saved MT files] --> D[Working MT draft]
    D --> A[Parsed MT body]
    A --> N[Canvas: actual MT module instances only]
    A --> E[Generic interpreter: actual MT calls]
    E --> V[Typed values and call trace]
    V --> N
    N -->|Edit bindings or compatible connections| P[Patch MT source spans]
    P --> D
    D -->|Explicit Save| S
```

Parameter edits change configuration defaults in the MT draft. Binding edits and compatible port connections patch module declarations. No independently persisted Collections canvas model was added. Reopening reconstructs the graph and evaluates from MT files.

Implementation evidence:

* `mt_descriptor.Parser.parse` / `body_statement`: explicit Collections scope and ordinary MT module declarations.
* `kg2_methods.parse_mt`: executable Collections definitions, typed explicit result mappings and catalogue entries for the I/O library files.
* `mt_compute.ComputeRuntime.call`: the same scoped interpreter executes the actual I/O and computation MT instances. No new runtime operation was added for I/O.
* `mt_body_graph.collection_instances_graph`: only module declarations become component nodes; signature metadata is kept in `contract`. Script dependencies influence layout without fabricating computation nodes or direct wires.
* `studio_body_editing.edit_module` / `edit_expression`: validated source-span patches through `/api/library/module` and `/api/library/expression`.
* `studio_source_editing.authored_workspace`: source mappings and actual evaluated call outputs. The signature panel gets the public results separately.
* `ui/src/MTBodyGraph.jsx` / `mtInstanceGraph.js`: real instance ports, binding edits, compatible connections, definition navigation and script editing. Synthetic interface endpoints are rejected by the connection helper.

## Verification

Regression command: `python -B -m unittest tests.test_range_mt tests.test_mt_compute tests.test_library_language tests.test_collection_components tests.test_b1_geometry tests.test_named_outputs tests.test_recipe_contract tests.test_concept_aircraft tests.test_benchmark_baseline`.

Result: 95 tests run, 91 passed, four intentional B2–B5 skips. This is the selected regression suite, not the whole repository. Evidence: `output/collections-explicit-io-tests-final.log`.

The Range tests now additionally verify:

* Every canvas node across Range, IndexSequence, AffineIntegers and all three I/O definitions corresponds exactly to a parsed module declaration and a real catalogue/library definition. There are no synthetic interface nodes.
* Each I/O definition executes its MT body and preserves its typed input unchanged.
* Changing the Output MT body in an isolated catalogue override affects every actual Output invocation, including nested IndexSequence, AffineIntegers and Range calls.
* Scalar/list wires, source-span patches, invalid types/self-dependencies, temporary-library draft/save/reopen and HTTP editing still work.
* Range inputs start=10, step=-2, count=3 produce `[10, 8, 6]`. Empty, repeated-value and invalid-count cases pass.
* Separate Collections/Geometry namespaces still work.
* Native B1 remains a valid six-face open ruled shell, area 63.33773628762535 m². An MT-only AffineIntegers law change to `i * i` moves the last station/native mesh bound from X=10 to X=60 while retaining a valid six-face result.

UI helper tests: 34 passed, including actual Input source and Output target connections, type/backward rejection, and rejection of synthetic interface endpoints. Production UI build passed with the existing bundle-size/upstream warnings. Logs: `output/collections-explicit-io-ui-tests.log` and `output/collections-explicit-io-build.log`.

Browser verification confirmed the Inputs and Outputs library folders, the two explicit IndexSequence instances, count=3 producing `[0, 1, 2]`, and Open MT definition opening IntegerInput.mt with its actual MT implementation. The temporary count edit was restored to 7 without saving test values. Screenshot: `output/collections-explicit-io-indexsequence.png`.

## What to test manually

1. Refresh Studio on port 3033. Open IndexSequence in Node modeller. Confirm actual nodes named countInput and valuesOutput, showing `Collections.Inputs.IntegerInput` and `Collections.Outputs.IntegerListOutput`.
2. Use Open MT definition on each node. The actual file under Collections/Inputs or Collections/Outputs should open. There should be no generated Class inputs / Class outputs canvas nodes.
3. In IndexSequence's separate Class signature panel, set count=3. Expect `[0, 1, 2]` in Class result values and in the actual valuesOutput node's evaluated value.
4. Expand MT implementation. Its statements should read the countInput output and compute the list in MT. In a temporary draft, change the values expression to `[i * i for i in range(collections.countInput.value)]`; expect `[0, 1, 4]`. Restore after testing.
5. Open Range. Confirm its six declared instances. Set start=10, step=-2, count=3; expect `[10, 8, 6]`. Edit series.start to `collections.startInput.value + 1`; expect `[11, 9, 7]`. Reconnect startInput.value to series.start to restore the original binding and result.
6. Save and reload in a library/project copy to verify persistence. For dependency-file proof, change and save AffineIntegers' MT formula, reopen Range/B1, then restore it afterward.

## Limits and next step

Algorithms in the leaf definitions remain scripted. This does not implement arbitrary script-to-node conversion. Existing module input bindings can be edited or connected; instance creation/removal, output mapping changes, arrangement and group extraction still require source editing. Declaration order remains execution order, and backward connections are rejected.

This slice supplies Integer and List<Integer> I/O files only. It does not implement generic I/O, migrate every existing Collections/Geometry file, or fix legacy Map. Mixing Collections with every legacy native-object descriptor form is also outside this proof.

After the Range/I/O model is accepted, the next step is Map's MT-authored iteration/composition with stable declared outputs, followed by migrating the station pipeline using the same explicit-instance rules.

All changes are local and uncommitted. No push was attempted.
