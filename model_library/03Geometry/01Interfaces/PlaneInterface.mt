MT PlaneInterface {
  naturalLanguage {
    summary "Carries one reference plane as a geometric connection contract.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Plane;
    }
  }

  geometryObjects {
    interface PlaneContract contract {
      field Plane plane placeholder standardPlane(XY);
    }
  }
  geometryMethods {

  }
}
