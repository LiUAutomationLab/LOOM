MT WingRib {
  descriptor { usage Template; }
  naturalLanguage { summary "One rib of the left half wing at a station between the root (0 m) and the tip (-span/2): the airfoil section that fits the skin there, as a flat plate thickness thick, grown towards the root."; }
  methodSignature {
    input Length span source configuration.span;
    input Angle sweep source configuration.sweep;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    input Length station source configuration.station;
    input Length thickness source configuration.thickness;
    output Solid solid source algorithm.rib.solid;
  }
  configuration {
    parameter Length span domain [1 m, 60 m] default 10 m;
    parameter Angle sweep domain [-30 deg, 60 deg] default 30 deg;
    parameter Length rootChord domain [0.2 m, 20 m] default 3 m;
    parameter Length tipChord domain [0.2 m, 20 m] default 2 m;
    parameter Real upperStrength domain [0.05, 1.5] default 0.5;
    parameter Real lowerStrength domain [0.05, 1.5] default 0.35;
    parameter Length station domain [-30 m, 0 m] default -2.5 m;
    parameter Length thickness domain [0.001 m, 0.5 m] default 0.02 m;
  }
  algorithm {
    let Length halfSpan = inputs.span / 2;
    check inputs.station >= -halfSpan;

    // The planform at this station: chord and leading edge change linearly from root to tip.
    let Real fraction = -inputs.station / halfSpan;
    let Length chord = inputs.rootChord + fraction * (inputs.tipChord - inputs.rootChord);
    let Length leadingEdgeX = -inputs.station * sin(inputs.sweep) / cos(inputs.sweep);

    module WingTutorial.AirfoilSection section;
    section.chord = chord;
    section.leadingEdgeX = leadingEdgeX;
    section.station = inputs.station;
    section.upperStrength = inputs.upperStrength;
    section.lowerStrength = inputs.lowerStrength;

    module Geometry.Surfaces.PlanarSplineFace face;
    face.boundaryCurves = [section.upper, section.lower];
    face.reversed = [false, true];

    // Give the face its thickness, towards the root (+Y).
    module Geometry.Points.PointXYZ towardRoot;
    towardRoot.x = leadingEdgeX + chord / 2;
    towardRoot.y = inputs.station + 1 m;
    towardRoot.z = 0 m;
    module Geometry.Solids.ThickenSurface rib;
    rib.surfaces = [face.surface];
    rib.thickness = inputs.thickness;
    rib.towardPoint = towardRoot.point;
  }
}
