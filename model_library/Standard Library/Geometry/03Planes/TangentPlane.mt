MT TangentPlane {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The plane touching a face at a picked point, flat or curved: sketch on a cylinder, a cone or a sphere. at is one point on the face (pick it in the 3D view); the plane origin is the nearest point of the face and its normal is the face outward normal there (flip = true points it into the material). angle turns the picked point that far round a round face's axis first (a cylinder, cone, sphere or torus), so the plane touches the face at that angle from the pick: a second flat at 90 degrees round a shaft. reference (a list of one plane) makes the plane tangent to a cylinder or sphere face and parallel to that plane, on the side of the pick; referenceLine (a list of one line parallel to a cylinder axis: an edge, a sketch line) makes it touch the cylinder and hold the line, the one of the two nearer the pick."; useWhen "Use it to sketch on a curved face like a cylinder or sphere, where PlaneFromFace only works on flat faces."; }
  methodSignature {
    values configuration;
    output Plane plane;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Boolean flip default false;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
    parameter List<Plane> reference default [];
    parameter List<Line> referenceLine default [];
  }
  algorithm {
    operation tangentPlane;
  }
}
