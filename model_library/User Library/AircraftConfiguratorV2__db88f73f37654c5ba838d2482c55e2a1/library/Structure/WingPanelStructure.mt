MT WingPanelStructure {
  descriptor { usage Template; }
  naturalLanguage { summary "Shared rib and I-spar assembly for a wing or tail panel, using its actual solid and section curves."; }
  methodSignature {
    input Solid wing source configuration.wing;
    input List<PlanarFrame> frames source configuration.frames;
    input List<Length> chords source configuration.chords;
    input List<SplineCurve> rootSections source configuration.rootSections;
    input List<SplineCurve> tipSections source configuration.tipSections;
    input PlanarFrame root source configuration.root;
    input Length tipChord source configuration.tipChord;
    input Real side source configuration.side;
    input Length thickness source configuration.thickness;
    input String prefix source configuration.prefix;
    output List<Solid> ribs source algorithm.ribs;
    output List<Solid> spars source algorithm.sparSolids;
  }
  configuration {
    parameter Solid wing required;
    parameter List<PlanarFrame> frames required;
    parameter List<Length> chords required;
    parameter List<SplineCurve> rootSections required;
    parameter List<SplineCurve> tipSections required;
    parameter PlanarFrame root required;
    parameter Length tipChord required;
    parameter Real side default -1;
    parameter Length thickness default 0.02 m;
    parameter String prefix default "panel";
  }
  algorithm {
    check count(inputs.frames) == count(inputs.chords);
    let List<Solid> ribs = [];
    for each i in range(count(inputs.frames)) {
      module AircraftConfiguratorV2.library.Structure.SolidRib rib;
      rib.instanceName = inputs.prefix + "/" + indexedName("rib_", i + 1);
      rib.wing = inputs.wing; rib.section = inputs.frames[i]; rib.chord = inputs.chords[i]; rib.thickness = inputs.thickness;
      append rib.solid to ribs;
    }
    module AircraftConfiguratorV2.library.Structure.WingSpars spars;
    spars.rootSections = inputs.rootSections; spars.tipSections = inputs.tipSections;
    spars.root = inputs.root; spars.tipChord = inputs.tipChord; spars.side = inputs.side;
    // Trim flange extremities against the actual selected panel skin.
    let List<Solid> sparSolids = [];
    for each i in range(count(spars.solids)) {
      module Geometry.Boolean.BooleanIntersection clipped;
      clipped.target = spars.solids[i]; clipped.tool = inputs.wing;
      append labelGeometry(clipped.solid, inputs.prefix + "/" + indexedName("spar_", i + 1)) to sparSolids;
    }
  }
}
