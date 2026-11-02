MT PointInterface {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries one three-dimensional point as a geometric connection contract.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Point3D;
    }
  }

  contract {
    interface Point contract {
      field Point3D point placeholder point3D(0 m, 0 m, 0 m);
    }
  }

}

