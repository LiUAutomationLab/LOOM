# Industrial folding door in LOOM

Implemented 2026-12-07 in `cadagent_mt_only`, branch
`fixes-and-capability-improvements`. Run this checkout on port 3031 and open
**User Library → IndustrialDoor → FoldingDoorConfigurator**.

This is an independent MT implementation inspired by the public
[DynaMaker configurator](https://deployed.dynamaker.com/applications/rXqg6KJGrsi/).
The reference was inspected through its visible controls and 3D preview. No
supplier source code, precise hardware geometry, private rules or exported CAD
was obtained. These are configurable native demonstration solids, not a
manufacturer reconstruction or a production-qualified door.

## Try it

1. Open `FoldingDoorConfigurator` and choose **Configure**.
2. Expand **Opening and layout**. Set width/height, select a layout and enter
   0°, 45° or 90° for closed, partly open or fully folded geometry.
3. Use **Panels and glazing** for thickness, ribs, 0–4 window rows or full
   glazing. Use **Pedestrian door** to select a panel number (0 means none),
   dimensions, handedness and its own opening angle.
4. Choose angle/channel/tube under **Frame and equipment**; enable the
   representative motor or conduit envelopes if wanted. Use **Finishes** for
   independent inside/outside display colours.
5. In **3D**, use **Only** to inspect a group. The same parameters are available
   in the Inspector. Configure edits change the MT draft; **Save** persists them.
   Switching files asks before discarding an unsaved draft.

An open pedestrian door prevents the main assembly from folding. Incompatible
dimensions and glazing/wicket combinations fail MT checks rather than silently
changing the requested model. Window rows are replaced by the wicket opening
on the selected panel; the other panels retain their windows.

| Saved example | Purpose | Native solids |
| --- | --- | ---: |
| `FoldingDoorConfigurator` | Default 4 m × 4 m, 2+2, profiled skins | 99 |
| `TwoLeafOpen` | One-sided 0+2, fully folded | 15 |
| `GlazedEightLeaf` | 8 m, 4+4, two window rows, 45°, blue | 83 |
| `AsymmetricWicket` | 5 m, 3+2, wicket on panel 2, motor/conduit envelopes | 50 |

## Reference capability comparison

| Observed DynaMaker control/behaviour | LOOM implementation | Scope/limit |
| --- | --- | --- |
| Clear width and height | Native geometry changes from MT parameters | Demonstration width 1.2–12 m and height 2–6 m; panel clearance checks also apply |
| Nine panel layouts | 0+2, 2+0, 1+2, 2+1, 2+2, 2+3, 3+2, 3+3, 4+4 | Same observed layout choices |
| Inward/outward opening | Mirrored fold direction | Defined static poses, not a dynamics solver |
| Closed/half/open controls | Continuous configurable angle 0–90° | Numeric Configure control, no play animation or supplier toolbar |
| Panel thickness | Actual layered skins/core and hinge offset changes | Explicit 20–80 mm; no supplier automatic-thickness sizing rule |
| Profiled/plain sheets | Real simplified beads or plain skins | One ribbed toggle applies to both sides; no exact corrugated sheet profiles |
| Angle/U/RHS frame | Three native sections and dimensions | No arbitrary user-defined frame section or supplier section catalogue |
| Already fitted frame | `includeFrame = false` | Frame dimensions still determine the mounting offset |
| 0–4 window rows | Actual through-cuts, bezels and separate glass solids | One centred aperture per panel per row; common size/sill |
| Full glazing | Actual large aperture with frame rim and glazing | Not compatible with the wicket in this implementation |
| Pedestrian door and handedness | Actual aperture, leaf, handle/pins, own angle | One selected panel; 60 mm threshold; no glass-in-wicket option |
| Inside/outside colour | MT-owned display colour on distinct skin solids | Five RAL-labelled approximate sRGB colours; no calibrated coating data |
| Motor and electrical preparation | Optional native component envelopes | No real drive linkage, torque selection, sensors, wiring or safety validation |
| Hardware, seals, lock variants, security, insulation options | Only representative pins, handle and a solid insulation core | Supplier families, installation details and physical performance unsupported |
| BIM, door/frame/welding drawings, shared order link | Not implemented | Reference buttons observed; export formats and output equivalence unverified |
| Customer/order/delivery information | Not implemented | No supplier quotation/order service, pricing or CRM integration |
| Conditional supplier forms and dimension annotations | Grouped typed controls and explicit MT checks | No exact supplier form logic or automatic dimension arrows in the scene |

## Reusable MT architecture

All 18 reusable MT files are under `Standard Library/Geometry/Doors`:

- `FoldingDoor`: layout, repetition, assembly, finishes and checks.
- `Interfaces/FrameConstructor`, `Interfaces/PanelConstructor`: explicit contracts.
- `Frames/AngleFrame`, `ChannelFrame`, `TubeFrame`: reusable native frame classes.
- `Panels/SandwichPanel`: layered leaf, genuine cuts, glazing and wicket assembly.
- `Components/PanelPose`: finite-thickness accordion kinematics.
- `Components/PanelOpenings`, `PerforatedLayer`, `RectangularTrim`, `SheetRibs`:
  reusable aperture/layer/profile construction.
- `Components/SectionMember`, `FrameAssembly`: physical cross-sections and placement.
- `Components/WicketDoor`, `VerticalHinges`, `OperatorPack`, `FinishColor`:
  subassemblies and approximate display palette.

The four User MTs hold defaults and forward explicit inputs to the standard
assembly. Their Modelling view has input boundary → one actual MT instance →
output boundary. Open its definition to inspect the lower layers. The panel
module in the standard assembly explicitly implements `PanelConstructor` and
is replaceable; the product's frame dropdown selects the shared frame builder's
three named profiles. No product-specific React geometry or Python door model
was added.

```text
saved .mt / unsaved MT draft
  → typed catalogue + MT algorithm
  → existing native profile/extrusion/Boolean/cylinder/rigid-placement adapters
  → validated native B-reps + derived triangles
  → Node projection / 3D preview / SQLite-derived KG

Configure and node edits → MT draft → Save → .mt
```

The fold law uses `h = (thickness + gap) / 2`, alternating hinge-face offsets,
and `advance = pitch*cos(angle) + 2*h*sin(angle)`. Pitch is shortened to
`sqrt((width/panelCount)^2 - (thickness+gap)^2)` to reserve the maximum
transverse hinge reach. This is an explicit MT clearance rule; the closed centre
clearance therefore varies with layout and thickness. It is not a supplier rule.

The visible reference did not establish exact kinematics. Our native checks
cover panel-core separation and core-to-jamb interference at the tested poses;
they do not certify every hardware/trim contact or a continuous collision-free
motion for every possible parameter combination.

## Generic LOOM additions

Configure sections and choices are projections of MT annotations:

```mt
annotation {
  parameterGroup "Opening and layout" includes [width,height,layout,openingAngle];
  parameterChoices layout values ["0+2","2+0","2+2","4+4"];
}
```

Choices are authoring suggestions; model validity remains in typed inputs and
MT `check` statements. Existing method/record selectors continue to work.

Native-solid presentation is also authored in MT:

```mt
outputs.outside.color = exteriorColor.hex;
outputs.glazing.color = "#9ad3e6";
outputs.glazing.opacity = 0.35;
outputs.hingePoints.visibility = false;
```

Colour uses a validated `#RRGGBB` String; opacity is a Real in [0,1]. These
properties copy metadata without changing native topology or mutating aliases.
The preview renderer honours them even when output-palette colouring is enabled.
Colour/opacity rendering was implemented and tested for native mesh solids;
optical glass simulation and per-face material assignments are not included.
Camera clipping now follows scene size and orbit distance so millimetre skins
remain distinguishable without hiding their cores.

## Verification

`tests/test_industrial_door.py` covers:

- All nine layouts at 0°, 5°, 45°, 85°, 90°: positive native solids, displayed
  triangles, and independent native core/core and core/frame common volumes.
- Opening-direction symmetry, volume preservation and an MT fold-law edit
  changing the actual hinge coordinates.
- True window/full-glazing holes by independent solid classification.
- Independent wicket movement, incompatible-state rejection, three frame
  section areas/volumes and equipment counts.
- Grouped choices, colour/opacity typing, immutable aliases, KG panel replacement
  discovery, draft-only edits, source save/reopen and saved node positions.

Existing generic configuration, HTTP save/reopen, visibility and canonical
standard-library checks were also exercised. The initial local HTTP test was
blocked by sandbox socket permissions; its socket-enabled rerun passes.

`ui/test-industrial-door.mjs` verifies the actual Configure dropdowns, source
patches, node dragging with the graph still visible, and the 15/83/50-solid
native preset previews. It discards only its own isolated drafts, verifies no
MT file was saved, and captures `output/industrial-door/*.png`.
The scene reconciliation tests check that opacity/colour changes preserve the
existing GPU geometry buffers.

```powershell
.venv\Scripts\python.exe -B -m unittest tests.test_industrial_door -v
node --test ui/test-scene-geometry.mjs ui/test-preview-outputs.mjs
node ui/test-industrial-door.mjs
```

Next useful step: compare the visible configurations with a domain expert and
obtain actual frame/hinge/lock/drive data. Then replace the approximate hardware
MTs and add a real guide/drive mechanism before pursuing production drawings,
BIM export or safety/performance validation.
