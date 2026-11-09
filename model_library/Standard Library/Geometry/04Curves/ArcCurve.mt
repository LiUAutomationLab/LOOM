MT ArcCurve {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Native exact circular arc of radius around centerPoint in plane, from startAngle to endAngle. Angles are measured in the plane as for CircleProfile: 0 deg points along Z x normal (X x normal when the normal is close to Z), 90 deg along normal x that; for a plane facing +X, 0 deg is +Y and 90 deg is +Z. The arc turns from startAngle towards endAngle without wrapping, so 180 deg to 0 deg passes 90 deg and 180 deg to 360 deg passes 270 deg. The result is a SplineCurve, so ruled faces, planar faces and sewing accept it like a cubic spline."; }
  methodSignature {
    input Point centerPoint cardinality [1, 1];
    input Plane plane cardinality [1, 1];
    input Length radius source configuration.radius;
    input Angle startAngle source configuration.startAngle;
    input Angle endAngle source configuration.endAngle;
    output SplineCurve arc;
  }
  configuration {
    parameter Length radius domain [0.001 m, 500 m] default 1 m;
    parameter Angle startAngle domain [-360 deg, 720 deg] default 0 deg;
    parameter Angle endAngle domain [-360 deg, 720 deg] default 180 deg;
  }
  algorithm {
    operation arcCurve;
    arguments {
      centerPoint = inputs.centerPoint;
      plane = inputs.plane;
      radius = inputs.radius;
      startAngle = inputs.startAngle;
      endAngle = inputs.endAngle;
    }
  }
}
