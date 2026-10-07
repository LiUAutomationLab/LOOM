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

  geometryObjects {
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
  }
  geometryMethods {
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
