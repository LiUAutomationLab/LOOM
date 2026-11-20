MT WingSegment {
  descriptor { usage Template; }
  naturalLanguage { summary "Sew the tutorial wing skin into a solid, place it at the supplied root frame, and return the swept tip frame for the next segment."; }
  methodSignature {
    implements WingTutorial.library.WingSegmentConstructor {
      instanceName source configuration.instanceName;
      root source configuration.root;
      length source configuration.length;
      sweep source configuration.sweep;
      rootChord source configuration.rootChord;
      tipChord source configuration.tipChord;
      solid source algorithm.namedSolid;
      tip source algorithm.tipFrame;
    }
  }
  configuration {
    parameter String instanceName default "wing";
    parameter PlanarFrame root default {origin: {coordinates: [0 m, 0 m, 0 m]}, heading: 0 deg};
    parameter Length length domain [0.5 m, 30 m] default 3 m;
    parameter Angle sweep domain [-30 deg, 60 deg] default 20 deg;
    parameter Length rootChord domain [0.2 m, 20 m] default 3 m;
    parameter Length tipChord domain [0.2 m, 20 m] default 2.5 m;
  }
  algorithm {
    replaceable module WingTutorial.WingSkin skin;
    skin.span = 2 * inputs.length;
    skin.sweep = inputs.sweep;
    skin.rootChord = inputs.rootChord;
    skin.tipChord = inputs.tipChord;
    skin.upperStrength = 0.5;
    skin.lowerStrength = 0.35;

    module Geometry.Solids.ClosedSurfaceSolid volume;
    volume.surfaces = [skin.upperSkin, skin.lowerSkin, skin.rootCap, skin.tipCap];
    module Geometry.Solids.PlaceSolidInXY placed;
    placed.solid = volume.solid;
    placed.origin = inputs.root.origin;
    placed.heading = inputs.root.heading;
    let Solid namedSolid = labelGeometry(placed.solid, inputs.instanceName);

    let Length setback = inputs.length * sin(inputs.sweep) / cos(inputs.sweep);
    let Real c = cos(inputs.root.heading);
    let Real s = sin(inputs.root.heading);
    module Geometry.Points.PointOffset tipOrigin;
    tipOrigin.referencePoint = inputs.root.origin;
    tipOrigin.dx = setback * c + inputs.length * s;
    tipOrigin.dy = setback * s - inputs.length * c;
    tipOrigin.dz = 0 m;
    let PlanarFrame tipFrame = {origin: tipOrigin.point, heading: inputs.root.heading};
  }
}
