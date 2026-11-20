MT TailAssembly {
  descriptor { usage Template; }
  naturalLanguage { summary "A conventional tail reuses the wing constructor for both horizontal halves and a tangent-spline fin. A tailless body explicitly requests an empty tail."; }
  methodSignature {
    input String style source configuration.style;
    input Boolean enabled source configuration.enabled;
    input PlanarFrame root source configuration.root;
    input Length length source configuration.length;
    output List<Solid> ribs source algorithm.ribs;
    output List<Solid> spars source algorithm.spars;
    output List<Solid> solids source algorithm.solids;
  }
  configuration {
    parameter String style default "conventional";
    parameter Boolean enabled default true;
    parameter PlanarFrame root default {origin: {coordinates: [0 m, 0 m, 0 m]}, heading: 0 deg};
    parameter Length length domain [5 m, 80 m] default 24 m;
  }
  algorithm {
    let List<Solid> solids = [];
    let List<Solid> ribs = [];
    let List<Solid> spars = [];
    replaceable module Geometry.Profiles.SymmetricAirfoilSection airfoil;
    airfoil.chord = 1 m; airfoil.leadingEdgeX = 0 m; airfoil.station = 0 m;
    let List<SplineCurve> profile = [airfoil.upper, airfoil.lower];
    let Length finHeight = 0.15 * inputs.length;
    let PlanarFrame horizontalRoot = {origin: {coordinates: [inputs.root.origin.coordinates[0] + (if inputs.style == "t-tail" then 0.03 * inputs.length else 0 m), inputs.root.origin.coordinates[1], inputs.root.origin.coordinates[2] + (if inputs.style == "t-tail" then finHeight else 0 m)]}, heading: inputs.root.heading};
    if inputs.enabled {
      for each side in [-1, 1] {
        module AircraftConfiguratorV2.library.Wings.TangentWing horizontal;
        horizontal.instanceName = if side < 0 then "tail_left" else "tail_right";
        horizontal.root = horizontalRoot; horizontal.side = side; horizontal.semiSpan = 0.14 * inputs.length;
        horizontal.rootChord = 0.11 * inputs.length; horizontal.tipChord = 0.05 * inputs.length; horizontal.sweep = 25 deg;
        horizontal.ribCount = 4; horizontal.profile = profile; horizontal.upperStrength = 0.3; horizontal.lowerStrength = 0.3;
        append horizontal.solid to solids;
        module AircraftConfiguratorV2.library.Structure.WingPanelStructure structure;
        structure.wing = horizontal.solid; structure.frames = horizontal.ribFrames; structure.chords = horizontal.ribChords;
        structure.rootSections = horizontal.rootSections; structure.tipSections = horizontal.tipSections;
        structure.root = horizontalRoot; structure.tipChord = 0.05 * inputs.length; structure.side = side;
        structure.prefix = if side < 0 then "tail_left" else "tail_right";
        for each rib in structure.ribs { append rib to ribs; }
        for each spar in structure.spars { append spar to spars; }
      }
      module AircraftConfiguratorV2.library.Tail.VerticalFin fin;
      fin.profile = profile; fin.root = inputs.root; fin.height = finHeight;
      fin.rootChord = 0.13 * inputs.length; fin.tipChord = 0.055 * inputs.length;
      append labelGeometry(fin.solid, "fin") to solids;
      for each rib in fin.ribs { append rib to ribs; }
      for each spar in fin.spars { append spar to spars; }
    }
  }
}
