MT EnginePod {
  descriptor { usage Template; }
  naturalLanguage { summary "An open annular nacelle: a smooth tangent-station outer fairing with an explicit cylindrical passage. It models neither the fan nor detailed engine or flow geometry."; }
  methodSignature {
    input Length length source configuration.length;
    input Length radius source configuration.radius;
    output Solid solid source algorithm.cowling.solid;
  }
  configuration {
    parameter Length length domain [0.3 m, 15 m] default 3 m;
    parameter Length radius domain [0.05 m, 3 m] default 0.8 m;
  }
  algorithm {
    module Geometry.Solids.SplineStationBody body;
    body.positions = [0 m, 0.15 * inputs.length, 0.7 * inputs.length, inputs.length];
    body.widths = [1.9 * inputs.radius, 2 * inputs.radius, 1.9 * inputs.radius, 1.72 * inputs.radius];
    body.heights = [1.9 * inputs.radius, 2 * inputs.radius, 1.9 * inputs.radius, 1.72 * inputs.radius];
    module Geometry.Points.PointXYZ start;
    start.x = -0.05 * inputs.length;
    module Geometry.Points.PointXYZ end;
    end.x = 1.05 * inputs.length;
    module Geometry.Curves.TwoPointLine axis;
    axis.startPoint = start.point; axis.endPoint = end.point;
    module Geometry.Solids.Cylinder passage;
    passage.axis = axis.line; passage.radius = 0.8 * inputs.radius;
    module Geometry.Boolean.BooleanDifference cowling;
    cowling.target = body.solid; cowling.tool = passage.solid;
  }
}
