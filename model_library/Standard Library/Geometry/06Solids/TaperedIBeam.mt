MT TaperedIBeam {
  descriptor { usage Template; }
  naturalLanguage { summary "A thin tapered spar web and two flanges from four supplied web corners. Three ordinary plate MTs are fused into one native I-section solid."; }
  methodSignature {
    input List<Point> corners source configuration.corners;
    input Length webThickness source configuration.webThickness;
    input Length flangeWidth source configuration.flangeWidth;
    input Length flangeThickness source configuration.flangeThickness;
    output Solid solid source algorithm.beam.solid;
  }
  configuration {
    parameter List<Point> corners required;
    parameter Length webThickness default 0.008 m;
    parameter Length flangeWidth default 0.08 m;
    parameter Length flangeThickness default 0.012 m;
  }
  algorithm {
    check count(inputs.corners) == 4;
    let List<Point> centred = [{coordinates: [p.coordinates[0] + inputs.webThickness / 2, p.coordinates[1], p.coordinates[2]]} for p in inputs.corners];
    module Geometry.Solids.PlateFromCorners web;
    web.corners = centred; web.thickness = inputs.webThickness;
    let List<Point> top = [];
    let List<Point> bottom = [];
    for each j in [1, 2] {
      for each sign in [-1, 1] {
        append {coordinates: [inputs.corners[j].coordinates[0] + sign * inputs.flangeWidth / 2, inputs.corners[j].coordinates[1], inputs.corners[j].coordinates[2] + inputs.flangeThickness / 2]} to top;
      }
    }
    for each j in [0, 3] {
      for each sign in [-1, 1] {
        append {coordinates: [inputs.corners[j].coordinates[0] + sign * inputs.flangeWidth / 2, inputs.corners[j].coordinates[1], inputs.corners[j].coordinates[2] + inputs.flangeThickness / 2]} to bottom;
      }
    }
    module Geometry.Solids.PlateFromCorners upper;
    upper.corners = [top[0], top[1], top[3], top[2]]; upper.thickness = inputs.flangeThickness;
    module Geometry.Solids.PlateFromCorners lower;
    lower.corners = [bottom[0], bottom[1], bottom[3], bottom[2]]; lower.thickness = inputs.flangeThickness;
    module Geometry.Boolean.BooleanUnion first;
    first.target = web.solid; first.tool = upper.solid;
    module Geometry.Boolean.BooleanUnion beam;
    beam.target = first.solid; beam.tool = lower.solid;
  }
}
