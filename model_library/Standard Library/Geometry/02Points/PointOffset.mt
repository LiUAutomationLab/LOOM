MT PointOffset {
  descriptor { implementation Primitive; }
  about {
    summary "Creates a point by displacing an existing point in a coordinate frame."; useWhen "Use it to place a single point at a specific X, Y, and Z distance from an existing reference point.";
    concepts { Geometry.Point3D; }
  }
  outputs {
    input Point referencePoint cardinality [1, 1];
    output Point point;
    objectMapping {
      referencePoint = referencePoint;
      dx = offset[0];
      dy = offset[1];
      dz = offset[2];
    }
  }
  parameters {
    parameter Length dx default 0 m;
    parameter Length dy default 0 m;
    parameter Length dz default 0 m;
  }
  steps {
    operation pointOffset;
    arguments {
      referencePoint = inputs.referencePoint;
      dx = inputs.dx;
      dy = inputs.dy;
      dz = inputs.dz;
    }
  }

}
