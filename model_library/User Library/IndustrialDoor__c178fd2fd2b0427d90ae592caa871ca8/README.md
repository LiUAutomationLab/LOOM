# IndustrialDoor

Open `FoldingDoorConfigurator.mt` → **Configure**. Five expandable groups cover
opening/layout, panels/glazing, the pedestrian door, frame/equipment, and finishes.
The same controls appear in the 3D Inspector. Save the MT draft to persist changes.

`TwoLeafOpen`, `GlazedEightLeaf` and `AsymmetricWicket` are independent saved
presets of the same standard assembly. They expose the full parameter form too.
Set `openingAngle` to 0°, 45° or 90°. `wicketPanel = 0` means none; panel numbers
run left-to-right when closed. Open the wicket only with the main door closed.

The modelling source lives in Standard Library → Geometry → Doors. The User MTs
only declare defaults and instantiate that reusable assembly. Node positions,
parameter changes and geometry presentation belong in the MT source.

This is an independent demonstration inspired by a public DynaMaker example,
not supplier CAD or a production-ready door. See the [complete capability
comparison, limitations and tests](../../../INDUSTRIAL_DOOR_CONFIGURATOR.md).
