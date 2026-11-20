MT CircularHoleAtFrame {
  descriptor { usage Template; }
  naturalLanguage { summary "Subtract an explicit native cylinder along frame Y. Offset is local X, depth is the cutting cylinder length; the caller must span the target for a through-hole."; }
  methodSignature {
    input Solid solid source configuration.solid;
    input PlanarFrame frame source configuration.frame;
    input Length offset source configuration.offset;
    input Length radius source configuration.radius;
    input Length depth source configuration.depth;
    output Solid solid source algorithm.cut.solid;
  }
  configuration {
    parameter Solid solid required;
    parameter PlanarFrame frame required;
    parameter Length offset default 0 m;
    parameter Length radius domain [0.0001 m, 10 m] default 0.04 m;
    parameter Length depth domain [0.001 m, 100 m] default 0.1 m;
  }
  algorithm {
    module Geometry.Points.PointInPlanarFrame first;
    first.frame = inputs.frame; first.x = inputs.offset; first.y = -inputs.depth / 2;
    module Geometry.Points.PointInPlanarFrame last;
    last.frame = inputs.frame; last.x = inputs.offset; last.y = inputs.depth / 2;
    module Geometry.Curves.TwoPointLine axis;
    axis.startPoint = first.point; axis.endPoint = last.point;
    module Geometry.Solids.Cylinder tool;
    tool.axis = axis.line; tool.radius = inputs.radius;
    module Geometry.Boolean.BooleanDifference cut;
    cut.target = inputs.solid; cut.tool = tool.solid;
  }
}
