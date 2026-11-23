# Modular industrial robot

For the new five-preset Universal Robots case, open **UniversalRobot** in this
project and follow [UR Series controls, data sources and limits](UR_SERIES.md).

Open **ModularIndustrialRobot → ModularIndustrialRobot** in LOOM. The model
generates 4–7 independently configurable revolute joints. The default is six.
MT source is the durable model; changing Configure or the 3D Inspector edits
that same draft. Save the MT file to persist the result.

## Try this

1. Open **3D → Inspector → Instances → Robot joints** and expand `joint_03`.
2. Change **Actuator** from `FHA17C` to `FHA25C`, then to `FHA14CMini`.
   Both its outgoing link's output adapter and the preceding link's receiving
   housing change. Other joints keep their selected actuators.
3. Change **Length**, entering a unit, for example `0.45 m`. This is the
   joint-centre distance; all downstream frames and geometry follow it.
4. Change **Angle**, for example `20 deg`, or select `OffsetHollowLink` under
   **Link**. The alternative link has a lateral elbow and reuses the same
   actuator adapters and receiving housing.
5. In **Configure → Parameters**, set `axisCount` to 4, then 7. Settings for
   inactive rows remain in `configuration.joints`. Returning to seven axes
   restores those named rows.
6. Inspect **MT source**, save, and reopen. Actuator selections, link selections,
   lengths and angles are explicit values in each named joint record.

The record table in Configure also edits the same values. There is no separate
robot canvas or Python robot factory. A failed dimensional check rejects the
proposed edit; it does not save a broken model as a successful update.

## Supplier interfaces

The initial choices use the Harmonic Drive FHA family, with dimensions taken
from the manufacturer's drawings. These are reduced external seat geometries,
not complete manufacturer CAD models. All dimensions are written in the vendor
MTs under `Standard Library/Geometry/Robotics/Vendors/HarmonicDrive`.

| MT choice | Receiving shape | Housing mounting circle | Mounting pattern | Drawing |
| --- | --- | --- | --- | --- |
| `FHA17C` | Round | Ø118 mm | 6 holes | [FHA-17C](https://www.harmonicdrive.net/_hd/Content/caddownloads/dxf/fha_actuators/fha-17c.pdf) |
| `FHA25C` | Round | Ø142 mm | 8 holes | [FHA-25C](https://www.harmonicdrive.net/_hd/Content/caddownloads/dxf/fha_actuators/fha-25c.pdf) |
| `FHA14CMini` | Clipped square | Ø88 mm | 4 holes | [FHA Mini, printed page 10](https://www.harmonicdrive.net/_hd/content/documents/fha_mini.pdf) |

The chosen variants are the standard incremental, no-brake drawing envelopes.
Threads are represented by plain bores; casting fillets, motor/gear internals
and electrical connectors are omitted. The Mini envelope follows the 75 mm
square clipped by a Ø100 mm circle. Clearance and wall thickness are explicit
parameters. Cable windows are modelled, but a continuous internal cable route
through the assembled robot has not been validated.

## MT layers

| Layer | Responsibility |
| --- | --- |
| User `ModularIndustrialRobot.mt` | Named settings, axis count, ordered instantiation, accumulated results and Inspector annotation |
| `Geometry.Robotics.Components.SerialJoint` | Invoke the selected actuator and link, place stator/rotor, emit the next frame |
| `Geometry.Robotics.Kinematics.SerialAxisLayout` / `NextJointFrame` | Explicit layouts for each axis count and centre-to-centre placement |
| `Geometry.Robotics.Links.StraightHollowLink` / `OffsetHollowLink` | Replaceable constructions sharing `AdaptiveLink` |
| `Geometry.Robotics.Links.AdaptiveLink` | Current output flange, hollow beam, next receiving housing, clearance subtraction |
| `Geometry.Robotics.Links.ActuatorCarrier` | Supplier-shaped seat, pilot opening, mounting pattern and service window |
| `Geometry.Robotics.Actuators.*` | Reduced stator and rotor volumes with bores and holes |
| `Geometry.Robotics.Vendors.HarmonicDrive.*` | Explicit supplier dimension records |
| `Geometry.Robotics.Interfaces.*` | Required actuator, link and joint contracts |
| `Geometry.*` | Generic native geometry and frame operations |

Each actuator must explicitly implement `RotaryActuatorConstructor`; each link
must explicitly implement `RobotLinkConstructor`. The `parameterChoices`
annotations constrain the corresponding record fields to those interfaces.
Matching ports alone do not make a class eligible. Python provides generic
record typing, method invocation and native geometry translation. The MTs
contain the dimensional choices, adapter construction, holes, loops and
kinematic equations.

## Acceptance and limits

Run from the repository root:

```powershell
.\.venv\Scripts\python.exe -B -m unittest tests.test_modular_robot -v
node ui/test-modular-robot.mjs
```

The browser test expects LOOM on port 3031 and Chrome installed. It tests draft
edits without saving them. Python tests save/reopen a private temporary copy.
Screenshots are written to `output/modular-robot/`.

Verified: all four axis counts, valid closed native solids and preview meshes;
independent actuator/link selection; both adjacent link interfaces adapting;
adjacent stator/rotor seat clearance by native volume intersection; output bolt
holes and clipped-square geometry; independent matrix-reference forward
kinematics; explicit interface enforcement; dimensional rejection; persistence
of choices and inactive rows.

Acceptance record, 20 November 2026:

| Check | Result |
| --- | --- |
| Robot acceptance tests, including the upstream-method-field regression | 8 passed |
| Existing typed configuration, Loop and wing-instance tests | 23 passed |
| Standard Library structure and dependency check | Passed |
| Active user-library default execution / declared-input check | All 122 MTs passed |
| Live Chrome: 19/22 meshes, individual actuator edit, seven axes, both node views and module dragging | Passed |

The browser checks draft changes; it does not save them into the supplied
example. Source round-tripping is tested separately against a temporary library.

This is a conceptual geometry and forward-kinematics configurator. It does not
yet calculate load capacity, actuator sizing, stiffness, bearings/fasteners,
fatigue, dynamics, inverse kinematics, global self-collision, motion planning
or robot control. The hollow links are rigid structural concepts; material
flexibility is not simulated. The FLA series is not included in this first set.
The immediate engineering step is actuator sizing and global collision checks
across a defined workspace, followed by manufacturing-detail validation.
