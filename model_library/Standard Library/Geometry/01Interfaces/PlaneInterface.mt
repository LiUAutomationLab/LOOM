MT PlaneInterface {
  naturalLanguage {
    summary "Carries one reference plane as a geometric connection contract.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Plane;
    }
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    interface PlaneContract contract {
      field Plane plane placeholder standardPlane(XY);
    }



  }

}
