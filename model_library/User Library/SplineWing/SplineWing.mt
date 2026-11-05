MT SplineWing {
  descriptor { usage Template; }
  naturalLanguage { summary "Left swept half-wing with six public controls. Upper/lower skins and explicit root/tip caps are sewn by ClosedSurfaceSolid into one native solid. Span retains the nominal full-wingspan convention, so this left half extends to -span/2."; }
  methodSignature {
    input Length span source configuration.span;
    input Angle sweep source configuration.sweep;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    output Solid solid source algorithm.volume.solid;
    output List<Surface> skin source algorithm.skin;
    output List<SplineCurve> sections source algorithm.sections.items;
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
    module SplineWing.library.HalfWing left;
    left.fullSpan = inputs.span;
    left.sweep = inputs.sweep;
    left.rootChord = inputs.rootChord;
    left.tipChord = inputs.tipChord;
    left.side = -1;
    left.upperStrength = inputs.upperStrength;
    left.lowerStrength = inputs.lowerStrength;


    let List<Surface> skin = [left.upperSkin, left.lowerSkin, left.rootCap, left.tipCap];
    module Geometry.Solids.ClosedSurfaceSolid volume;
    volume.surfaces = algorithm.skin;
    module Collections.Lists.Flatten<SplineCurve> sections;
    sections.rows = [left.sections];
    outputs.skin.visibility = true;
    volume.visibility = true;
  }
  annotation {



    diagram {

      place "implementation:body:@inputs" x -60.96931423206177 y 1.354873649601359;
      place "implementation:body:@outputs" x 1100.906859558543 y 168.0043325505702;
      place "implementation:body:algorithm.left" x 320 y 0;
      place "implementation:body:algorithm.right" x 320 y 578;
      place "implementation:body:algorithm.sections" x 619.6768952559794 y -73.16317707847412;
    }
  }
}
