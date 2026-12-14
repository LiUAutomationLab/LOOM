# Folding-door modules

`FoldingDoor.mt` is a reusable assembly of native MT submodels, not a backend
door-generation command. All layout, aperture, folding, repetition and finish
rules are in these MT files. Coordinates are X across the opening, Y normal to
it, and Z vertical. Both chain sides preserve the same outside skin direction.

Start with User Library → IndustrialDoor → FoldingDoorConfigurator for grouped
Configure controls. See [implementation, reference comparison and test evidence](../../../../INDUSTRIAL_DOOR_CONFIGURATOR.md).

The frame/leaf interfaces are explicit. `AngleFrame`, `ChannelFrame` and
`TubeFrame` implement `FrameConstructor`; `SandwichPanel` implements
`PanelConstructor`. Section construction, layer cuts, opening rectangles, bezels,
beads, joint placement and rigid transforms can be reused independently.

Hardware and sheet beads are simplified demonstration geometry. Do not treat
these MT defaults as manufacturer specifications, certified installation rules,
or a structurally/electrically qualified product.
