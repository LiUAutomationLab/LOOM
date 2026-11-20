MT HandWing {
  descriptor { usage Template; }
  naturalLanguage { summary "A left half wing as a solid: one configured WingSkin, and its four faces sewn into a solid by hand."; }
  methodSignature {
    input Length span source configuration.span;
    input Angle sweep source configuration.sweep;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    output Solid wing source algorithm.wingVolume.solid;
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
    module WingTutorial.WingSkin skin;
    skin.span = inputs.span;
    skin.sweep = inputs.sweep;
    skin.rootChord = inputs.rootChord;
    skin.tipChord = inputs.tipChord;
    skin.upperStrength = inputs.upperStrength;
    skin.lowerStrength = inputs.lowerStrength;

    // Sew the four faces into one solid.
    module Geometry.Solids.ClosedSurfaceSolid wingVolume;
    wingVolume.surfaces = [skin.upperSkin, skin.lowerSkin, skin.rootCap, skin.tipCap];
  }
}
