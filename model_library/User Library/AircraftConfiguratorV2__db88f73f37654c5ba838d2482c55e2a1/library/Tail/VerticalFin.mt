MT VerticalFin {
  descriptor { usage Template; }
  naturalLanguage { summary "Reuse the common wing and panel-structure builders in local coordinates, then rigidly orient the skin, ribs and spars as a vertical fin."; }
  methodSignature {
    input PlanarFrame root source configuration.root;
    input Length height source configuration.height;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Angle sweep source configuration.sweep;
    input List<SplineCurve> profile source configuration.profile;
    output Solid solid source algorithm.placed.solid;
    output List<Solid> ribs source algorithm.ribs;
    output List<Solid> spars source algorithm.spars;
  }
  configuration {
    parameter PlanarFrame root default {origin: {coordinates: [0 m, 0 m, 0 m]}, heading: 0 deg};
    parameter Length height domain [0.5 m, 15 m] default 3 m;
    parameter Length rootChord domain [0.3 m, 10 m] default 2.5 m;
    parameter Length tipChord domain [0.3 m, 10 m] default 1 m;
    parameter Angle sweep domain [-20 deg, 50 deg] default 25 deg;
    parameter List<SplineCurve> profile default [];
  }
  algorithm {
    let PlanarFrame local = {origin: {coordinates: [0 m, 0 m, 0 m]}, heading: 0 deg};
    module AircraftConfiguratorV2.library.Wings.TangentWing panel;
    panel.instanceName = "fin"; panel.root = local; panel.side = 1;
    panel.semiSpan = inputs.height; panel.rootChord = inputs.rootChord; panel.tipChord = inputs.tipChord; panel.sweep = inputs.sweep;
    panel.ribCount = 4; panel.profile = inputs.profile; panel.upperStrength = 0.3; panel.lowerStrength = 0.3;
    module AircraftConfiguratorV2.library.Structure.WingPanelStructure structure;
    structure.wing = panel.solid; structure.frames = panel.ribFrames; structure.chords = panel.ribChords;
    structure.rootSections = panel.rootSections; structure.tipSections = panel.tipSections; structure.root = local;
    structure.tipChord = inputs.tipChord; structure.side = 1; structure.prefix = "fin";
    let List<List<Real>> axes = [[cos(inputs.root.heading), sin(inputs.root.heading), 0 / 1], [0 / 1, 0 / 1, 1 / 1], [sin(inputs.root.heading), -cos(inputs.root.heading), 0 / 1]];
    module Geometry.Solids.PlaceSolidInFrame placed;
    placed.solid = panel.solid; placed.origin = inputs.root.origin; placed.axes = axes;
    let List<Solid> ribs = [];
    let List<Solid> spars = [];
    for each i in range(count(structure.ribs)) {
      module Geometry.Solids.PlaceSolidInFrame rib;
      rib.solid = structure.ribs[i]; rib.origin = inputs.root.origin; rib.axes = axes;
      append labelGeometry(rib.solid, "fin/" + indexedName("rib_", i + 1)) to ribs;
    }
    for each i in range(count(structure.spars)) {
      module Geometry.Solids.PlaceSolidInFrame spar;
      spar.solid = structure.spars[i]; spar.origin = inputs.root.origin; spar.axes = axes;
      append labelGeometry(spar.solid, "fin/" + indexedName("spar_", i + 1)) to spars;
    }
  }
}
