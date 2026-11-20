MT TangentWing {
  descriptor { usage Template; }
  naturalLanguage { summary "A capped tapered half-wing places the supplied unit airfoil at root and tip; tangent splines are the standalone fallback. It owns its actual tip, rib stations and engine datum, so downstream parts follow the selected wing."; }
  methodSignature {
    implements Geometry.Interfaces.WingConstructor {
      instanceName source configuration.instanceName;
      root source configuration.root;
      semiSpan source configuration.semiSpan;
      sweep source configuration.sweep;
      rootChord source configuration.rootChord;
      profile source configuration.profile;
      tipChord source configuration.tipChord;
      side source configuration.side;
      ribCount source configuration.ribCount;
      solid source algorithm.namedSolid;
      rootSections source algorithm.rootSections;
      tipSections source algorithm.tipSections;
      tip source algorithm.tipFrame;
      engineMount source algorithm.mountFrame;
      ribFrames source algorithm.stations.frames;
      ribChords source algorithm.ribChords;
    }
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
  }
  configuration {
    parameter List<SplineCurve> profile default [];
    parameter String instanceName default "wing";
    parameter PlanarFrame root default {origin: {coordinates: [0 m, 0 m, 0 m]}, heading: 0 deg};
    parameter Length semiSpan domain [0.5 m, 40 m] default 6 m;
    parameter Angle sweep domain [-30 deg, 50 deg] default 20 deg;
    parameter Length rootChord domain [0.5 m, 15 m] default 5 m;
    parameter Length tipChord domain [0.3 m, 10 m] default 1.7 m;
    parameter Real side default -1;
    parameter Integer ribCount domain [0, 20] default 5;
    parameter Real upperStrength domain [0.1, 1.5] default 0.5;
    parameter Real lowerStrength domain [0.1, 1.5] default 0.35;
  }
  algorithm {
    check inputs.side * inputs.side == 1;
    let Length setback = inputs.semiSpan * sin(inputs.sweep) / cos(inputs.sweep);
    let List<SplineCurve> selected = [];
    if count(inputs.profile) == 0 {
      module Geometry.Profiles.TangentAirfoilProfile fallback;
      fallback.chord = 1 m; fallback.upperStrength = inputs.upperStrength; fallback.lowerStrength = inputs.lowerStrength;
      append fallback.upper to selected; append fallback.lower to selected;
    } else { for each curve in inputs.profile { append curve to selected; } }
    replaceable module Geometry.Profiles.PlacedAirfoilSection rootProfile;
    rootProfile.profile = selected; rootProfile.chord = inputs.rootChord; rootProfile.leadingEdgeX = 0 m; rootProfile.station = 0 m;
    replaceable module Geometry.Profiles.PlacedAirfoilSection tipProfile;
    tipProfile.profile = selected; tipProfile.chord = inputs.tipChord; tipProfile.leadingEdgeX = setback; tipProfile.station = inputs.side * inputs.semiSpan;
    let List<SplineCurve> rootSections = [rootProfile.upper, rootProfile.lower];
    let List<SplineCurve> tipSections = [tipProfile.upper, tipProfile.lower];
    module Geometry.Solids.CappedSplineLoft skin;
    skin.sections = [[rootProfile.upper, rootProfile.lower], [tipProfile.upper, tipProfile.lower]];
    skin.reversed = [false, true];
    module Geometry.Solids.PlaceSolidInXY placed;
    placed.solid = skin.solid; placed.origin = inputs.root.origin; placed.heading = inputs.root.heading;
    let Solid namedSolid = labelGeometry(placed.solid, inputs.instanceName);
    module Geometry.Points.PointInPlanarFrame tipPoint;
    tipPoint.frame = inputs.root; tipPoint.x = setback; tipPoint.y = inputs.side * inputs.semiSpan;
    let PlanarFrame tipFrame = {origin: tipPoint.point, heading: inputs.root.heading};
    module Geometry.Planes.FrameStations stations;
    stations.first = inputs.root; stations.last = tipFrame; stations.count = inputs.ribCount;
    let List<Length> ribChords = [inputs.rootChord + (i + 1) / (inputs.ribCount + 1) * (inputs.tipChord - inputs.rootChord) for i in range(inputs.ribCount)];
    let Length mountChord = inputs.rootChord + 0.35 * (inputs.tipChord - inputs.rootChord);
    module Geometry.Points.PointInPlanarFrame mount;
    mount.frame = inputs.root; mount.x = 0.35 * setback + 0.35 * mountChord;
    // Interior chord-plane datum: the pylon overlaps either selected skin.
    mount.y = inputs.side * 0.35 * inputs.semiSpan; mount.z = 0 m;
    let PlanarFrame mountFrame = {origin: mount.point, heading: inputs.root.heading};
  }
}
