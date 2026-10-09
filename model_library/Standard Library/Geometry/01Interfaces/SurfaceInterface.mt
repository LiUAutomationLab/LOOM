MT SurfaceInterface {
  naturalLanguage {
    summary "Carries one target surface as a geometric connection contract.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Surface;
    }
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    interface Surface contract {
      field Surface surface placeholder planeSurface(XY, 10 m, 10 m);
    }



  }

}

