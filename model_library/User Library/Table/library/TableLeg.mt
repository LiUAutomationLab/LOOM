MT TableLeg {
  // A part of the TableAssembly: drawn standing on the origin, its axis along Z.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A round table leg: a cylinder standing on the ground, as tall as the table's underside."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.column.solid;
  }

  configuration {
    parameter Length height domain [0.1 m,3 m] default 0.72 m;
    parameter Length radius domain [0.005 m,0.3 m] default 0.04 m;
  }

  algorithm {
    module Geometry.Points.PointXYZ foot;
    foot.x = 0 m; foot.y = 0 m; foot.z = 0 m;
    module Geometry.Points.PointXYZ head;
    head.x = 0 m; head.y = 0 m; head.z = inputs.height;
    module Geometry.Curves.TwoPointLine axis;
    axis.startPoint = foot.point; axis.endPoint = head.point;

    module Geometry.Solids.Cylinder column;
    column.axis = axis.line;
    column.radius = inputs.radius;
  }
}
