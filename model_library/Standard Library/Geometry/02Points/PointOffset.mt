MT PointOffset {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Creates a point by displacing an existing point in a coordinate frame.";
    concepts { Geometry.Point3D; }
  }
  methodSignature {
    input Point referencePoint cardinality [1, 1];
    value Length dx source configuration.dx;
    value Length dy source configuration.dy;
    value Length dz source configuration.dz;
    output Point point;
    objectMapping {
      referencePoint = referencePoint;
      dx = offset[0];
      dy = offset[1];
      dz = offset[2];
    }
  }
  configuration {
    parameter Length dx default 0 m;
    parameter Length dy default 0 m;
    parameter Length dz default 0 m;
  }
  algorithm {
    operation pointOffset;
    arguments {
      referencePoint = inputs.referencePoint;
      dx = inputs.dx;
      dy = inputs.dy;
      dz = inputs.dz;
    }
  }

}
