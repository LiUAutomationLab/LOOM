MT TwoPointLine {
  naturalLanguage {
    summary "Creates a straight line between two supplied three-dimensional points.";
    concepts {
      Geometry.Line3D;
    }
  }

  methodSignature {
    input Point startPoint cardinality [1, 1];
    input Point endPoint cardinality [1, 1];
    output Line line;
    objectMapping {
      startPoint = startPoint;
      endPoint = endPoint;
    }
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.PointPairInterface endpoints;
    module Geometry.Interfaces.CurveInterface resultInterface;
    require interface endpoints.contract as endpointsPort cardinality [1, 1];
    expose interface resultInterface.contract as curvePort cardinality [0, 64];
    output Line3D line {
      requires {
        endpointsPort;
      }
      realization auto;
    }


    operation lineBetweenPoints;
    arguments {
      start = endpoints.contract.startPoint;
      end = endpoints.contract.endPoint;
    }
    bindings {
      resultInterface.contract.curve = line;
    }

  }

}
