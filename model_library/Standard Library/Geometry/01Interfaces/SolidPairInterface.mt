MT SolidPairInterface {
  naturalLanguage {
    summary "Carries a target solid and a tool solid as one Boolean-operation connection.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Solid;
    }
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    interface SolidPair contract {
      field Solid target placeholder boxSolid(1 m, 1 m, 1 m);
      field Solid tool placeholder boxSolid(0.5 m, 0.5 m, 2 m);
    }



  }

}

