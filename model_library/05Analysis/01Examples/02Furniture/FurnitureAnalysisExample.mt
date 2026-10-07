MT FurnitureAnalysisExample {
  naturalLanguage {
    summary "Declares an illustrative structural analysis for a furniture revision.";
    concepts {
      Analysis.Example;
    }
  }

  implementation mock {
    productClass = "Engineering.Examples.Furniture.Table";
    structuralAnalysisClass = "Analysis.FEM.FEMAnalysis";
  }
}
