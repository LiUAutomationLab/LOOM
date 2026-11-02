MT SurfaceInterface {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries one target surface as a geometric connection contract.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Surface;
    }
  }

  contract {
    interface Surface contract {
      field Surface surface placeholder planeSurface(XY, 10 m, 10 m);
    }
  }

}

