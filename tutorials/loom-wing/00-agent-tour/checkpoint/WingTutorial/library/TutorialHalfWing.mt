MT TutorialHalfWing {
  descriptor { usage Template; }
  naturalLanguage { summary "Two reused section MTs, two native ruled skins and two planar caps. Span is the nominal full wingspan; this left half reaches -span/2. Sweep defines the leading-edge setback. These four Surface outputs can be supplied explicitly to ClosedSurfaceSolid."; }
  methodSignature {
    input Length span source configuration.span;
    input Angle sweep source configuration.sweep;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    output Surface upperSkin source algorithm.upperSkin.surface;
    output Surface lowerSkin source algorithm.lowerSkin.surface;
    output Surface rootCap source algorithm.rootCap.surface;
    output Surface tipCap source algorithm.tipCap.surface;
    output List<SplineCurve> sections source algorithm.sections;
  }
  configuration {
    parameter Length span domain [0.1 m, 100 m] default 10 m;
    parameter Angle sweep domain [-45 deg, 60 deg] default 30 deg;
    parameter Length rootChord domain [0.01 m, 100 m] default 3 m;
    parameter Length tipChord domain [0.01 m, 100 m] default 2 m;
    parameter Real upperStrength domain [0.05, 1.5] default 0.5;
    parameter Real lowerStrength domain [0.05, 1.5] default 0.35;
  }
  algorithm {
    let Length halfSpan = inputs.span / 2;
    let Length tipSetback = halfSpan * sin(inputs.sweep) / cos(inputs.sweep);
    module WingTutorial.library.TutorialWingSection root;
    root.chord = inputs.rootChord;
    root.upperStrength = inputs.upperStrength;
    root.lowerStrength = inputs.lowerStrength;
    module WingTutorial.library.TutorialWingSection tip;
    tip.chord = inputs.tipChord;
    tip.leadingEdgeX = tipSetback;
    tip.station = -halfSpan;
    tip.upperStrength = inputs.upperStrength;
    tip.lowerStrength = inputs.lowerStrength;
    module Geometry.Surfaces.RuledSplineSurface upperSkin;
    upperSkin.first = root.upper;
    upperSkin.second = tip.upper;
    module Geometry.Surfaces.RuledSplineSurface lowerSkin;
    lowerSkin.first = root.lower;
    lowerSkin.second = tip.lower;
    module Geometry.Surfaces.PlanarSplineFace rootCap;
    rootCap.boundaryCurves = [root.upper, root.lower];
    rootCap.reversed = [false, true];
    module Geometry.Surfaces.PlanarSplineFace tipCap;
    tipCap.boundaryCurves = [tip.upper, tip.lower];
    tipCap.reversed = [true, false];
    let List<SplineCurve> sections = [root.upper, root.lower, tip.upper, tip.lower];
  }
}
