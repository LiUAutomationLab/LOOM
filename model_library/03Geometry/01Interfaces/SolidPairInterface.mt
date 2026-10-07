MT SolidPairInterface {
  naturalLanguage {
    summary "Carries a target solid and a tool solid as one Boolean-operation connection.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.Solid;
    }
  }

  geometryObjects {
    interface SolidPair contract {
      field Solid target placeholder boxSolid(1 m, 1 m, 1 m);
      field Solid tool placeholder boxSolid(0.5 m, 0.5 m, 2 m);
    }
  }
  geometryMethods {

  }
}

