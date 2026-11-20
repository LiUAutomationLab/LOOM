MT WingPlanform {
  descriptor { usage Template; }
  naturalLanguage { summary "The planform of a left half wing: a root and a tip AirfoilSection, swept back and tapered, with straight leading and trailing edges. Span is the full wingspan; this half reaches y = -span/2. No surfaces yet."; }
  methodSignature {
    input Length span source configuration.span;
    input Angle sweep source configuration.sweep;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    output List<SplineCurve> sections source algorithm.sections;
    output Line leadingEdge source algorithm.leadingEdge.line;
    output Line trailingEdge source algorithm.trailingEdge.line;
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
    // Where the tip goes: half a span out (-Y), and swept back (+X).
    let Length halfSpan = inputs.span / 2;
    let Length tipSetback = halfSpan * sin(inputs.sweep) / cos(inputs.sweep);

    module WingTutorial.AirfoilSection root;
    root.chord = inputs.rootChord;
    root.upperStrength = inputs.upperStrength;
    root.lowerStrength = inputs.lowerStrength;

    module WingTutorial.AirfoilSection tip;
    tip.chord = inputs.tipChord;
    tip.leadingEdgeX = tipSetback;
    tip.station = -halfSpan;
    tip.upperStrength = inputs.upperStrength;
    tip.lowerStrength = inputs.lowerStrength;

    // The planform outline: straight leading and trailing edges.
    module Geometry.Curves.TwoPointLine leadingEdge;
    leadingEdge.startPoint = root.leadingEdge;
    leadingEdge.endPoint = tip.leadingEdge;
    module Geometry.Curves.TwoPointLine trailingEdge;
    trailingEdge.startPoint = root.trailingEdge;
    trailingEdge.endPoint = tip.trailingEdge;

    let List<SplineCurve> sections = [root.upper, root.lower, tip.upper, tip.lower];
  }
}
