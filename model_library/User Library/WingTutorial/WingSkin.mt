MT WingSkin {
  descriptor { usage Template; }
  naturalLanguage {
    summary "The closed outer surface of a left half wing. The root and tip airfoil components can be redeclared against AirfoilSectionConstructor. The two ruled skins and two end caps can be sewn into a solid.";
    concepts { Language.ReplaceableComponent; Geometry.AirfoilSection; }
  }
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
  }
  configuration {
    parameter Length span domain [1 m, 60 m] default 10 m;
    parameter Angle sweep domain [-30 deg, 60 deg] default 30 deg;
    parameter Length rootChord domain [0.2 m, 20 m] default 3 m;
    parameter Length tipChord domain [0.2 m, 20 m] default 2 m;
    parameter Real upperStrength domain [0.05, 1.5] default 0.5;
    parameter Real lowerStrength domain [0.05, 1.5] default 0.35;
  }
  algorithm {
    let Length halfSpan = inputs.span / 2;
    let Length tipSetback = halfSpan * sin(inputs.sweep) / cos(inputs.sweep);

    replaceable module Geometry.Interfaces.AirfoilSectionConstructor root default WingTutorial.AirfoilSection;
    root.chord = inputs.rootChord;
    root.leadingEdgeX = 0 m;
    root.station = 0 m;
    root.upperStrength = inputs.upperStrength;
    root.lowerStrength = inputs.lowerStrength;

    replaceable module Geometry.Interfaces.AirfoilSectionConstructor tip default WingTutorial.AirfoilSection;
    tip.chord = inputs.tipChord;
    tip.leadingEdgeX = tipSetback;
    tip.station = -halfSpan;
    tip.upperStrength = inputs.upperStrength;
    tip.lowerStrength = inputs.lowerStrength;

    // The skin: straight lines from root to tip, over the top and under the bottom.
    module Geometry.Surfaces.RuledSplineSurface upperSkin;
    upperSkin.first = root.upper;
    upperSkin.second = tip.upper;
    module Geometry.Surfaces.RuledSplineSurface lowerSkin;
    lowerSkin.first = root.lower;
    lowerSkin.second = tip.lower;

    // The caps: a flat face inside each section's outline.
    module Geometry.Surfaces.PlanarSplineFace rootCap;
    rootCap.boundaryCurves = [root.upper, root.lower];
    rootCap.reversed = [false, true];
    module Geometry.Surfaces.PlanarSplineFace tipCap;
    tipCap.boundaryCurves = [tip.upper, tip.lower];
    tipCap.reversed = [true, false];
  }
}
