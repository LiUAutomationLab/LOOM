MT PointInterface {
  naturalLanguage {
    summary "Carries one three-dimensional point as a geometric connection contract.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Point3D;
    }
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    interface Point contract {
      field Point3D point placeholder point3D(0 m, 0 m, 0 m);
    }



  }

}

