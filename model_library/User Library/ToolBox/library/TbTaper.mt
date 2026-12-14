MT TbTaper {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A round tapered bar (frustum) between two points given by their coordinates: two Points, a Line and a Cone in one statement. radiusStart is at the first point, radiusEnd at the second; either may be 0 for a point."; }
  methodSignature {
    value Length x1 source configuration.x1;
    value Length y1 source configuration.y1;
    value Length z1 source configuration.z1;
    value Length x2 source configuration.x2;
    value Length y2 source configuration.y2;
    value Length z2 source configuration.z2;
    values configuration;
    output Solid solid source algorithm.bar.solid;
  }
  configuration {
    parameter Length x1 default 0 mm; parameter Length y1 default 0 mm; parameter Length z1 default 0 mm;
    parameter Length x2 default 0 mm; parameter Length y2 default 0 mm; parameter Length z2 default 10 mm;
    parameter Length radiusStart domain [0 m,10 m] default 5 mm;
    parameter Length radiusEnd domain [0 m,10 m] default 2 mm;
  }
  algorithm {
    module Geometry.Points.PointXYZ start;
    start.x = inputs.x1; start.y = inputs.y1; start.z = inputs.z1;
    module Geometry.Points.PointXYZ end;
    end.x = inputs.x2; end.y = inputs.y2; end.z = inputs.z2;
    module Geometry.Curves.TwoPointLine axis;
    axis.startPoint = start.point;
    axis.endPoint = end.point;
    module Geometry.Solids.Cone bar;
    bar.axis = axis.line;
    bar.radiusStart = inputs.radiusStart;
    bar.radiusEnd = inputs.radiusEnd;
  }
}
