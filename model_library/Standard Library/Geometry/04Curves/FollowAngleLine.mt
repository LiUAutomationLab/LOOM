MT FollowAngleLine {
  descriptor { implementation Primitive; }
  about {
    summary "Creates a line from an input point using a reference plane, length, and in-plane angle."; useWhen "Use it to draw a line from a point at a specific angle within a reference plane.";
    concepts {
      Geometry.Line3D;
    }
  }

  outputs {
    input Point startPoint cardinality [1, 1];
    input Plane referencePlane cardinality [1, 1];
    output Line line;
  }

  parameters {
    parameter Length length domain [0.001 m, 1000 m] default 1 m;
    parameter Angle angle domain [-360 deg, 360 deg] default 0 deg;
  }

  steps {
    operation followAngleLine;
    arguments {
      start = inputs.startPoint;
      direction = inputs.referencePlane;
      length = inputs.length;
      angle = inputs.angle;
    }
  }

}

