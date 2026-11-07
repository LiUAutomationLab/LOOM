MT TutorialWing {
  descriptor { usage Template; }
  naturalLanguage { summary "Wing tutorial surface assembly. Reuses TutorialHalfWing and exposes its four skin/cap faces and section curves. The four explicit faces are sewn into one native solid; this is the completed chapter 3 checkpoint."; }
  methodSignature {
    input Length span source configuration.span;
    input Angle sweep source configuration.sweep;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    output Solid wing source algorithm.wingVolume.solid;
    output List<Surface> skin source algorithm.skin;
    output List<SplineCurve> sections source algorithm.halfWing.sections;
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
    module WingTutorial.library.TutorialHalfWing halfWing;
    halfWing.span = inputs.span;
    halfWing.sweep = inputs.sweep;
    halfWing.rootChord = inputs.rootChord;
    halfWing.tipChord = inputs.tipChord;
    halfWing.upperStrength = inputs.upperStrength;
    halfWing.lowerStrength = inputs.lowerStrength;
    let List<Surface> skin = [halfWing.upperSkin, halfWing.lowerSkin, halfWing.rootCap, halfWing.tipCap];
    outputs.sections.visibility = false;
    module Geometry.Solids.ClosedSurfaceSolid wingVolume;
    wingVolume.surfaces = [halfWing.upperSkin, halfWing.lowerSkin, halfWing.rootCap, halfWing.tipCap];
    outputs.skin.visibility = false;
  }
}
