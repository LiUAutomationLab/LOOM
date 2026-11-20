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
