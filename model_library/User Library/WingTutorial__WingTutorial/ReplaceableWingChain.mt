MT ReplaceableWingChain {
  descriptor { usage Template; }
  naturalLanguage { summary "Attach a chain of replaceable wing segments at successive tip frames, then cut replaceable ribs only on the selected named wings."; }
  methodSignature {
    input Integer wingCount source configuration.wingCount;
    input Length segmentLength source configuration.segmentLength;
    input Angle sweep source configuration.sweep;
    input Length rootChord source configuration.rootChord;
    input Length endChord source configuration.endChord;
    input PlanarFrame root source configuration.root;
    input List<WingRibTarget> ribTargets source configuration.ribTargets;
    input List<WingOverride> wingOverrides source configuration.wingOverrides;
    input List<WingRibOverride> ribOverrides source configuration.ribOverrides;
    input Boolean showWings source configuration.showWings;
    output List<Solid> wings source algorithm.wings;
    output List<Solid> ribs source algorithm.ribs;
    output List<String> wingNames source algorithm.wingNames;
    output List<String> ribNames source algorithm.ribNames;
    output List<WingSettings> wingSettings source algorithm.wingSettings;
    output List<WingRibSettings> ribSettings source algorithm.ribSettings;
  }
  configuration {
    parameter Integer wingCount domain [1, 8] default 3;
    parameter Length segmentLength domain [0.5 m, 30 m] default 3 m;
    parameter Angle sweep domain [-30 deg, 60 deg] default 20 deg;
    parameter Length rootChord domain [0.2 m, 20 m] default 3 m;
    parameter Length endChord domain [0.2 m, 20 m] default 1.5 m;
    parameter PlanarFrame root default {origin: {coordinates: [0 m, 0 m, 0 m]}, heading: 0 deg};
    parameter List<WingRibTarget> ribTargets default [{wing: "wing_02", count: 4, thickness: 0.04 m}];
    parameter List<WingOverride> wingOverrides default [];
    parameter List<WingRibOverride> ribOverrides default [];
    parameter Boolean showWings default true;
  }
  algorithm {
    redeclare rib = WingTutorial.library.LightenedWingSegmentRib;
    let List<String> wingNames = [indexedName("wing_", i + 1) for i in range(inputs.wingCount)];
    check distinct([target.wing for target in inputs.ribTargets]);
    let List<String> wingOverrideNames = [entry.name for entry in inputs.wingOverrides];
    let List<String> ribOverrideNames = [entry.name for entry in inputs.ribOverrides];
    check distinct(wingOverrideNames);
    check distinct(ribOverrideNames);

    let List<PlanarFrame> attachmentFrames = [inputs.root];
    let List<Length> attachmentChords = [inputs.rootChord];
    let List<WingInstance> wingInstances = [];
    let List<WingSettings> wingSettings = [];
    let List<Solid> wings = [];
    let Length chordStep = (inputs.endChord - inputs.rootChord) / inputs.wingCount;

    // Each finished segment supplies the next root frame. Adjacent chords match.
    for each wingIndex in range(inputs.wingCount) {
      let PlanarFrame rootFrame = attachmentFrames[wingIndex];
      let Length rootChord = attachmentChords[wingIndex];
      let String wingName = wingNames[wingIndex];
      let String previous = if wingIndex > 0 then wingNames[wingIndex - 1] else "";
      let Integer overrideIndex = indexOf(wingOverrideNames, wingName);
      // Each override field is empty to inherit, or contains one explicit value.
      let WingOverride override = if overrideIndex >= 0 then inputs.wingOverrides[overrideIndex]
        else {name: wingName, length: [], sweep: [], tipChord: []};
      check count(override.length) <= 1 and count(override.sweep) <= 1 and count(override.tipChord) <= 1;
      let Length length = if count(override.length) == 1 then override.length[0] else inputs.segmentLength;
      let Angle sweep = if count(override.sweep) == 1 then override.sweep[0] else inputs.sweep;
      let Length tipChord = if count(override.tipChord) == 1 then override.tipChord[0]
        else inputs.rootChord + (wingIndex + 1) * chordStep;
      replaceable module WingTutorial.library.WingSegment wing;
      wing.instanceName = wingName;
      wing.root = rootFrame;
      wing.length = length;
      wing.sweep = sweep;
      wing.rootChord = rootChord;
      wing.tipChord = tipChord;
      append wing.tip to attachmentFrames;
      append tipChord to attachmentChords;
      append {name: wingName, solid: wing.solid, root: rootFrame, tip: wing.tip,
              rootChord: rootChord, tipChord: tipChord} to wingInstances;
      append {name: wingName, previous: previous, root: rootFrame, rootChord: rootChord,
              tipChord: tipChord, length: length, sweep: sweep} to wingSettings;
      append wing.solid to wings;
    }

    let List<Solid> ribs = [];
    let List<String> ribNames = [];
    let List<WingRibSettings> ribSettings = [];
    // Each target selects a previously generated solid. Fractions leave room at both ends.
    for each target in inputs.ribTargets {
      let Integer wingIndex = indexOf(wingNames, target.wing);
      check wingIndex >= 0 or target.count == 0;
      check target.count >= 0 and target.count <= 12;
      check target.thickness >= 0.001 m and target.thickness <= 0.2 m;
      let List<Length> trailingFaces = [0 m];

      for each ribIndex in range(target.count) {
        let WingInstance selected = wingInstances[wingIndex];
        let Length wingLength = wingSettings[wingIndex].length;
        let String ribName = indexedName(selected.name + "/rib_", ribIndex + 1);
        let Integer overrideIndex = indexOf(ribOverrideNames, ribName);
        let WingRibOverride override = if overrideIndex >= 0 then inputs.ribOverrides[overrideIndex]
          else {name: ribName, station: [], thickness: []};
        check count(override.station) <= 1 and count(override.thickness) <= 1;
        let Real fraction = if count(override.station) == 1 then override.station[0]
          else (ribIndex + 1) / (target.count + 1);
        let Length thickness = if count(override.thickness) == 1 then override.thickness[0] else target.thickness;
        let Length center = wingLength * fraction;
        check thickness >= 0.001 m and thickness <= 0.2 m;
        check center - thickness / 2 > trailingFaces[ribIndex]
          and center + thickness / 2 < wingLength;
        let Length chord = selected.rootChord + fraction * (selected.tipChord - selected.rootChord);
        let List<Length> start = selected.root.origin.coordinates;
        let List<Length> end = selected.tip.origin.coordinates;
        module Geometry.Points.PointOffset leadingEdge;
        leadingEdge.referencePoint = selected.root.origin;
        leadingEdge.dx = fraction * (end[0] - start[0]);
        leadingEdge.dy = fraction * (end[1] - start[1]);
        leadingEdge.dz = fraction * (end[2] - start[2]);
        let PlanarFrame section = {origin: leadingEdge.point, heading: selected.root.heading};
        replaceable module WingTutorial.library.WingSegmentRib rib;
        rib.instanceName = ribName;
        rib.wing = selected.solid;
        rib.section = section;
        rib.chord = chord;
        rib.thickness = thickness;
        append center + thickness / 2 to trailingFaces;
        append ribName to ribNames;
        append rib.solid to ribs;
        append {name: ribName, parent: selected.name, station: fraction, thickness: thickness,
                chord: chord, section: section} to ribSettings;
      }
    }
    outputs.wings.visibility = inputs.showWings;
    outputs.ribs.visibility = true;
  }
  annotation {

    instanceView outputs.wingSettings geometry outputs.wings overrides configuration.wingOverrides {
      loop wing "Wing loop";
      edit length "Span";
      edit sweep "Sweep";
      edit tipChord "Tip chord";
      read rootChord "Root chord" drivenBy previous;
      read root "Root frame" drivenBy previous;
      rows configuration.ribTargets key wing {count: 0, thickness: 0.04 m};
    }
    instanceView outputs.ribSettings geometry outputs.ribs overrides configuration.ribOverrides {
      loop rib "Rib loop";
      edit station "Position along wing (0–1)";
      edit thickness "Thickness";
      read chord "Chord" drivenBy parent;
      read section "Section frame" drivenBy parent;
    }

    diagram {
      place "body:@inputs" x 0 y 0;
      place "body:@outputs" x 200 y 0;
    }
  }
}
