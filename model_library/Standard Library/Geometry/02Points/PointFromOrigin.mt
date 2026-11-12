MT PointFromOrigin {
  descriptor { usage Template; }
  naturalLanguage {
    summary "Use x, y and z as offsets from a configurable origin point. Its default origin is the world origin, so the default method agrees with PointXYZ.";
    concepts { Language.MethodInterface; Geometry.Point3D; }
  }
  methodSignature {
    input Length x source configuration.x;
    input Length y source configuration.y;
    input Length z source configuration.z;
    input Point origin source configuration.origin;
    output Point point source algorithm.moved.point;
  }
  configuration {
    parameter Length x default 0 m;
    parameter Length y default 0 m;
    parameter Length z default 0 m;
    parameter Point origin default { coordinates: [0 m, 0 m, 0 m] };
  }
  algorithm {
    module Geometry.Points.PointOffset moved;
    moved.referencePoint = inputs.origin;
    moved.dx = inputs.x;
    moved.dy = inputs.y;
    moved.dz = inputs.z;
  }
}
