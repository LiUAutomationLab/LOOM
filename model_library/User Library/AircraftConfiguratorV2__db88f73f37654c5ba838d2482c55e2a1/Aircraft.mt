MT Aircraft {
  descriptor { usage Template; }
  naturalLanguage { summary "A layered aircraft with eight main controls and four replaceable contracts: fuselage, half-wing, rib and airfoil. Geometry, proportions, repetitions and attachments are all authored in MT."; }
  methodSignature {
    input Length length source configuration.length;
    input Length width source configuration.width;
    input Length height source configuration.height;
    input Length span source configuration.span;
    input Angle sweep source configuration.sweep;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Integer ribCount source configuration.ribCount;
    output Solid fuselage source algorithm.fuselage.solid;
    output List<Solid> wings source algorithm.wings;
    output List<Solid> ribs source algorithm.ribs;
    output List<Solid> spars source algorithm.spars;
    output List<Solid> frames source algorithm.frames.solids;
    output List<Solid> longerons source algorithm.longerons.solids;
    output List<Solid> stringers source algorithm.stringers.solids;
    output List<Solid> tailRibs source algorithm.tail.ribs;
    output List<Solid> tailSpars source algorithm.tail.spars;
    output List<Solid> tail source algorithm.tail.solids;
    output List<Solid> engines source algorithm.engines.pods;
    output List<Solid> pylons source algorithm.engines.pylons;
  }
  configuration {
    parameter Length length domain [5 m, 80 m] default 24 m;
    parameter Length width domain [1 m, 12 m] default 3.5 m;
    parameter Length height domain [1 m, 10 m] default 3.4 m;
    parameter Length span domain [8 m, 100 m] default 32 m;
    parameter Angle sweep domain [-20 deg, 45 deg] default 20 deg;
    parameter Length rootChord domain [0.5 m, 15 m] default 5 m;
    parameter Length tipChord domain [0.3 m, 10 m] default 1.7 m;
    parameter Integer ribCount domain [0, 16] default 5;
  }
  algorithm {
    replaceable module Geometry.Profiles.TangentAirfoilSection airfoil;
    airfoil.chord = 1 m; airfoil.leadingEdgeX = 0 m; airfoil.station = 0 m;
    let List<SplineCurve> profile = [airfoil.upper, airfoil.lower];
    replaceable module AircraftConfiguratorV2.library.Fuselages.RegularFuselage fuselage;
    fuselage.length = inputs.length; fuselage.width = inputs.width; fuselage.height = inputs.height;
    fuselage.rootChord = inputs.rootChord; fuselage.profile = profile;
    module AircraftConfiguratorV2.library.Layout.AircraftLayout layout;
    layout.length = inputs.length; layout.span = inputs.span; layout.roots = fuselage.wingRoots;
    let List<Solid> wings = [];
    let List<Solid> ribs = [];
    let List<Solid> spars = [];
    let List<PlanarFrame> engineMounts = [];
    for each sideIndex in range(2) {
      replaceable module AircraftConfiguratorV2.library.Wings.TangentWing wing;
      wing.instanceName = if sideIndex == 0 then "wing_left" else "wing_right";
      wing.root = fuselage.wingRoots[sideIndex]; wing.side = if sideIndex == 0 then -1 else 1;
      wing.semiSpan = layout.semiSpan; wing.sweep = inputs.sweep;
      wing.profile = profile; wing.rootChord = inputs.rootChord; wing.tipChord = inputs.tipChord; wing.ribCount = inputs.ribCount;
      append wing.solid to wings;
      append wing.engineMount to engineMounts;
      module AircraftConfiguratorV2.library.Structure.WingSpars members;
      members.root = fuselage.wingRoots[sideIndex];
      members.rootSections = wing.rootSections; members.tipSections = wing.tipSections; members.side = if sideIndex == 0 then -1 else 1; members.tipChord = inputs.tipChord;
      for each member in members.solids {
        module Geometry.Boolean.BooleanIntersection clippedSpar;
        clippedSpar.target = member; clippedSpar.tool = wing.solid;
        append clippedSpar.solid to spars;
      }
      for each ribIndex in range(count(wing.ribFrames)) {
        replaceable module AircraftConfiguratorV2.library.Structure.SolidRib rib;
        rib.instanceName = (if sideIndex == 0 then "left/" else "right/") + indexedName("rib_", ribIndex + 1);
        rib.wing = wing.solid; rib.section = wing.ribFrames[ribIndex];
        rib.chord = wing.ribChords[ribIndex]; rib.thickness = layout.ribThickness;
        append rib.solid to ribs;
      }
    }
    module AircraftConfiguratorV2.library.Structure.FuselageFrames frames;
    frames.body = fuselage.solid; frames.innerSolid = fuselage.innerSolid; frames.interval = fuselage.frameRange;
    let List<List<SplineCurve>> stringerPaths = [];
    let List<List<SplineCurve>> longeronPaths = [];
    let List<List<Real>> stringerReferences = [];
    let List<List<Real>> longeronReferences = [];
    for each i in range(count(fuselage.stringerPaths)) {
      if i == fuselage.longeronIndices[0] or i == fuselage.longeronIndices[1] or i == fuselage.longeronIndices[2] or i == fuselage.longeronIndices[3] {
        append fuselage.stringerPaths[i] to longeronPaths;
        if count(fuselage.memberReferences) > 0 { append fuselage.memberReferences[i] to longeronReferences; }
      } else {
        append fuselage.stringerPaths[i] to stringerPaths;
        if count(fuselage.memberReferences) > 0 { append fuselage.memberReferences[i] to stringerReferences; }
      }
    }
    module AircraftConfiguratorV2.library.Structure.FuselageStringers stringers;
    stringers.paths = stringerPaths;
    stringers.trimEnds = false; stringers.references = stringerReferences; stringers.envelopes = [fuselage.solid];
    module AircraftConfiguratorV2.library.Structure.FuselageLongerons longerons;
    longerons.paths = longeronPaths;
    longerons.references = longeronReferences; longerons.envelopes = [fuselage.solid];
    module AircraftConfiguratorV2.library.Tail.TailAssembly tail;
    tail.style = fuselage.tailStyle; tail.enabled = fuselage.tailEnabled; tail.root = fuselage.tailRoot; tail.length = inputs.length;
    module AircraftConfiguratorV2.library.Propulsion.EnginePair engines;
    engines.style = fuselage.engineStyle; engines.mounts = if count(fuselage.engineMounts) > 0 then fuselage.engineMounts else engineMounts; engines.length = inputs.length;
    outputs.wings.visibility = true;
  }
}
