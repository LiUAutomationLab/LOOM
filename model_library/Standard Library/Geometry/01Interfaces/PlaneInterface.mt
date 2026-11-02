MT PlaneInterface {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries one reference plane as a geometric connection contract.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Plane;
    }
  }

  contract {
    interface PlaneContract contract {
      field Plane plane placeholder standardPlane(XY);
    }
  }

}
