MT FurnitureAnalysisExample {
  naturalLanguage {
    summary "Declares an illustrative structural analysis for a furniture revision.";
    concepts {
      Analysis.Example;
    }
  }

  implementation mock {
    productClass = "Examples.Engineering.Furniture.Table";
    structuralAnalysisClass = "Analysis.FEM.FEMAnalysis";
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}
