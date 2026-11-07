MT TourWing {
  descriptor { usage Template; }
  naturalLanguage { summary "A finished left half wing for the tour: two airfoil sections from the Standard Library, two ruled skins, two flat caps and one sewn solid. Span is the full wingspan; this half reaches y = -span/2."; }
  methodSignature {
    input Length span source configuration.span;
    input Angle sweep source configuration.sweep;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    output Solid wing source algorithm.wingVolume.solid;
    output List<Surface> skin source algorithm.skin;
    output List<SplineCurve> sections source algorithm.sections;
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
    // Planform: the tip sits half a span out and is swept back.
    let Length halfSpan = inputs.span / 2;
    let Length tipSetback = halfSpan * sin(inputs.sweep) / cos(inputs.sweep);

    // Two airfoil sections, root and tip.
    module Geometry.Profiles.TangentAirfoilProfile root;
    root.chord = inputs.rootChord;
    root.upperStrength = inputs.upperStrength;
    root.lowerStrength = inputs.lowerStrength;
    module Geometry.Profiles.TangentAirfoilProfile tip;
    tip.chord = inputs.tipChord;
    tip.leadingEdgeX = tipSetback;
    tip.station = -halfSpan;
    tip.upperStrength = inputs.upperStrength;
    tip.lowerStrength = inputs.lowerStrength;
    let List<SplineCurve> sections = [root.upper, root.lower, tip.upper, tip.lower];

    // Skin: straight lines from root to tip.
    module Geometry.Surfaces.RuledSplineSurface upperSkin;
    upperSkin.first = root.upper;
    upperSkin.second = tip.upper;
    module Geometry.Surfaces.RuledSplineSurface lowerSkin;
    lowerSkin.first = root.lower;
    lowerSkin.second = tip.lower;

    // Caps: both splines run leading to trailing edge, so one is read backwards.
    module Geometry.Surfaces.PlanarSplineFace rootCap;
    rootCap.boundaryCurves = [root.upper, root.lower];
    rootCap.reversed = [false, true];
    module Geometry.Surfaces.PlanarSplineFace tipCap;
    tipCap.boundaryCurves = [tip.upper, tip.lower];
    tipCap.reversed = [true, false];
    let List<Surface> skin = [upperSkin.surface, lowerSkin.surface, rootCap.surface, tipCap.surface];

    // Sew the four faces into one solid.
    module Geometry.Solids.ClosedSurfaceSolid wingVolume;
    wingVolume.surfaces = skin;
    outputs.skin.visibility = false;
    outputs.sections.visibility = false;
  }
}
