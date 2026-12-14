MT DrillAcross {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Drills a round hole through a solid along the straight line between two points given by their coordinates (any direction, unlike Hole, which goes straight down). The tool is a cylinder between the points, so start and end outside the part for a through hole. Material is kept."; }
  methodSignature {
    value Solid solid source configuration.solid;
    value Length x1 source configuration.x1;
    value Length y1 source configuration.y1;
    value Length z1 source configuration.z1;
    value Length x2 source configuration.x2;
    value Length y2 source configuration.y2;
    value Length z2 source configuration.z2;
    value Length radius source configuration.radius;
    output Solid solid source algorithm.cut.solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Length x1 default 0 mm; parameter Length y1 default 0 mm; parameter Length z1 default 0 mm;
    parameter Length x2 default 0 mm; parameter Length y2 default 0 mm; parameter Length z2 default 10 mm;
    parameter Length radius domain [0.000001 m,10 m] default 2 mm;
  }
  algorithm {
    module Geometry.Points.PointXYZ start;
    start.x = inputs.x1; start.y = inputs.y1; start.z = inputs.z1;
    module Geometry.Points.PointXYZ end;
    end.x = inputs.x2; end.y = inputs.y2; end.z = inputs.z2;
    module Geometry.Curves.TwoPointLine axis;
    axis.startPoint = start.point;
    axis.endPoint = end.point;
    module Geometry.Solids.Cylinder drill;
    drill.axis = axis.line;
    drill.radius = inputs.radius;
    module Geometry.Boolean.BooleanDifference cut;
    cut.target = inputs.solid;
    cut.tool = drill.solid;
  }
}
