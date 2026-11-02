MT CurveInterface {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries one line or curve as a geometric connection contract.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Curve;
    }
  }

  contract {
    interface Curve contract {
      field Curve curve placeholder line3D(
      point3D(0 m, 0 m, 0 m),
      point3D(1 m, 0 m, 0 m)
      );
    }
  }

}

