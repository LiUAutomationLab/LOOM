# Native MT descriptor examples

These MT 0.2 examples are executable in the Library review, geometry-goal and
point/line recipe workflow. They exercise the same domain-neutral descriptors
with two small source selections. They are not new CPACS or IFC translators.

| Example | Source selection | Executable skeleton |
| --- | --- | --- |
| ThreeSectionWing.mt | CPACS simpleAircraft.xml, wing UID Wing | Six landmarks, three chords and four section connections: 6 points / 7 lines |
| StraightWall.mt | IFC wall-extruded-solid.ifc, entity #303 | Eight body corners / twelve edges, plus the supplied reference line: 10 points / 13 lines |

The wing retains three sections and all 161 profile samples in the shared
Profiles/SourceAirfoil.mt definition. The wall retains a 5 x 0.27 x 2 m rectangle
and straight-sweep description. Profiles, sections and regions are descriptive;
the renderer currently executes only PointXYZ and TwoPointLine methods.

## Layout

```text
MT Name {
  descriptor       { identity, version, usage, optional source names }
  naturalLanguage  { summary, concepts }
  configuration    { typed parameters and baseline defaults }
  engineering      { product, components, physical parentage }
  geometry         { one frame, imported inputs, direct method modules, relationships }
  annotation       { optional diagram metadata }
}
```

Derived point and line identities are declared by direct library method
modules. Imported sections and profiles remain descriptive inputs. A profile
can be referenced by several sections without copying its sample list.

There is no standalone provenance block. Optional source/sourceFile/sourceId
metadata and Provided/Derived origin are sufficient for this iteration.
Resolved/Placeholder describes fact availability, not successful CAD creation.

## Try It

1. Open Model Library and search ThreeSectionWing or StraightWall.
2. Inspect the methods in Node modeller, MT source, and 3D.
3. Change a parameter and inspect the updated source and wireframe.

The companion SourceAirfoil is a reviewable template, not a standalone product
import. The separate Import CPACS action creates new point/line-only MT source
in a selected User Library project; it does not modify this authored example.

## Semantics And Limits

- Physical parentage is independent of coordinate-frame parentage.
- Each MT file has one right-handed local frame. Constructed geometry is
  positioned through library method inputs, not authored placements. Canonical
  geometry uses metres and angles use radians.
- Numeric/vector arithmetic, angle-aware sin/cos/tan, sample indexing and
  midpoint are supported. Sample indices are zero-based and lists are ordered.
- Imported section positions remain descriptive facts. PointXYZ and other
  method inputs are evaluated in the shared local frame.
- One geometry-bearing component is imported per descriptor in this iteration.
- Symmetry is retained as a fact. The preview shows the authored wing side only.
- Annotation is not rendered as a new diagram layout; existing saved layouts
  are not replaced. Library MT source remains read-only.
- These are selected geometry equivalents, not lossless source replacements.
  No surface, spline, solid or CAD-construction execution is added.
- No IFC importer, source registry, generic adapter framework or document
  extraction is implemented.

## Source Fidelity

### Wing

[Official XML](https://github.com/DLR-SL/CPACS/blob/develop/examples/simpleAircraft.xml),
[CPACS positioning semantics](https://www.cpacs.de/documentation/CPACS_3_4_0_Docs/html/078d005d-1551-0839-b03a-0677c404a45a.htm),
[TiGL positioning implementation](https://github.com/DLR-SC/tigl/blob/main/src/CCPACSPositioning.cpp).

Positioning length is the vector magnitude, not projected span:

```text
dx = length * sin(sweep)
dy = length * cos(sweep) * cos(elevation)
dz = length * cos(sweep) * sin(elevation)
```

Angles affect translation, not section orientation. The second positioning
accumulates from the first positioning. The tip profile element, not the section
frame, has scale 0.5. Expected world leading landmarks are:

| Section | x (m) | y (m) | z (m) |
| --- | --- | --- | --- |
| Root | 2.800000000 | 0.000000000 | 0.500000000 |
| Middle | 2.817449748 | 0.499695414 | 0.500000000 |
| Tip | 3.078916977 | 3.488279508 | 0.500000000 |

The trailing landmark is the midpoint of the two finite-gap trailing samples.
Root/middle chord is 1 m and tip chord is 0.5 m. The sample set retains its open
trailing gap. Skeleton connections are derived straight lines, not claimed to be
source-provided boundary curves. Control surfaces, internal structure, other
components' geometry and materials are outside this selection.

The CPACS wireframe importer uses the same vector-length positioning formula
for supported wing section chains. This authored example additionally retains
descriptive imported sections and a sampled source profile.

### Wall

[Official example](https://standards.buildingsmart.org/IFC/RELEASE/IFC4_3/HTML/annex_e/building-elements/wall-extrusion.html).

Source millimetres are converted to metres. The centered rectangle is translated
by [2.5, 0.135, 0] m: its footprint is x=0..5, y=0..0.27, with the top at z=2.
The supplied reference line is [0,0,0] to [5,0,0]. The wall is contained in a
building, but its coordinates are relative to the file's local frame; no
building transform is fabricated. Its 2D reference line lies at z=0.

Reference-line length and profile-center coordinates remain independent source
facts. No constraint tying them to body dimensions is invented. Material-layer,
type and administrative data are outside this selection.
