MT SurfaceInterface {
  naturalLanguage {
    summary "Carries one target surface as a geometric connection contract.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Surface;
    }
  }

  geometryObjects {
    interface Surface contract {
      field Surface surface placeholder planeSurface(XY, 10 m, 10 m);
    }
  }
  geometryMethods {

  }
}

