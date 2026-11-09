MT ComposedWing {
  descriptor { usage Template; }
  naturalLanguage { summary "A left half wing with ribs, to be composed by the assistant from WingSkin and WingRib."; }
  methodSignature {
    input Length span source configuration.span;
    input Angle sweep source configuration.sweep;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    input Length ribThickness source configuration.ribThickness;
    output List<Solid> ribs source algorithm.ribs;
    output Solid wing source algorithm.wingSolid.solid;
  }
  configuration {
    parameter Length span domain [1 m, 60 m] default 10 m;
    parameter Angle sweep domain [-30 deg, 60 deg] default 30 deg;
    parameter Length rootChord domain [0.2 m, 20 m] default 3 m;
    parameter Length tipChord domain [0.2 m, 20 m] default 2 m;
    parameter Real upperStrength domain [0.05, 1.5] default 0.5;
    parameter Real lowerStrength domain [0.05, 1.5] default 0.35;
    parameter Length ribThickness domain [0.002 m, 0.2 m] default 0.02 m;
  }
  algorithm {
    let Length halfSpan = inputs.span / 2;

    module WingTutorial.WingSkin skin;
    skin.lowerStrength = inputs.lowerStrength;
    skin.rootChord = inputs.rootChord;
    skin.span = inputs.span;
    skin.sweep = inputs.sweep;
    skin.tipChord = inputs.tipChord;
    skin.upperStrength = inputs.upperStrength;

    module Geometry.Solids.ClosedSurfaceSolid wingSolid;
    wingSolid.surfaces = [skin.upperSkin, skin.lowerSkin, skin.rootCap, skin.tipCap];

    module WingTutorial.WingRib rib1;
    rib1.lowerStrength = inputs.lowerStrength;
    rib1.rootChord = inputs.rootChord;
    rib1.span = inputs.span;
    rib1.station = -0.1 * halfSpan;
    rib1.sweep = inputs.sweep;
    rib1.thickness = inputs.ribThickness;
    rib1.tipChord = inputs.tipChord;
    rib1.upperStrength = inputs.upperStrength;

    module WingTutorial.WingRib rib2;
    rib2.lowerStrength = inputs.lowerStrength;
    rib2.rootChord = inputs.rootChord;
    rib2.span = inputs.span;
    rib2.station = -0.3 * halfSpan;
    rib2.sweep = inputs.sweep;
    rib2.thickness = inputs.ribThickness;
    rib2.tipChord = inputs.tipChord;
    rib2.upperStrength = inputs.upperStrength;

    module WingTutorial.WingRib rib3;
    rib3.lowerStrength = inputs.lowerStrength;
    rib3.rootChord = inputs.rootChord;
    rib3.span = inputs.span;
    rib3.station = -0.5 * halfSpan;
    rib3.sweep = inputs.sweep;
    rib3.thickness = inputs.ribThickness;
    rib3.tipChord = inputs.tipChord;
    rib3.upperStrength = inputs.upperStrength;

    module WingTutorial.WingRib rib4;
    rib4.lowerStrength = inputs.lowerStrength;
    rib4.rootChord = inputs.rootChord;
    rib4.span = inputs.span;
    rib4.station = -0.7 * halfSpan;
    rib4.sweep = inputs.sweep;
    rib4.thickness = inputs.ribThickness;
    rib4.tipChord = inputs.tipChord;
    rib4.upperStrength = inputs.upperStrength;

    module WingTutorial.WingRib rib5;
    rib5.lowerStrength = inputs.lowerStrength;
    rib5.rootChord = inputs.rootChord;
    rib5.span = inputs.span;
    rib5.station = -0.9 * halfSpan;
    rib5.sweep = inputs.sweep;
    rib5.thickness = inputs.ribThickness;
    rib5.tipChord = inputs.tipChord;
    rib5.upperStrength = inputs.upperStrength;
    let List<Solid> ribs = [rib1.solid, rib2.solid, rib3.solid, rib4.solid, rib5.solid];
  }
}
