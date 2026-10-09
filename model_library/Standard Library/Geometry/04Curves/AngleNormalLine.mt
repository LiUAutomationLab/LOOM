MT AngleNormalLine {
  naturalLanguage {
    summary "Creates a finite line from a start point at an angle to a reference line in a reference plane.";
    concepts {
      Geometry.Line3D;
    }
  }

  methodSignature {
    input Point startPoint cardinality [1, 1];
    input Line referenceLine cardinality [1, 1];
    input Plane referencePlane cardinality [1, 1];
    value Angle angle source configuration.angle;
    value Length length source configuration.length;
    output Line line;
  }

  configuration {
    parameter Length length domain [0.001 m, 1000 m] default 1 m;
    parameter Angle angle domain [-360 deg, 360 deg] default 90 deg;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.PointInterface anchor;
    module Geometry.Interfaces.PlaneInterface support;
    module Geometry.Interfaces.CurveInterface referenceLine;
    module Geometry.Interfaces.CurveInterface resultInterface;
    require interface anchor.contract as anchorPort cardinality [1, 1];
    require interface support.contract as supportPort cardinality [1, 1];
    require interface referenceLine.contract as referenceLinePort cardinality [1, 1];
    expose interface resultInterface.contract as curvePort cardinality [0, 64];
    output Line3D line {
      requires {
        anchorPort;
        supportPort;
        referenceLinePort;
      }
      realization auto;
    }


    operation angleNormalLine;
    arguments {
      start = anchor.contract.point;
      referenceLine = referenceLine.contract.curve;
      plane = support.contract.plane;
      angle = configuration.angle;
      length = configuration.length;
    }
    bindings {
      resultInterface.contract.curve = line;
    }

  }

}
