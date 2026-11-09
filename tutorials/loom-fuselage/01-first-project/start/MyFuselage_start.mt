MT MyFuselage {
  descriptor { usage Template; }
  naturalLanguage { summary "My fuselage, built step by step in the LOOM fuselage tutorials."; }
  methodSignature {
    input Length radius source configuration.radius;
    output SplineCurve upperArc source algorithm.upper.arc;
  }
  configuration {
    parameter Length radius domain [0.1 m, 10 m] default 1 m;
  }
  algorithm {
    module Geometry.Points.PointXYZ centre;
    centre.x = 0 m;
    centre.y = 0 m;
    centre.z = 0 m;
  }
}
