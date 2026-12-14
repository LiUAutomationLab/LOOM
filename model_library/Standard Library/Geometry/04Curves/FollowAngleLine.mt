MT FollowAngleLine {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Creates a line from an input point using a reference plane, length, and in-plane angle."; useWhen "Use it to draw a line from a point at a specific angle within a reference plane.";
    concepts {
      Geometry.Line3D;
    }
  }

  methodSignature {
    input Point startPoint cardinality [1, 1];
    input Plane referencePlane cardinality [1, 1];
    values configuration;
    output Line line;
  }

  configuration {
    parameter Length length domain [0.001 m, 1000 m] default 1 m;
    parameter Angle angle domain [-360 deg, 360 deg] default 0 deg;
  }

  algorithm {
    operation followAngleLine;
    arguments {
      start = inputs.startPoint;
      direction = inputs.referencePlane;
      length = inputs.length;
      angle = inputs.angle;
    }
  }

}

