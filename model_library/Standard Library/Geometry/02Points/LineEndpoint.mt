MT LineEndpoint {
  naturalLanguage {
    summary "Returns the end point of a directed finite line.";
    concepts { Geometry.Point3D; Geometry.Line3D; }
  }
  methodSignature {
    input Line line cardinality [1, 1];
    output Point point;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.CurveInterface sourceLine;
    module Geometry.Interfaces.PointInterface resultInterface;
    require interface sourceLine.contract as linePort cardinality [1, 1];
    expose interface resultInterface.contract as pointPort cardinality [0, 64];
    output Point3D point { requires { linePort; } realization auto; }
    operation lineEndpoint;
    arguments { line = sourceLine.contract.curve; }
    bindings { resultInterface.contract.point = point; }
  }
}
