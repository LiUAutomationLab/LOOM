MT CurveInterface {
  naturalLanguage {
    summary "Carries one line or curve as a geometric connection contract.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Curve;
    }
  }

  geometryObjects {
    interface Curve contract {
      field Curve curve placeholder line3D(
        point3D(0 m, 0 m, 0 m),
        point3D(1 m, 0 m, 0 m)
      );
    }
  }
  geometryMethods {

  }
}

