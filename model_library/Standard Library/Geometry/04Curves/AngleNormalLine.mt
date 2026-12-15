MT AngleNormalLine {
  descriptor { implementation Primitive; }
  about {
    summary "Creates a finite line from a start point at an angle to a reference line in a reference plane."; useWhen "Use it to draw a line at a specific angle to a reference line within a defined plane.";
    concepts {
      Geometry.Line3D;
    }
  }

  outputs {
    input Point startPoint cardinality [1, 1];
    input Line referenceLine cardinality [1, 1];
    input Plane referencePlane cardinality [1, 1];
    value Angle angle source parameters.angle;
    value Length length source parameters.length;
    output Line line;
  }

  parameters {
    parameter Length length domain [0.001 m, 1000 m] default 1 m;
    parameter Angle angle domain [-360 deg, 360 deg] default 90 deg;
  }

  steps {
    operation angleNormalLine;
    arguments {
      start = inputs.startPoint;
      referenceLine = inputs.referenceLine;
      plane = inputs.referencePlane;
      angle = inputs.angle;
      length = inputs.length;
    }
  }

}
