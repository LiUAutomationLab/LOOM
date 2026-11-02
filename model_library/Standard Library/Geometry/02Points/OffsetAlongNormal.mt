MT OffsetAlongNormal {
  descriptor { usage Template; }
  naturalLanguage { summary "Move a point by a signed distance along an explicitly supplied unit direction."; }
  methodSignature {
    value Point point source configuration.point;
    value List<Real> normal source configuration.normal;
    value Length distance source configuration.distance;
    output Point point source algorithm.moved.point;
  }
  configuration {
    parameter Point point required;
    parameter List<Real> normal required;
    parameter Length distance default 0 m;
  }

  algorithm {
    module Geometry.Points.PointOffset moved;

    check count(inputs.normal) == 3;
    let Real squaredLength = inputs.normal[0]*inputs.normal[0] + inputs.normal[1]*inputs.normal[1] + inputs.normal[2]*inputs.normal[2];
    check squaredLength > 0.999999 and squaredLength < 1.000001;
    moved.referencePoint = inputs.point;
    moved.dx = inputs.normal[0] * inputs.distance;
    moved.dy = inputs.normal[1] * inputs.distance;
    moved.dz = inputs.normal[2] * inputs.distance;
  }
}
