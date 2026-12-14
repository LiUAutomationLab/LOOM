# Aircraft Configurator V2

Start with `Airliner777Inspired.mt`, `BusinessJet.mt` or `BlendedTransport.mt`.
They reuse `Aircraft.mt`, which has eight main controls and four explicit
replacement choices: fuselage, wing, rib and airfoil. Tangent splines remain the
default. Open `Aircraft` → Configure → Replacement for airfoil to select
`Geometry.Profiles.NacaAirfoilSection`. This changes a draft; save the shared
Aircraft class to use that choice in all three presets. TailAssembly has its own
replaceable symmetric profile. The existing AircraftConfigurator is preserved.

See `AIRCRAFT_REFERENCE_REFINEMENT.md` in the repository root for the architecture,
test instructions, evidence and limits. In 3D, use Only beside longerons,
stringers, tailRibs or tailSpars to inspect those actual solids with an automatic
camera fit. Show all outputs restores the full view. These inspection controls
do not edit MT; visibility checkboxes do change the MT draft. Save MT to persist
parameter, replacement or visibility changes.

Nose/tail structure now follows the full body interval. Frames keep their normal
1 m pitch into the nose and tail; longitudinal members use full station rails
and are intersected with the actual fuselage. BWB section rails retain only a
0.5% curve-parameter clearance at their zero-thickness edges and explicitly turn
their flanges inward. Disconnected aft frame pieces are retained and labelled
`frame_NN/piece_NN`; they are not represented as a fictitious continuous ring.
The fuselage contract exposes `memberReferences` for these explicit across
directions; conventional implementations return an empty list for radial framing.

See `tests/test_aircraft_end_structure.py` for native endpoint coverage, size
changes, containment and all-piece Boolean checks. `ui/test-aircraft-ends.mjs`
captures the three reference presets and their isolated frames/longitudinals in
`output/aircraft-ends`. Refresh/reopen the model on port 3031 to load saved MT
changes if an older browser draft remains open.
