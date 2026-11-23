# UR Series configuration

Open **ModularIndustrialRobot → UniversalRobot**. This is a separate six-axis
case beside the original four-to-seven-axis `ModularIndustrialRobot.mt`.
All reusable robotics classes are under **Standard Library → Geometry → Robotics**.

## What to test

1. Open **Configure → Parameters → model**. Choose `UR15`, `UR20`, `UR30`,
   `UR18` or `UR8Long`, then open **3D**. Each builds 20 native solids: base,
   six stators, six rotors, six links and a tool flange.
2. Open **3D → Inspector → Instances → UR joints → elbow**. **Actuator** starts
   at **Use model preset**. Select `HeavyElbowEnvelope` or `FHA17C`. The
   preceding receiving housing and this joint's output adapter/link change.
3. Change the model while keeping that elbow override. Other joints follow
   the selected model; the elbow keeps its explicit choice. Selecting
   **Use model preset** removes the override and follows the new model again.
4. Set the shoulder's **Length scale** to `1.1`: its nominal arm length grows
   by 10%, and downstream frames and geometry follow. The elbow has a separate
   length scale. **Offset scale** changes the corresponding axial spacing.
   A scale of `1` preserves the selected model's published dimensions.
5. Set **Angle**, including the unit, for example `-70 deg`. Each joint has its
   own angle. Select `OffsetRoundHollowLink` under **Link** to try a rounded
   elbow; `RoundHollowLink` restores the straight tubular construction. The
   existing rectangular link alternatives remain available.
6. Inspect **MT source**, save and reopen. The model choice, scales, angles,
   link choices and actuator overrides are written in the same MT file.

Configure → Instances and the 3D Inspector edit the same named records. In source,
`actuator: []` means follow the model, while
`actuator: [Geometry.Robotics.Vendors.HarmonicDrive.FHA17C]` is an explicit
one-class override. The dropdown handles this notation. Changing one row keeps
the other rows. Impossible geometry is rejected instead of being presented as
a successful new solid; not every arbitrary actuator/spacing combination fits.

## Published data and approximations

| Preset | Published nominal reach | Base diameter | Tool bolt pattern |
| --- | --- | --- | --- |
| UR8 Long | 1750 mm | 204 mm | 50 mm circle, 4 × M6 |
| UR15 | 1300 mm | 204 mm | 50 mm circle, 4 × M6 |
| UR18 | 950 mm | 204 mm | 50 mm circle, 4 × M6 |
| UR20 | 1750 mm | 245 mm | 80 mm circle, 6 × M8 |
| UR30 | 1300 mm | 245 mm | 80 mm circle, 6 × M8 |

The signed DH lengths, offsets and twists are transcribed from the
[official UR kinematics table](https://www.universal-robots.com/articles/ur/application-installation/dh-parameters-for-calculations-of-kinematics-and-dynamics/).
Published reach is reference metadata, not a computed reachable-workspace
certificate. These are nominal transforms; factory calibration is not included.

External base/tool dimensions come from the
[official technical data sheets](https://www.universal-robots.com/manuals/EN/HTML/MainLanding/Content/Landingpages/LandingSheets.htm),
including the inspected [UR15 drawing](https://www.universal-robots.com/manuals/EN/DataSheets/UR15_techsheet_pdf_online/UR15_techsheet_en.pdf)
and [UR20 drawing](https://www.universal-robots.com/manuals/EN/DataSheets/UR20_techsheet_pdf_online/UR20_techsheet_en.pdf).
Threaded holes are plain cylindrical bores. Locating pins, sensor shoulders,
electrical connectors and detailed flange thicknesses are simplified or omitted.

**The six `*Envelope` actuator classes are conceptual joint envelopes.** Their
radii, lengths, pilots and cable openings are explicit design assumptions in
their MT files. Internal UR motor/reducer dimensions and mounting patterns have
not been verified; internal bolt counts are therefore zero. These are not
procurement parts or manufacturer internal CAD. The compact and heavy families
give the preset its proportions and can be replaced independently.

The tubular-arm concept is recreated through round hollow beams,
reinforced spherical junctions, receiving pockets and explicit clearance cuts.
This is a parametric approximation of the external form, not a replica of the
castings. Selecting Harmonic Drive creates a customized concept; it does not
establish physical interchangeability with production UR joints.

## Implementation layers

- `UniversalRobot.mt`: selects a preset, applies named joint settings, invokes
  the joint loop, collects results and declares the Inspector projection.
- `Geometry.Robotics.Vendors.UniversalRobots.UR*`: five explicit nominal data
  constructors implementing `URRobotConstructor`.
- `Geometry.Robotics.Components.DHJoint`: composes each joint's frames, reuses
  actuator geometry, and invokes the selected link MT.
- `Geometry.Robotics.Kinematics.DHFrame`: classical DH equations written in MT
  using the generic `Geometry.Planes.ComposeFrame`.
- `RoundHollowLink` and `OffsetRoundHollowLink`: reuse `AdaptiveLink`, including
  its supplier-dependent adapters, receiving housings and cavity subtraction.
- `HollowCylinderBetween`, `HollowTubeBetween` and `HollowElbowBetween`: generic
  Standard Library compositions; their geometry and bores are explicit in MT.
- `URBase` and `URToolFlange`: reusable external interface compositions.

Python translates generic operations and checks native solids. It does not
select a UR model, generate its DH table, decide its contours or build a robot
by class-name dispatch. Face simplification was removed from native union
translation because it damaged valid curved junctions; native topology and
mesh checks remain mandatory.

## Validation and remaining work

```powershell
.\.venv\Scripts\python.exe -B -m unittest tests.test_universal_robot tests.test_modular_robot -v
node ui/test-universal-robot.mjs
```

The tests cover all five presets, native closed solids and meshes, a separate
4×4 matrix reference for DH poses, real tool holes, both adjacent link changes,
local installation clearances, an offset round link, independent settings,
preset fallback and saving/reopening a private temporary library. Browser tests
exercise draft changes without saving the supplied example. Screenshots are
written to `output/universal-robot`.

Acceptance record, 20 November 2026:

| Check | Result |
| --- | --- |
| Five UR acceptance tests, including all five preset solids/poses and native clearance checks | Passed |
| Ten original modular-robot acceptance tests | Passed |
| Standard Library structure and dependency check | Passed |
| Native aircraft regression across sixteen fuselage/wing/rib combinations | Passed |
| Live Chrome: five preset choices, UR15/UR20 previews, individual actuator override/reset, source evidence, project label and both node views | Passed |

Global self-collision across motion, torque/load sizing, stiffness, fatigue,
inverse kinematics, control, continuous cable routing and manufacturing fits
remain outside this geometry/FK case. The immediate next engineering step is
workspace-wide interference checking and actuator sizing against a stated load.
