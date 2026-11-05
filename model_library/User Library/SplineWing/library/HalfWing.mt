MT HalfWing {
  descriptor { usage Template; }
  naturalLanguage { summary "One tapered half-wing with independent root/tip chords and explicit upper/lower skins and planar root/tip caps. Sweep is the leading-edge angle in plan view; fullSpan is the nominal full wingspan. The caller supplies these four faces to ClosedSurfaceSolid."; }
  methodSignature {
    input Length fullSpan source configuration.fullSpan;
    input Angle sweep source configuration.sweep;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Real side source configuration.side;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    output Surface upperSkin source algorithm.upperSkin.surface;
    output Surface lowerSkin source algorithm.lowerSkin.surface;
    output Surface rootCap source algorithm.rootCap.surface;
    output Surface tipCap source algorithm.tipCap.surface;
    output List<SplineCurve> sections source algorithm.sections;
  }
  configuration {
    parameter Length fullSpan domain [0.1 m, 100 m] default 10 m;
    parameter Angle sweep domain [-45 deg, 60 deg] default 20 deg;
    parameter Length rootChord domain [0.01 m, 100 m] default 2 m;
    parameter Length tipChord domain [0.01 m, 100 m] default 1.1 m;
    parameter Real side default 1;
    parameter Real upperStrength domain [0.05, 1.5] default 0.5;
    parameter Real lowerStrength domain [0.05, 1.5] default 0.35;
  }
  algorithm {
    check inputs.side * inputs.side == 1;
    let Length halfSpan = inputs.fullSpan / 2;
    let Length tipSetback = halfSpan * sin(inputs.sweep) / cos(inputs.sweep);

    module Geometry.Profiles.TangentAirfoilProfile root;
    root.chord = inputs.rootChord;
    root.upperStrength = inputs.upperStrength;
    root.lowerStrength = inputs.lowerStrength;
    module Geometry.Profiles.TangentAirfoilProfile tip;
    tip.chord = inputs.tipChord;
    tip.leadingEdgeX = algorithm.tipSetback;
    tip.station = inputs.side * algorithm.halfSpan;
    tip.upperStrength = inputs.upperStrength;
    tip.lowerStrength = inputs.lowerStrength;

    module Geometry.Surfaces.RuledSplineSurface upperSkin;
    upperSkin.first = root.upper;
    upperSkin.second = tip.upper;
    module Geometry.Surfaces.RuledSplineSurface lowerSkin;
    lowerSkin.first = root.lower;
    lowerSkin.second = tip.lower;

    // Both profile splines run leading edge to trailing edge. Reverse one
    // boundary to close each cap; orient the ends for this wing's side.
    module Geometry.Surfaces.PlanarSplineFace rootCap;
    rootCap.boundaryCurves = [root.upper, root.lower];
    rootCap.reversed = (if inputs.side < 0 then [false, true] else [true, false]);
    module Geometry.Surfaces.PlanarSplineFace tipCap;
    tipCap.boundaryCurves = [tip.upper, tip.lower];
    tipCap.reversed = (if inputs.side < 0 then [true, false] else [false, true]);
    let List<SplineCurve> sections = [root.upper, root.lower, tip.upper, tip.lower];
  }
}
