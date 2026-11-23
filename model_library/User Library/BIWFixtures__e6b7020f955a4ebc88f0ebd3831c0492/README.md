# BIW fixture demonstrators

Open the **BIWFixtures** project in LOOM. The main models are:

| Model | Product | Generated units | Native solids at nominal settings |
| --- | --- | ---: | ---: |
| FloorFixture | Formed tunnel floor and four conceptual crossmember halves | 10 | 54 |
| BodySideFixture | Upright side inner, two door openings, two edge stiffeners | 10 | 52 |
| RailFixture | Kinked longitudinal channel with bottom, closing panel, webs and flanges | 7 | 42 |

The BIW geometry is representative and authored in MT. It is not an OEM vehicle
dataset or a reconstruction from the papers' figures. Geometry and contact
generation live in `library/*Assembly.mt`. The short top-level models connect
those outputs to the same `Geometry.Fixtures.FixtureAssembly`.

See [ACCEPTANCE.md](ACCEPTANCE.md) for the checked criteria and remaining limits.

## What to try

1. Open **FloorFixture -> 3D**. Enable **Color solids by output** to distinguish
   product, base and fixture units. Inspect the tunnel, real datum holes, support
   pads, pedestal mounting holes and clamp arms.
2. In **Configure**, change `width` from `1.45 m` to `1.8 m`, `length` from
   `2.4 m` to `2.8 m`, or `height` from `0.65 m` to `0.8 m`. Contacts, pedestal
   heights, feet and base bounds derive from the changed product dimensions.
3. Set `open` to true. Clamp levers and pads swing together; supports and locators
   retain their contact positions. No separate open-state mesh is stored.
4. Select `RelievedPinLocatorUnitFactory` for `locatorMethod`. Both locator pins
   gain an actual relieved side. The alternative is a simplified relief, not a
   certified diamond pin. The selector lists only explicit locator factories.
5. Select `LongSwingClampFactory` for `clampMethod`. Pedestals move 40 mm farther
   from their contacts, while closed pad faces retain the supplied contacts.
6. Expand **overrides** in Configure. Each named row has `reach` and `open`.
   `[]` inherits; `[220 mm]` or `[true]` overrides only that unit. For example,
   set `floor_clamp_2.open` to `[true]`, leaving the other clamps closed. Restore
   `[]` to inherit again. The fields are MT expressions, including brackets.
7. Save, reopen and inspect MT source. Dimensions, method selections and override
   records persist in that source. SQLite/KG and the preview are derived.
8. Open the other two cases. Change `roofHeight`/`length` on BodySideFixture and
   `bend`/`length` on RailFixture. Their contact frames reuse the same unit library
   in different orientations and at different elevations.

In Node modeller the top-level graph contains the actual product and fixture MT
instances plus declared inputs/outputs. Open their definitions to inspect the
layers. Scripted traversal stays scripted; no invented loop or expression boxes
are added. Method invocation follows the MT factory selected in Configure.

## Checks and limitations

Run from the repository root:

```powershell
.venv\Scripts\python.exe -B -m unittest tests.test_biw_fixtures -v
node ui/test-biw-fixtures.mjs
```

The Python tests isolate source saving in temporary libraries. They verify native
closed solids, meshes, pad alignment, pin clearance and actual holes, dimension
changes, global and individual clamp opening, explicit factory eligibility,
replacement geometry, and MT round-tripping. Nominal closed/open endpoint checks
test product penetration and collisions between distinct fixture units with
native common volumes. They do not evaluate the swept motion between endpoints
or prove collision freedom for every edited configuration.

Screenshots and browser capture evidence are generated in `output/biw-fixtures`.
The browser test changes only its own draft and does not save production models.

These are conceptual fixture proposals. Locating DOF/rank, clamping forces,
stiffness, sheet-metal deformation, GD&T/tolerance propagation, weld-gun paths,
robot reach, loading sequence, fastener design and manufacturing documentation
remain separate tasks. Neither fixture optimization nor automatic datum selection
is implemented. Contact locations are explicit product-authored assumptions.

## Paper basis

- Johansson, Larsson and Tatipala (2017), *Product-Service Systems for Functional
  Offering of Automotive Fixtures: Using Design Automation as Enabler*,
  DOI: 10.1016/j.procir.2017.03.006. Reused the part/reference-point/holder/frame
  breakdown and reference-driven configuration approach.
- Arnaoutis, Rosic and Lutters (2023), *Automated design evolution for parametric
  design applied on computer-aided welding fixture designs*,
  DOI: 10.1016/j.procir.2023.03.143. Reused the standardized unit toolbox and
  separation of fixed contact constraints from adjustable fixture geometry.
  The first and third supplied PDFs are versions of this same study. Its
  simulated-annealing optimization has not been reproduced here.

LOOM-specific extension: typed reusable MT contracts, inspectable contact
dependencies and source-persisted factory choices make this construction
available to the existing KG/chat workflow. There is no fixture-specific agent
tool, autonomous layout planner or new hidden geometry implementation.
