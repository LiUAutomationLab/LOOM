# MT language contract proposal: explicit collection components

Historical proposal. For the implemented structure prototype, executable fixtures,
current limits and full migration inventory, see
[MT_LIBRARY_STRUCTURE_CONTRACT.md](MT_LIBRARY_STRUCTURE_CONTRACT.md).
Production migration: [all 135 Standard Library MTs](MT_STANDARD_LIBRARY_MIGRATION.md).

2026-10-26. **Design for review; not an implemented MT version and not an acceptance claim.**
Read the [correction audit](MT_CORRECTION_AUDIT.md) first.

2026-10-27 implementation note: [generic Map and typed configuration](MT_GENERIC_MAP_CONFIGURATION.md)
now implements explicit generic headers, unary Method<T,R> invocation, MT-authored
mapping and configured typed defaults. The historical parser and authorization
statements below describe the proposal-writing snapshot. The broader proposal,
including bound context and arbitrary record schemas, is not implemented.

Implementation follow-up: the bounded Range proof is now implemented with an explicit
`collections {}` section and actual `IndexSequence` / `AffineIntegers` MT instances.
See [the implemented Range slice and its limits](MT_EXPLICIT_COLLECTIONS_RANGE.md).
The larger proposed type system and Map design below remain proposals.

This task writes documentation only. The MT blocks below are proposed file contents, not
installed library files. Today's parser rejects their generic headers. No runtime/UI repair,
benchmark migration, commit or push is authorized by the existence of this document.

## Recommended decision

Keep ordinary MT module composition as the common authoring form. Define a small, explicit
primitive layer and implement reusable modelling logic above it in MT. Adopt real type
parameters and MT-defined records. Give Map a fixed output name, results; never replace its
public ports with those of a selected method.

Mapping an existing multi-input/multi-output class requires an explicit MT adapter to the
callable protocol below. This costs small adapter files and record/projection nodes. It
removes hidden capture promotion and output-name invention and keeps all modelling bindings
visible and editable in ordinary MT. These costs are deliberate, not claimed to be free.

This is a larger correction than relabelling the existing Map operation. If the type-system
and record work is deferred, general library Map must also be described as deferred rather
than implemented with another special convention.

Alternatives considered: documenting the current magic does not repair its contract.
Explicit concrete Map classes for each item/context/result combination could avoid a general
generic grammar initially, but would multiply definitions and limit reuse; that is a valid
bounded fallback only if named as such. The recommendation below chooses real generics and
MT records because the eight-case roadmap needs reusable components and many typed outputs.
It is a proposal with substantial compiler/editor cost, not a claim that it is the only design.

## Primitive boundary

Python/kernel implementations remain necessary. They may implement bounded iteration,
arithmetic, typed record allocation, sorting and geometry algorithms. The MT file is the
primitive's explicit interface and routing declaration, not a claim that those algorithms
were implemented in MT.

| Primitive mechanism | Inputs/policy supplied explicitly in MT | Backend responsibility |
|---|---|---|
| integerSeries | start, step, count | Produce exactly count integers start+i*step; no endpoint inference |
| listCount | items | Count an ordered list |
| zipStrict | left, right | Reject unequal lengths; preserve correspondence in declared Pair records |
| enumerateOrdered | items, start, step | Pack declared Indexed records with index=start+i*step |
| orderedMap | items, context, selected typed MT method | Call the same declared item/context/result interface in order |
| projectField | items, typed schema-field reference | Read that explicitly selected field without changing order |
| sortByKeys | items, keys, ascending, requireDistinct | Strict key/item pairing, stable sort, declared order output |
| constructRecord | recordSchema and explicit input-to-field argument routes | Validate/allocate the source-declared record; no Station-specific branch |
| add/subtract/multiply/divide/sine | operands, dimensional types | General mathematical semantics and domain errors |
| PointXYZ/plane/circle | coordinates, reference geometry, normal, radius | Primitive geometry construction/validation |
| loftCircularProfiles | profiles in supplied order, ruled, solid | Native circular-wire loft, validation and tessellation |

No Python primitive may contain the B1 radius law, select a world axis for stations,
invent a station field, sort profiles by a guessed coordinate, replace a public port name,
or infer an undeclared broadcast. Native geometric preconditions such as nonzero normals
and positive circle radii remain legitimate kernel validation.

### Normative primitive semantics and limits

- Lists are ordered, bounded to 4096 elements initially. Instance stationCount remains
  constrained to 2..64 by the MT benchmark configuration. Resource limits are engine limits,
  not hidden modelling defaults.
- Range accepts count>=0; count=0 returns an empty List<Integer>. Negative count is rejected.
  Step=0 is allowed and produces repeated values; duplicate-position rejection belongs to
  SortStations. Negative step is allowed. It uses count, not an inclusive/exclusive end.
- ZipStrict has exactly equal lengths, including two empty lists; no truncation or repeat-last.
- Enumerate uses explicit start and step, including zero/negative step; no uniqueness is
  implied by the mechanism. StationPairs explicitly chooses 0 and 1.
- Map preserves list order and cardinality, including typed empty results. It passes the
  same explicit context value to every invocation. That is the only shared-value policy.
  A failed item reports source span and item path; no partial geometry is marked valid.
- Project checks its Field<T,F> against the MT schema. Missing/wrong fields fail at compile
  time, not by searching Python dictionaries for a similar key.
- SortBy requires one key per item. K must be Integer, Real, Ratio, Length or Angle.
  Keys have a single compatible type/dimension and must be finite. With requireDistinct=true,
  equal numeric keys are rejected exactly; no hidden tolerance. With false, equal keys retain
  source order. order[i] identifies the source ordinal of output item i.
- Record fields/types come from recordSchema. ConstructRecord rejects missing/extra fields
  and wrong types. Station has no hidden positive-radius or +X rule. CircleProfile validates
  its geometric preconditions; StationFromPair selects +X through its normal constructor.
- Arithmetic is finite and dimension checked. Division by zero is an error. Integer and
  Ratio can widen to Real; Real does not implicitly narrow to Integer. List types are
  invariant; no automatic item/list matching.
- Angle literals keep units; sine consumes Angle. SI normalization is an implementation
  representation and must roundtrip with dimensions intact.
- LoftCircularProfiles is explicitly circular-profile-only. List<Profile> remains a coarse
  type; noncircular profiles are rejected with an unsupported-capability diagnostic.
  Adding a refined circular-profile subtype is a later type-system decision, not an implied
  part of this proposal. Open ruled B1 is the acceptance target. Other flags require their
  own native tests before any smooth/solid capability claim.

## Proposed grammar/type extensions (not supported today)

These are actual additions requiring parser, type checker, authoring and tests:

1. Generic class headers and applications: MT Map<T,C,R> and module Collections.Map<...>.
2. Recursive qualified type expressions, including List<Records.Pair<Length,Length>>.
   The current single-element regex is insufficient.
3. recordSchema with typed fields. A record MT defines a nominal data type and its explicit
   constructor contract. Python's SCHEMAS/ELEMENTS registry ceases to define user records.
4. static signature entries for compile-time Method<T,C,R> and Field<T,F> references.
   These are inspector/type-selector controls, not connectable runtime value ports.
5. Boolean value ports/configuration for explicit policies. Boolean parsing alone is not
   enough; compilation, evaluation, source projection and Node controls must all support it.
6. Typed record-field references in bindings, with a field-pin selector in the Node view.
7. A derived contract/kind marker in descriptor: implementation Primitive, Composition or
   RecordConstructor. This is descriptive compiler metadata backed by validated structure,
   not a replacement for execution support.
8. One invocation IR for ordinary native, record and composite calls. Required B1 composition
   has no special read-only body path. Primitive implementation algorithms remain backend code.

The identity frame in each proposed computational class follows the current one-local-frame
convention. Record/math components do not create geometric objects just because the execution
section is called geometry. Synthetic legacy carriers may remain private adapters during
migration; they must not appear as public results or be saved as modelling definitions.

### Callable protocol and Map contract

Method<T,C,R> references an MT class with precisely:

```mt-proposal
methodSignature {
  value T item;
  value C context;
  output R result;
}
```

A selected class's concrete signature is checked structurally against this protocol.
Its ordinary method body can call any backend-supported class or authored composition through
the common IR. A model-name or operation-name allowlist is not the invocation mechanism.
Native capability discovery still reports unsupported dependencies honestly.

Map's runtime inputs are always items and context; its output is always results. Type
substitution cannot change those names, add inputs or expose private child outputs.
method is static and stored in the caller's MT. Type arguments are stored there too.

A direct CircularSection reference does not satisfy this protocol because it has five inputs
and a profile output. SectionForStation is an explicit MT adapter. Likewise, fixed shared
length and variation become explicit context values, not compiler-promoted captures.

The Map node exposes items:List<T>, context:C and results:List<R>. Its label may identify the
chosen method, but its ports remain the declared Map ports. Expanding it opens the selected
adapter's ordinary template graph; inspecting runtime items is a separate action.

### Multiple outputs without implicit exports

The recommended minimal contract uses a fixed results list. For multiple per-item outputs,
R is an explicitly declared record. Each field is authored in that record MT. A reusable
outer class declares independently connectable list outputs and uses explicit Project calls.

That adds visible extraction components, but prevents all child-instance outputs from
becoming public. The optional complete example after the B1 definitions exposes profiles,
planes and centers explicitly. The existing CircularSection continues to export profile only.

An alternative could declare variadic output mappings directly in MT. That is a separate,
larger language feature. This proposal does not smuggle it into specialization.

## Complete B1 dependency chain and proposed file inventory

There are **38 required/reused definitions** below, including existing geometry leaves and
small adapters. They are a reviewable dependency closure, not 38 files already created.
Names with type parameters have one generic MT file, not a generated file per specialization.

| File | Role | Proposed action |
|---|---|---|
| `model_library/Standard Library/Records/Unit.mt` | record constructor | new |
| `model_library/Standard Library/Records/Vector3.mt` | record constructor | new |
| `model_library/Standard Library/Records/Pair.mt` | record constructor | new |
| `model_library/Standard Library/Records/Indexed.mt` | record constructor | new |
| `model_library/Standard Library/Records/Station.mt` | record constructor | new |
| `model_library/Standard Library/Collections/Map.mt` | primitive | replace |
| `model_library/Standard Library/Collections/Range.mt` | primitive | replace |
| `model_library/Standard Library/Collections/Count.mt` | primitive | replace |
| `model_library/Standard Library/Collections/ZipStrict.mt` | primitive | new |
| `model_library/Standard Library/Collections/Enumerate.mt` | primitive | new |
| `model_library/Standard Library/Collections/Project.mt` | primitive | new |
| `model_library/Standard Library/Collections/SortBy.mt` | primitive | new |
| `model_library/Standard Library/Math/AddReal.mt` | primitive | replace |
| `model_library/Standard Library/Math/MultiplyReal.mt` | primitive | replace |
| `model_library/Standard Library/Math/SubtractInteger.mt` | primitive | replace |
| `model_library/Standard Library/Math/DivideInteger.mt` | primitive | replace |
| `model_library/Standard Library/Math/ScaleAngle.mt` | primitive | replace |
| `model_library/Standard Library/Math/Sin.mt` | primitive | replace |
| `model_library/Standard Library/Math/MultiplyLength.mt` | primitive | new |
| `model_library/Standard Library/Collections/ScaleLength.mt` | composition | replace |
| `model_library/Standard Library/Math/FractionAtIndex.mt` | callable adapter | new |
| `model_library/Standard Library/Math/ScaleLengthItem.mt` | callable adapter | new |
| `model_library/Standard Library/Math/SinusoidalFactor.mt` | composition | retain modelling law; annotate role |
| `model_library/Standard Library/Math/SinusoidalFactorItem.mt` | callable adapter | new |
| `model_library/Standard Library/Collections/StationFromPair.mt` | callable adapter / station modelling | new |
| `model_library/Standard Library/Collections/StationPairs.mt` | composition | replace |
| `model_library/Standard Library/Collections/SortStations.mt` | composition | replace |
| `model_library/Standard Library/Collections/LinearStations.mt` | composition | replace |
| `model_library/Standard Library/Geometry/02Points/PointXYZ.mt` | native geometry primitive | retain existing source/interface |
| `model_library/Standard Library/Geometry/03Planes/PlaneThroughPointNormal.mt` | native geometry primitive | retain existing source/interface |
| `model_library/Standard Library/Geometry/05Profiles/CircleProfile.mt` | native geometry primitive | retain existing source/interface |
| `model_library/Standard Library/Geometry/05Profiles/CircularSection.mt` | composition | retain three-call implementation |
| `model_library/Standard Library/Geometry/05Profiles/SectionForStation.mt` | callable adapter | new |
| `model_library/Standard Library/Geometry/05Profiles/CircularSections.mt` | composition | replace |
| `model_library/Standard Library/Geometry/07Operations/LoftCircularProfiles.mt` | primitive | new |
| `model_library/Standard Library/Geometry/07Operations/LoftSurface.mt` | compatibility composition | replace; preserve class and surface port |
| `model_library/User Library/GrasshopperBenchmarks/library/VariablePipe.mt` | benchmark composition | replace |
| `model_library/User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt` | instance | retain wrapper; update version/type-compatible dependencies |

The three optional multiple-output examples later in this document are not required for
B1. ConceptAircraft, Wing, Fuselage, RibFrameRectangles, StraightWall and ThreeSectionWing
are not rewritten by this proposal.

```mermaid
flowchart TD
    B[B1 instance] --> V[VariablePipe: five calls]
    V --> L[LinearStations]
    L --> R[Range: explicit 0, 1, count]
    L --> F[Map FractionAtIndex]
    L --> P[Map ScaleLengthItem: positions]
    L --> A[Map SinusoidalFactorItem]
    L --> Q[Map ScaleLengthItem: radii]
    L --> S[StationPairs: ZipStrict, Enumerate, Map StationFromPair]
    S --> D[MT record constructors]
    V --> O[SortStations: Project position then SortBy]
    V --> C[CircularSections: Map SectionForStation]
    C --> ONE[CircularSection: PointXYZ, Plane, Circle]
    V --> K[LoftSurface wrapper]
    K --> OCC[LoftCircularProfiles native kernel]
```

All formulas remain the current deterministic B1 formulas:
t=i/(count-1), x=length*t, r=radius*(1+variation*sin(360 deg*t)).
The normal (1,0,0), index origin/step, sort direction, duplicate policy, ruled/open
choice and public exports are all explicit MT bindings.

## Expected editable nodes and ports

| Definition | Default computational nodes | Public outputs |
|---|---|---|
| VariablePipe | LinearStations, SortStations, Count, CircularSections, LoftSurface | skin, stations, sections, count |
| LinearStations | Range, SubtractInteger, four Maps, StationPairs, Count | stations, positions, radii, count |
| StationPairs | ZipStrict, Enumerate, Unit, Map | stations |
| StationFromPair | Vector3 constructor, Station constructor | result:Records.Station |
| SortStations | Project(position), SortBy | stations, order |
| ScaleLength | MultiplyLength | scaled |
| SinusoidalFactor | ScaleAngle, Sin, MultiplyReal, AddReal | factor |
| CircularSection | PointXYZ, PlaneThroughPointNormal, CircleProfile | profile only |
| SectionForStation | CircularSection | result:Profile |
| CircularSections | Unit, Map | profiles |
| LoftSurface | LoftCircularProfiles | surface |
| Map<T,C,R> | Native primitive card, with expandable selected method template | results only |
| Record constructor | Explicit field input pins and one result pin | result of its own nominal record type |

Configuration parameters and formal input/output bars are additional contract nodes, not
generated geometry. Each module is a real editable source-backed call. Per-item execution
does not create N persistent MT declarations or N default visible canvas nodes.

## Full proposed MT source

Every block in this section is labelled by its proposed file. It is design text, not code
installed into model_library. The three retained geometry leaves are shown in full to make
the dependency chain reviewable. The remaining blocks require the extensions above.

### model_library/Standard Library/Records/Unit.mt

Role: record constructor. Action: new.

```mt-proposal
MT Unit {
  descriptor { version "0.6"; usage Template; implementation RecordConstructor; }
  methodSignature {
    output Records.Unit result;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation constructRecord;
    arguments { }
  }
}
```

### model_library/Standard Library/Records/Vector3.mt

Role: record constructor. Action: new.

```mt-proposal
MT Vector3<T> {
  descriptor { version "0.6"; usage Template; implementation RecordConstructor; }
  recordSchema {
    field T x;
    field T y;
    field T z;
  }
  methodSignature {
    value T x;
    value T y;
    value T z;
    output Records.Vector3<T> result;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation constructRecord;
    arguments { x = inputs.x; y = inputs.y; z = inputs.z; }
  }
}
```

### model_library/Standard Library/Records/Pair.mt

Role: record constructor. Action: new.

```mt-proposal
MT Pair<A,B> {
  descriptor { version "0.6"; usage Template; implementation RecordConstructor; }
  recordSchema {
    field A left;
    field B right;
  }
  methodSignature {
    value A left;
    value B right;
    output Records.Pair<A,B> result;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation constructRecord;
    arguments { left = inputs.left; right = inputs.right; }
  }
}
```

### model_library/Standard Library/Records/Indexed.mt

Role: record constructor. Action: new.

```mt-proposal
MT Indexed<T> {
  descriptor { version "0.6"; usage Template; implementation RecordConstructor; }
  recordSchema {
    field Integer index;
    field T value;
  }
  methodSignature {
    value Integer index;
    value T value;
    output Records.Indexed<T> result;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation constructRecord;
    arguments { index = inputs.index; value = inputs.value; }
  }
}
```

### model_library/Standard Library/Records/Station.mt

Role: record constructor. Action: new.

```mt-proposal
MT Station {
  descriptor { version "0.6"; usage Template; implementation RecordConstructor; }
  recordSchema {
    field Integer index;
    field Length position;
    field Length radius;
    field Records.Vector3<Real> normal;
  }
  methodSignature {
    value Integer index;
    value Length position;
    value Length radius;
    value Records.Vector3<Real> normal;
    output Records.Station result;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation constructRecord;
    arguments { index = inputs.index; position = inputs.position; radius = inputs.radius; normal = inputs.normal; }
  }
}
```

### model_library/Standard Library/Collections/Map.mt

Role: primitive. Action: replace.

```mt-proposal
MT Map<T,C,R> {
  descriptor { version "0.6"; usage Template; implementation Primitive; }
  methodSignature {
    value List<T> items;
    value C context;
    static Method<T,C,R> method;
    output List<R> results;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation orderedMap;
    arguments {
      items = inputs.items;
      context = inputs.context;
      method = inputs.method;
    }
  }
}
```

### model_library/Standard Library/Collections/Range.mt

Role: primitive. Action: replace.

```mt-proposal
MT Range {
  descriptor { version "0.6"; usage Template; implementation Primitive; }
  methodSignature {
    value Integer start;
    value Integer step;
    value Integer count;
    output List<Integer> values;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation integerSeries;
    arguments {
      start = inputs.start;
      step = inputs.step;
      count = inputs.count;
    }
  }
}
```

### model_library/Standard Library/Collections/Count.mt

Role: primitive. Action: replace.

```mt-proposal
MT Count<T> {
  descriptor { version "0.6"; usage Template; implementation Primitive; }
  methodSignature {
    value List<T> items;
    output Integer count;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation listCount;
    arguments {
      items = inputs.items;
    }
  }
}
```

### model_library/Standard Library/Collections/ZipStrict.mt

Role: primitive. Action: new.

```mt-proposal
MT ZipStrict<A,B> {
  descriptor { version "0.6"; usage Template; implementation Primitive; }
  methodSignature {
    value List<A> left;
    value List<B> right;
    output List<Records.Pair<A,B>> pairs;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation zipStrict;
    arguments {
      left = inputs.left;
      right = inputs.right;
    }
  }
}
```

### model_library/Standard Library/Collections/Enumerate.mt

Role: primitive. Action: new.

```mt-proposal
MT Enumerate<T> {
  descriptor { version "0.6"; usage Template; implementation Primitive; }
  methodSignature {
    value List<T> items;
    value Integer start;
    value Integer step;
    output List<Records.Indexed<T>> indexed;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation enumerateOrdered;
    arguments {
      items = inputs.items;
      start = inputs.start;
      step = inputs.step;
    }
  }
}
```

### model_library/Standard Library/Collections/Project.mt

Role: primitive. Action: new.

```mt-proposal
MT Project<T,F> {
  descriptor { version "0.6"; usage Template; implementation Primitive; }
  methodSignature {
    value List<T> items;
    static Field<T,F> field;
    output List<F> values;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation projectField;
    arguments {
      items = inputs.items;
      field = inputs.field;
    }
  }
}
```

### model_library/Standard Library/Collections/SortBy.mt

Role: primitive. Action: new.

```mt-proposal
MT SortBy<T,K> {
  descriptor { version "0.6"; usage Template; implementation Primitive; }
  methodSignature {
    value List<T> items;
    value List<K> keys;
    value Boolean ascending;
    value Boolean requireDistinct;
    output List<T> ordered;
    output List<Integer> order;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation sortByKeys;
    arguments {
      items = inputs.items;
      keys = inputs.keys;
      ascending = inputs.ascending;
      requireDistinct = inputs.requireDistinct;
    }
  }
}
```

### model_library/Standard Library/Math/AddReal.mt

Role: primitive. Action: replace.

```mt-proposal
MT AddReal {
  descriptor { version "0.6"; usage Template; implementation Primitive; }
  methodSignature {
    value Real left;
    value Real right;
    output Real sum;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation addReal;
    arguments {
      left = inputs.left;
      right = inputs.right;
    }
  }
}
```

### model_library/Standard Library/Math/MultiplyReal.mt

Role: primitive. Action: replace.

```mt-proposal
MT MultiplyReal {
  descriptor { version "0.6"; usage Template; implementation Primitive; }
  methodSignature {
    value Real left;
    value Real right;
    output Real product;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation multiplyReal;
    arguments {
      left = inputs.left;
      right = inputs.right;
    }
  }
}
```

### model_library/Standard Library/Math/SubtractInteger.mt

Role: primitive. Action: replace.

```mt-proposal
MT SubtractInteger {
  descriptor { version "0.6"; usage Template; implementation Primitive; }
  methodSignature {
    value Integer left;
    value Integer right;
    output Integer difference;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation subtractInteger;
    arguments {
      left = inputs.left;
      right = inputs.right;
    }
  }
}
```

### model_library/Standard Library/Math/DivideInteger.mt

Role: primitive. Action: replace.

```mt-proposal
MT DivideInteger {
  descriptor { version "0.6"; usage Template; implementation Primitive; }
  methodSignature {
    value Integer numerator;
    value Integer denominator;
    output Real quotient;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation divideInteger;
    arguments {
      numerator = inputs.numerator;
      denominator = inputs.denominator;
    }
  }
}
```

### model_library/Standard Library/Math/ScaleAngle.mt

Role: primitive. Action: replace.

```mt-proposal
MT ScaleAngle {
  descriptor { version "0.6"; usage Template; implementation Primitive; }
  methodSignature {
    value Angle angle;
    value Real factor;
    output Angle scaled;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation scaleAngle;
    arguments {
      angle = inputs.angle;
      factor = inputs.factor;
    }
  }
}
```

### model_library/Standard Library/Math/Sin.mt

Role: primitive. Action: replace.

```mt-proposal
MT Sin {
  descriptor { version "0.6"; usage Template; implementation Primitive; }
  methodSignature {
    value Angle angle;
    output Real value;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation sine;
    arguments {
      angle = inputs.angle;
    }
  }
}
```

### model_library/Standard Library/Math/MultiplyLength.mt

Role: primitive. Action: new.

```mt-proposal
MT MultiplyLength {
  descriptor { version "0.6"; usage Template; implementation Primitive; }
  methodSignature {
    value Length length;
    value Real factor;
    output Length product;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation multiplyLength;
    arguments {
      length = inputs.length;
      factor = inputs.factor;
    }
  }
}
```

### model_library/Standard Library/Collections/ScaleLength.mt

Role: composition. Action: replace.

```mt-proposal
MT ScaleLength {
  descriptor { version "0.6"; usage Template; implementation Composition; }
  methodSignature {
    value Length length;
    value Real factor;
    output Length scaled source geometry.multiply.product;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Math.MultiplyLength multiply { length = inputs.length; factor = inputs.factor; };
  }
}
```

### model_library/Standard Library/Math/FractionAtIndex.mt

Role: callable adapter. Action: new.

```mt-proposal
MT FractionAtIndex {
  descriptor { version "0.6"; usage Template; implementation Composition; }
  methodSignature {
    value Integer item;
    value Integer context;
    output Real result source geometry.divide.quotient;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Math.DivideInteger divide { numerator = inputs.item; denominator = inputs.context; };
  }
}
```

### model_library/Standard Library/Math/ScaleLengthItem.mt

Role: callable adapter. Action: new.

```mt-proposal
MT ScaleLengthItem {
  descriptor { version "0.6"; usage Template; implementation Composition; }
  methodSignature {
    value Real item;
    value Length context;
    output Length result source geometry.scale.scaled;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Collections.ScaleLength scale { length = inputs.context; factor = inputs.item; };
  }
}
```

### model_library/Standard Library/Math/SinusoidalFactor.mt

Role: composition. Action: retain modelling law; annotate role.

```mt-proposal
MT SinusoidalFactor {
  descriptor { version "0.6"; usage Template; implementation Composition; }
  methodSignature {
    value Real fraction;
    value Ratio variation;
    output Real factor source geometry.result.sum;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Math.ScaleAngle angle { angle = 360 deg; factor = inputs.fraction; };
    module Math.Sin wave { angle = geometry.angle.scaled; };
    module Math.MultiplyReal amplitude { left = inputs.variation; right = geometry.wave.value; };
    module Math.AddReal result { left = 1; right = geometry.amplitude.product; };
  }
}
```

### model_library/Standard Library/Math/SinusoidalFactorItem.mt

Role: callable adapter. Action: new.

```mt-proposal
MT SinusoidalFactorItem {
  descriptor { version "0.6"; usage Template; implementation Composition; }
  methodSignature {
    value Real item;
    value Ratio context;
    output Real result source geometry.law.factor;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Math.SinusoidalFactor law { fraction = inputs.item; variation = inputs.context; };
  }
}
```

### model_library/Standard Library/Collections/StationFromPair.mt

Role: callable adapter / station modelling. Action: new.

```mt-proposal
MT StationFromPair {
  descriptor { version "0.6"; usage Template; implementation Composition; }
  methodSignature {
    value Records.Indexed<Records.Pair<Length,Length>> item;
    value Records.Unit context;
    output Records.Station result source geometry.station.result;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Records.Vector3<Real> normal { x = 1; y = 0; z = 0; };
    module Records.Station station {
      index = inputs.item.index;
      position = inputs.item.value.left;
      radius = inputs.item.value.right;
      normal = geometry.normal.result;
    };
  }
}
```

### model_library/Standard Library/Collections/StationPairs.mt

Role: composition. Action: replace.

```mt-proposal
MT StationPairs {
  descriptor { version "0.6"; usage Template; implementation Composition; }
  methodSignature {
    value List<Length> positions;
    value List<Length> radii;
    output List<Records.Station> stations source geometry.stations.results;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Collections.ZipStrict<Length,Length> pairs { left = inputs.positions; right = inputs.radii; };
    module Collections.Enumerate<Records.Pair<Length,Length>> indexed {
      items = geometry.pairs.pairs; start = 0; step = 1;
    };
    module Records.Unit unit {};
    module Collections.Map<Records.Indexed<Records.Pair<Length,Length>>,Records.Unit,Records.Station> stations {
      items = geometry.indexed.indexed;
      context = geometry.unit.result;
      method = Collections.StationFromPair;
    };
  }
}
```

### model_library/Standard Library/Collections/SortStations.mt

Role: composition. Action: replace.

```mt-proposal
MT SortStations {
  descriptor { version "0.6"; usage Template; implementation Composition; }
  methodSignature {
    value List<Records.Station> stations;
    output List<Records.Station> stations source geometry.sort.ordered;
    output List<Integer> order source geometry.sort.order;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Collections.Project<Records.Station,Length> keys {
      items = inputs.stations; field = Records.Station.position;
    };
    module Collections.SortBy<Records.Station,Length> sort {
      items = inputs.stations; keys = geometry.keys.values;
      ascending = true; requireDistinct = true;
    };
  }
}
```

### model_library/Standard Library/Collections/LinearStations.mt

Role: composition. Action: replace.

```mt-proposal
MT LinearStations {
  descriptor { version "0.6"; usage Template; implementation Composition; }
  methodSignature {
    value Integer count source configuration.count;
    value Length length source configuration.length;
    value Length radius source configuration.radius;
    value Ratio variation source configuration.variation;
    output List<Records.Station> stations source geometry.pairs.stations;
    output List<Length> positions source geometry.positions.results;
    output List<Length> radii source geometry.radii.results;
    output Integer count source geometry.size.count;
  }
  configuration {
    parameter Integer count domain [2, 64] default 7;
    parameter Length length domain [0.01 m, 100 m] default 10 m;
    parameter Length radius domain [0.01 m, 10 m] default 1 m;
    parameter Ratio variation domain [0, 0.9] default 0.3;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Collections.Range indices { start = 0; step = 1; count = inputs.count; };
    module Math.SubtractInteger steps { left = inputs.count; right = 1; };
    module Collections.Map<Integer,Integer,Real> fractions {
      items = geometry.indices.values; context = geometry.steps.difference;
      method = Math.FractionAtIndex;
    };
    module Collections.Map<Real,Length,Length> positions {
      items = geometry.fractions.results; context = inputs.length;
      method = Math.ScaleLengthItem;
    };
    module Collections.Map<Real,Ratio,Real> factors {
      items = geometry.fractions.results; context = inputs.variation;
      method = Math.SinusoidalFactorItem;
    };
    module Collections.Map<Real,Length,Length> radii {
      items = geometry.factors.results; context = inputs.radius;
      method = Math.ScaleLengthItem;
    };
    module Collections.StationPairs pairs { positions = geometry.positions.results; radii = geometry.radii.results; };
    module Collections.Count<Integer> size { items = geometry.indices.values; };
  }
}
```

### model_library/Standard Library/Geometry/02Points/PointXYZ.mt

Role: native geometry primitive. Action: retain existing source/interface.

```mt-proposal
MT PointXYZ {
  naturalLanguage {
    summary "Creates a three-dimensional Cartesian point from configurable coordinates.";
    aliases {
      "point";
      "Cartesian point";
    }
    concepts {
      Geometry.Point3D;
    }
  }

  methodSignature {
    value Length x source configuration.x;
    value Length y source configuration.y;
    value Length z source configuration.z;
    output Point point;
    objectMapping {
      x = coordinates[0];
      y = coordinates[1];
      z = coordinates[2];
    }
  }

  configuration {
    parameter Length x domain [-1000 m, 1000 m] default 0 m;
    parameter Length y domain [-1000 m, 1000 m] default 0 m;
    parameter Length z domain [-1000 m, 1000 m] default 0 m;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation pointXYZ;
    arguments {
      x = inputs.x;
      y = inputs.y;
      z = inputs.z;
    }
  }


  annotation {
    diagram {
      canvas width 600 height 360;
      place resultInterface x 430 y 150;
    }
    parameterView x tab "Position" group "Coordinates";
    parameterView y tab "Position" group "Coordinates";
    parameterView z tab "Position" group "Coordinates";
    preferredView diagram;
  }
}
```

### model_library/Standard Library/Geometry/03Planes/PlaneThroughPointNormal.mt

Role: native geometry primitive. Action: retain existing source/interface.

```mt-proposal
MT PlaneThroughPointNormal {
  naturalLanguage {
    summary "Creates a plane through a point with a directed normal vector.";
    concepts { Geometry.Plane; Geometry.Point3D; }
  }
  methodSignature {
    input Point point cardinality [1, 1];
    value Real nx source configuration.nx;
    value Real ny source configuration.ny;
    value Real nz source configuration.nz;
    output Plane plane;
  }
  configuration {
    parameter Real nx default 0;
    parameter Real ny default 0;
    parameter Real nz default -1;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation planeThroughPointNormal;
    arguments {
      point = inputs.point;
      normal = [inputs.nx, inputs.ny, inputs.nz];
    }
  }
}
```

### model_library/Standard Library/Geometry/05Profiles/CircleProfile.mt

Role: native geometry primitive. Action: retain existing source/interface.

```mt-proposal
MT CircleProfile {
  naturalLanguage {
    summary "Creates a circular closed profile centered at an input point on an input plane.";
    concepts {
      Geometry.ClosedProfile;
    }
  }

  methodSignature {
    input Point centerPoint cardinality [1, 1];
    input Plane plane cardinality [1, 1];
    value Length radius source configuration.radius;
    output Profile profile;
  }

  configuration {
    parameter Length radius domain [0.001 m, 500 m] default 0.5 m;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation circleProfile;
    arguments {
      center = inputs.centerPoint;
      plane = inputs.plane;
      radius = inputs.radius;
    }
  }

}
```

### model_library/Standard Library/Geometry/05Profiles/CircularSection.mt

Role: composition. Action: retain three-call implementation.

```mt-proposal
MT CircularSection {
  descriptor { version "0.6"; usage Template; implementation Composition; }
  methodSignature {
    value Length position source configuration.position;
    value Length radius source configuration.radius;
    value Real nx source configuration.nx;
    value Real ny source configuration.ny;
    value Real nz source configuration.nz;
    output Profile profile source geometry.circle.profile;
  }
  configuration {
    parameter Length position default 0 m;
    parameter Length radius domain [0.001 m, 500 m] default 1 m;
    parameter Real nx default 1;
    parameter Real ny default 0;
    parameter Real nz default 0;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Points.PointXYZ center { x = inputs.position; y = 0 m; z = 0 m; };
    module Geometry.Planes.PlaneThroughPointNormal plane {
      point = geometry.center.point; nx = inputs.nx; ny = inputs.ny; nz = inputs.nz;
    };
    module Geometry.Profiles.CircleProfile circle {
      centerPoint = geometry.center.point; plane = geometry.plane.plane; radius = inputs.radius;
    };
  }
}
```

### model_library/Standard Library/Geometry/05Profiles/SectionForStation.mt

Role: callable adapter. Action: new.

```mt-proposal
MT SectionForStation {
  descriptor { version "0.6"; usage Template; implementation Composition; }
  methodSignature {
    value Records.Station item;
    value Records.Unit context;
    output Profile result source geometry.section.profile;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Profiles.CircularSection section {
      position = inputs.item.position; radius = inputs.item.radius;
      nx = inputs.item.normal.x; ny = inputs.item.normal.y; nz = inputs.item.normal.z;
    };
  }
}
```

### model_library/Standard Library/Geometry/05Profiles/CircularSections.mt

Role: composition. Action: replace.

```mt-proposal
MT CircularSections {
  descriptor { version "0.6"; usage Template; implementation Composition; }
  methodSignature {
    value List<Records.Station> stations;
    output List<Profile> profiles source geometry.sections.results;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Records.Unit unit {};
    module Collections.Map<Records.Station,Records.Unit,Profile> sections {
      items = inputs.stations; context = geometry.unit.result;
      method = Geometry.Profiles.SectionForStation;
    };
  }
}
```

### model_library/Standard Library/Geometry/07Operations/LoftCircularProfiles.mt

Role: primitive. Action: new.

```mt-proposal
MT LoftCircularProfiles {
  descriptor { version "0.6"; usage Template; implementation Primitive; }
  methodSignature {
    value List<Profile> profiles;
    value Boolean ruled;
    value Boolean solid;
    output Surface surface;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation loftCircularProfiles;
    arguments {
      profiles = inputs.profiles;
      ruled = inputs.ruled;
      solid = inputs.solid;
    }
  }
}
```

### model_library/Standard Library/Geometry/07Operations/LoftSurface.mt

Role: compatibility composition. Action: replace; preserve class and surface port.

```mt-proposal
MT LoftSurface {
  descriptor { version "0.6"; usage Template; implementation Composition; }
  methodSignature {
    value List<Profile> profiles;
    value Boolean ruled source configuration.ruled;
    value Boolean solid source configuration.solid;
    output Surface surface source geometry.loft.surface;
  }
  configuration {
    parameter Boolean ruled default true;
    parameter Boolean solid default false;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Operations.LoftCircularProfiles loft {
      profiles = inputs.profiles; ruled = inputs.ruled; solid = inputs.solid;
    };
  }
}
```

### model_library/User Library/GrasshopperBenchmarks/library/VariablePipe.mt

Role: benchmark composition. Action: replace.

```mt-proposal
MT VariablePipe {
  descriptor { version "0.6"; usage Template; implementation Composition; }
  methodSignature {
    value Integer stationCount source configuration.stationCount;
    value Length length source configuration.length;
    value Length radius source configuration.radius;
    value Ratio variation source configuration.variation;
    output Surface skin source geometry.loft.surface;
    output List<Records.Station> stations source geometry.ordered.stations;
    output List<Profile> sections source geometry.sections.profiles;
    output Integer count source geometry.size.count;
  }
  configuration {
    parameter Integer stationCount domain [2, 64] default 7;
    parameter Length length domain [0.01 m, 100 m] default 10 m;
    parameter Length radius domain [0.01 m, 10 m] default 1 m;
    parameter Ratio variation domain [0, 0.9] default 0.3;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Collections.LinearStations stations {
      count = inputs.stationCount; length = inputs.length;
      radius = inputs.radius; variation = inputs.variation;
    };
    module Collections.SortStations ordered { stations = geometry.stations.stations; };
    module Collections.Count<Records.Station> size { items = geometry.ordered.stations; };
    module Geometry.Profiles.CircularSections sections { stations = geometry.ordered.stations; };
    module Geometry.Operations.LoftSurface loft {
      profiles = geometry.sections.profiles; ruled = true; solid = false;
    };
  }
}
```

### model_library/User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt

Role: instance. Action: retain wrapper; update version/type-compatible dependencies.

```mt-proposal
MT B1VariableThicknessPipe {
  descriptor { version "0.6"; usage Instance; }
  configuration {
    parameter Integer stationCount domain [2, 64] default 7;
    parameter Length length domain [0.01 m, 100 m] default 10 m;
    parameter Length radius domain [0.01 m, 10 m] default 1 m;
    parameter Ratio variation domain [0, 0.9] default 0.3;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module GrasshopperBenchmarks.library.VariablePipe pipe {
      stationCount = configuration.stationCount; length = configuration.length;
      radius = configuration.radius; variation = configuration.variation;
    };
  }
}
```

## Optional explicit multiple-output example (three additional proposed files)

This example is complete and uses only definitions above plus the three files below.
It is not required to migrate B1, and does not change CircularSection's public profile-only
contract. CircularSectionSets exposes exactly three explicitly declared list ports.

The Map here still has one declared results port of type List<Records.SectionResult>.
The three Project calls are normal visible nodes. The outer class's profiles, planes
and centers ports come from its own MT signature, not from selected-child discovery.

### model_library/Standard Library/Records/SectionResult.mt

```mt-proposal
MT SectionResult {
  descriptor { version "0.6"; usage Template; implementation RecordConstructor; }
  recordSchema {
    field Point center;
    field Plane plane;
    field Profile profile;
  }
  methodSignature {
    value Point center;
    value Plane plane;
    value Profile profile;
    output Records.SectionResult result;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation constructRecord;
    arguments { center = inputs.center; plane = inputs.plane; profile = inputs.profile; }
  }
}
```

### model_library/Standard Library/Geometry/05Profiles/SectionFrameForStation.mt

```mt-proposal
MT SectionFrameForStation {
  descriptor { version "0.6"; usage Template; implementation Composition; }
  methodSignature {
    value Records.Station item;
    value Records.Unit context;
    output Records.SectionResult result source geometry.bundle.result;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Points.PointXYZ center { x = inputs.item.position; y = 0 m; z = 0 m; };
    module Geometry.Planes.PlaneThroughPointNormal plane {
      point = geometry.center.point;
      nx = inputs.item.normal.x; ny = inputs.item.normal.y; nz = inputs.item.normal.z;
    };
    module Geometry.Profiles.CircleProfile circle {
      centerPoint = geometry.center.point; plane = geometry.plane.plane; radius = inputs.item.radius;
    };
    module Records.SectionResult bundle {
      center = geometry.center.point; plane = geometry.plane.plane; profile = geometry.circle.profile;
    };
  }
}
```

### model_library/Standard Library/Geometry/05Profiles/CircularSectionSets.mt

```mt-proposal
MT CircularSectionSets {
  descriptor { version "0.6"; usage Template; implementation Composition; }
  methodSignature {
    value List<Records.Station> stations;
    output List<Profile> profiles source geometry.profiles.values;
    output List<Plane> planes source geometry.planes.values;
    output List<Point> centers source geometry.centers.values;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Records.Unit unit {};
    module Collections.Map<Records.Station,Records.Unit,Records.SectionResult> sections {
      items = inputs.stations; context = geometry.unit.result;
      method = Geometry.Profiles.SectionFrameForStation;
    };
    module Collections.Project<Records.SectionResult,Profile> profiles {
      items = geometry.sections.results; field = Records.SectionResult.profile;
    };
    module Collections.Project<Records.SectionResult,Plane> planes {
      items = geometry.sections.results; field = Records.SectionResult.plane;
    };
    module Collections.Project<Records.SectionResult,Point> centers {
      items = geometry.sections.results; field = Records.SectionResult.center;
    };
  }
}
```

## Source/Node parity required by this proposal

This is implementation work still to do, not a description of the delivered UI.

1. A component palette creates an ordinary module declaration in the MT draft. A record
   constructor, math primitive, Map and composite use the same mutation path. Missing required
   bindings remain visible as unbound draft pins; they do not disable graph authoring.
2. Type-argument selectors edit the module's type application. Static method/field selectors
   edit its static bindings. A field selector is populated from MT recordSchema declarations,
   not from a hard-coded Station table or a Python object inspector.
3. Connecting/disconnecting a wire updates a typed input binding with a source span. Record
   fields can be selected as source pins and persist as paths such as inputs.item.value.left.
4. Context bindings are ordinary typed connections. There is no separate per-item expression
   record, automatic capture detection or automatic shared-input promotion.
5. Changing the mapped method leaves the Map port names intact. A different type contract
   requires an explicit type change/reconnection; old results are invalidated.
6. Expanding a composite edits its defining MT scope. A mapped method's template is shown once;
   runtime item inspection shows instances/provenance separately. A new reusable adapter is a
   reviewable MT definition, never a hidden generated Python function.
7. Creating/editing a record schema updates its explicit constructor contract transactionally.
   Callers are revalidated. Missing fields, type changes and invalid projections cannot retain
   old geometry labelled valid.
8. Each edit is an AST/CST patch that preserves comments, source outside the selected span and
   unrelated declarations. Reparse and compare semantic IR after projection. Layout annotations
   contain positions only.
9. Templates with formal inputs are valid definitions but have no evaluated geometry until
   called with values. Incomplete instance edits remain explicitly unsaved/unbound; saving
   executable instances requires completed valid bindings. No fake default station list.
10. Undo/redo operate on MT draft revisions. Save uses expected file hashes and normal backups;
    reload rebuilds the same graph. Dependencies are included in the evaluation fingerprint.
    An invalid or pending draft may display the last valid mesh only with a clear stale label.
11. Ordinary scalar/list/record/geometry ports share one palette and status vocabulary:
    declared, connected, unbound, evaluating, valid, failed, unsupported or stale. Contract
    presence is not an evaluation-success badge.

A user can still write richer expressions in Source. Such expressions are not silently
converted into a non-editable graph for the canonical B1 path. The MVP B1 definitions above
use ordinary calls, literals and field references exclusively. Existing inline let/map/check
syntax remains a compatibility route with its limitations stated; it is not the design's
authoring acceptance target.

## One execution contract and source of truth

```mermaid
flowchart LR
    S[Saved or unsaved MT] --> A[Parsed source with spans and trivia]
    A --> T[Resolved types, records and generic contracts]
    T --> I[One typed invocation IR]
    I --> N[Node projection]
    N --> P[Validated source patch]
    P --> S
    I --> E[Common evaluator]
    E --> B[Registered general primitives / CAD kernel]
    E --> C[Ordinary MT composition calls]
    B --> R[Typed results and provenance]
    C --> R
    R --> V[3D preview]
    T --> K[Derived SQLite/KG]
```

The interpreter/compiler is allowed to implement language semantics and create temporary
typed specializations. It is not allowed to change the public declarations. Each specialized
signature must equal literal substitution of the declared generic signature. Native contracts
are checked in the same registry; they do not silently bypass signature comparison.

The existing geometry evaluator and value interpreter currently have different supported
call paths. The repair should normalize them behind one invocation boundary, retaining
tested point/line and native-kernel functionality. A second evaluator for a new DSL would
repeat the problem rather than establish parity.

No recipe, node graph, constructor record or generated instance becomes an independently
persisted source model. Kernel meshes/BReps are derived artifacts. KG/SQL indexes describe
the source/type graph and do not validate geometry by themselves.

### Identity, order and invalidation

List order is explicit at every operation. Sort retains the complete Station record and
its index; order exposes the permutation. A generated result records the method-definition
revision, instance path, declared output port, input collection ordinal, input record/provenance
and source span. Count changes preserve surviving ordinal paths and remove invalid selections.

Ordinal identity is not automatically stable under arbitrary reorder. Preserve the source
record index in provenance and clear/rebind a selection only after confirming it refers to
the same input record. A general user-selected identity-key facility is future work; do not
claim it implemented by interpreting every record's index field in Python.

## Compatibility and migration risks

- These generic/type/schema/static constructs are not today's grammar. They must be introduced
  as a validated language revision, with parser errors for unsupported versions.
- The three retained native geometry leaves still use the existing input/cardinality syntax
  and explicit configuration defaults. Normalize singleton geometry inputs to the common
  typed-call IR; retain their MT source/interfaces. Classify operation-only bodies as primitive
  when old descriptor metadata is absent. Do not require a cosmetic rewrite to call them.
- Bare Station currently means a Python schema with normal:List<Real>. Proposed Records.Station
  has a nominal MT schema and normal:Records.Vector3<Real>. This is a real data-shape/API change,
  not a safe rename. Update the complete B1 dependency chain together, retain the old reader for
  older source, and provide an explicit versioned conversion if an old caller is found.
  Do not silently alias the two incompatible normal shapes.
- A current repository search found collection/Station references in the B1 chain and its
  standard helpers. Re-scan all scoped callers before migration; do not infer no external users.
- Old Map calls use itemType/bindings and expose selected-method output names. Migration must
  create explicit adapters/context types where necessary, replace output references with
  results or explicit Project exports, preview the patch, and compare geometry.
- Preserve the old Range count-only behaviour for old source versions. New Range calls have
  explicit start/step/count. Do not change old files merely by loading them.
- LoftSurface keeps its class name and surface port through a wrapper. It gains explicit
  Boolean instance inputs with MT defaults. The circular-only backend restriction remains.
  Native solid/smooth support is not asserted merely because a flag exists.
- Preserve the original three benchmark models and aircraft templates unchanged until
  compatibility tests support a deliberate migration. A parser/type-system change is shared
  infrastructure, so backward-compatibility tests are required even when B1 alone is migrated.
- The adapters add source files and graph layers. Show those layers clearly and offer normal
  reusable-component creation; do not hide the cost under a new special canvas representation.

## Implementation plan after design review

| Stage | Concrete work | Files/components affected | Exit evidence |
|---|---|---|---|
| 1. Contract tests | Add failures for declared Map output fidelity, new MT records, explicit Range policy and graph parity | New architecture acceptance tests; retain current geometry tests | Tests fail for the right architectural reasons on the current implementation |
| 2. Types and records | Parse recursive types, generic parameters, static bindings, record schemas and Boolean ports | mt_descriptor.py, kg2_methods.py, mt_port_types.py, shared contract IR | Custom records compile from MT without a Python edit; no unknown syntax skipped |
| 3. Invocation | Replace port-name rewriting/capture heuristics with typed Method<T,C,R>; unify native/composite calls | mt_collection_components.py, mt_composites.py, mt_descriptor_compile.py, mt_compute.py, mt_value_evaluator.py, recipe_contract.py | Map always exposes results; native and authored adapters share the same call path |
| 4. Source authoring | One span-preserving edit route for modules, type args, schema fields and connections | mt_model_source.py, studio_source_editing.py, source-document/AST code; retire Map/Count-only semantics in studio_collection_editing.py | Parse-project-parse semantic equality; comments/unrelated source preserved |
| 5. Node controls | Type/static selectors, record constructors/field pins, uniform graph roles and draft diagnostics | NodeModeller.jsx, componentPorts.js, LibraryWorkspace.jsx, useModelEditing.js; replace class-specific CollectionCallEditor behaviour | Build StationPairs/SortStations/Map on canvas and save/reopen from MT only |
| 6. MT migration | Install the reviewed definitions in small batches and migrate only B1 callers | The 38-file closure above, preserving retained leaves | Same nominal circles, ordering and independently checked native loft |
| 7. Knowledge and agent paths | Index schemas/generic refs/contracts; tools inspect/author the same IR and MT patches | mt_index_extract.py, mt_knowledge.py, KG UI and deterministic construction tools as needed | No compiler-invented public ports in discovery, planning or apply |
| 8. Regression and acceptance | Exercise saved/unsaved authoring, geometry, preview and original models | Backend, UI and browser checks; eight-case benchmark manifest | Explicit pass/partial/unsupported matrix; no inferred GH equivalence |

The first implementation milestone after review should be **a thin end-to-end subset of
stages 1–5**: one MT-defined record, one callable adapter and a signature-faithful Map,
created/connected on the canvas, saved and reopened from MT. Begin with the failing contract
tests and type/schema parsing, but do not present those declarations alone as the completed
milestone. Do not migrate all 38 B1 definitions before this source/graph/evaluation proof.
Geometry improvements and B2–B5 remain separate.

## Acceptance checks that decide completion

These are proposed requirements, not tests passed by this document.

1. Create Records.Station and a differently shaped custom record entirely in MT. Use them in
   lists, constructor nodes, field selectors and Map with no Python source edit.
2. For Map<Integer,Integer,Real>, the instance outputs exactly results:List<Real>.
   For Map<Records.Station,Records.Unit,Profile>, it outputs exactly results:List<Profile>.
   Compiling, opening, indexing, planning, evaluating and reopening cannot rename either port.
3. A selected method with undeclared/extra callable ports is rejected, or is wrapped by an
   explicitly authored MT adapter. Its outputs cannot appear implicitly on Map.
4. Range(start=10,step=-2,count=3) yields [10,8,6]; zero count is empty; zero step repeats;
   changing these inputs in Node changes the MT source and results.
5. Zip rejects unequal lengths. Sort retains index/radius/position pairing, honours direction
   and duplicate policy, and exposes the exact permutation.
6. Build StationPairs and SortStations through ordinary nodes. Close and reopen from saved
   MT alone; see the same components, field bindings, outputs and runtime values.
7. Build or rewire VariablePipe entirely through the canvas using the proposed library.
   Its source contains the reviewed module chain with no hidden binding-expression object.
8. Change the radius law by replacing/reconnecting ordinary MT math calls and change the normal
   by editing the MT Vector3 constructor. Native geometry must change without a Python edit.
9. Save/reload and source roundtrip twice; comments and unrelated sections survive. A stale
   file hash rejects overwrite. A changed dependency invalidates old evaluation results.
10. Independently check circles, actual native sections, bounds, area, shape validity and BRep
    reload. Three.js must display the native result; a missing backend yields unsupported.
11. Check count increases/decreases and sorting/selection provenance. Removed or reordered
    items must not silently select a different generated object.
12. Test optional CircularSectionSets: only profiles, planes and centers are public;
    they connect independently to compatible consumers and remain private otherwise.
13. Keep RibFrameRectangles, StraightWall, ThreeSectionWing and ConceptAircraft/Wing/Fuselage
    regressions in scope. B2–B5 remain explicit unimplemented cases until separately built.
14. Compare against fixed numerical GH reference measurements before claiming benchmark
    equivalence. A valid native loft alone does not establish that equivalence.

## Review outcome requested before runtime work

The concrete choices to review are:
- General registered primitives are acceptable, with fully explicit contracts/policies.
- Map keeps one declared results port; multiple output lists are explicit outer MT exports.
- MT-defined records and the item/context/result callable adapter protocol are the foundation.
- All canonical B1 composition uses the normal editable graph, with MT as the only durable model.

This document supplies the source/graph design for that review. It does not approve itself,
start implementation, claim the proposed grammar parses, or claim these acceptance checks pass.

Document checks: all module and static method-definition references in the 38 required plus
three optional definitions resolve within the proposed inventory; their braces are balanced.
These are dependency/document checks, not parsing or typechecking by an implemented MT 0.6
compiler. The audit separately records the current parser's rejection of the generic header.
