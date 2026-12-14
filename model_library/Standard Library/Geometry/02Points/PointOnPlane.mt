MT PointOnPlane {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A point lying on a plane, the 3D sketch On Plane rule: point (optional; the plane origin when left out) is dropped square onto the plane, then slid u and v along the plane's own sketch axes. distance is how far the given point was off the plane (along its normal). The point carries the plane normal as its direction."; useWhen "Place a point on a specific plane using its local u and v coordinates, rather than on a solid face or along a curve."; }
  methodSignature {
    value Plane plane source configuration.plane;
    value Point point source configuration.point optional;
    value Length u source configuration.u;
    value Length v source configuration.v;
    output Point point;
    output Length distance;
  }
  configuration {
    parameter Plane plane required;
    parameter Point point optional;
    parameter Length u domain [-1000 m,1000 m] default 0 mm;
    parameter Length v domain [-1000 m,1000 m] default 0 mm;
  }
  algorithm {
    operation pointOnPlane;
  }
}
