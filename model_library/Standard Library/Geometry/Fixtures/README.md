# Fixtures

Reusable MT-authored conceptual fixture components, unit assemblies and typed
factories. The native backend only executes existing generic solids, placement,
extrusion and Boolean operations. There is no fixture geometry dispatcher in
Python. `mt_fixture_records.py` declares value-field types only.

## Layers

- `Components`: `OrientedBox`, `Panel`, `ContactHoles`, `MountingPlate`, `Riser`
  and `UnitBody`. The common body comprises a drilled mounting plate, a riser
  whose height follows the contact, and a cantilever.
- `Units`: `SupportUnit`, `PinLocatorUnit`, `RelievedPinLocatorUnit`,
  `SwingClamp` and `LongSwingClamp`. Separate solids retain assembly structure.
- `Bases`: solid tooling plate and tooling plate with three crossbeams.
- `Interfaces`: explicit base/support/locator/clamp replacement contracts,
  plus typed one-input/one-result factory contracts.
- `Factories`: small MT adapters expose the units as typed Method choices.
- `FixtureAssembly`: ordered traversal, independent named overrides, role-based
  factory invocation, labels and pedestal-foot containment checks.

## Contact convention

`FixtureContact` carries `name`, `role`, `frame` and `holeRadius`. Frames must be
right-handed and orthonormal. Local X points from the pedestal toward contact;
local Z is the contact normal. A support pad occupies negative local Z and ends
at the contact. A locator pin extends into positive local Z. A closed clamp pad
occupies positive local Z with its contact face at zero. Therefore the caller
must supply the correct face/frame for each function, including sheet thickness.

`FixtureRequest` bundles a contact, base top, reach and open state.
`FixtureUnitResult` returns actual solids, the pad contact point and pedestal foot.
`FixtureSetting` exposes resolved values; it is derived, never another model.

`FixtureOverride` has a stable `name`, `reach: List<Length>` and
`open: List<Boolean>`. Empty lists inherit global settings; one item overrides
that unit. Unknown names, duplicate names, multiple items, inadequate riser
height and feet outside the supplied base bounds fail MT checks.

The assembly's three typed factory inputs are role-specific in the example
Configure selectors through `parameterChoices ... implements ...`. Candidate
classes must explicitly implement that interface. Factory adapters also contain
ordinary replaceable unit modules. Source authors must retain those contracts
when building further configurations.

## Scope and evidence

The BIWFixtures user project supplies three dimension-driven examples. See
`tests/test_biw_fixtures.py` for native geometry, actual datum holes, contact
alignment, parameter adaptation, endpoint interference, independent overrides,
typed choices and source save/reopen. `ui/test-biw-fixtures.mjs` checks live
Configure, 3D meshes and both node views and captures the examples.

These are conceptual mechanisms, not catalogue clamp CAD or production tooling.
Clamps rotate through 90 degrees about a fixed pivot; only the two endpoints are
checked. Endpoint tests use native intersection volumes, including pins/pads
against the product and different named units against one another. Within-unit
overlap connects conceptual parts. Checks do not establish full swept access,
loading/unloading, weld access, a nonredundant locating scheme, force balance,
panel deformation, tolerance capability or a manufacturable bolted assembly.
Arbitrary parameter edits do not automatically run the offline interference test.
