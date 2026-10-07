MT AircraftAnalysisExample {
  naturalLanguage {
    summary "Declares illustrative structural and aerodynamic analyses for an aircraft revision.";
    concepts {
      Analysis.Example;
    }
  }

  implementation mock {
    productClass = "Engineering.Examples.Aircraft.Aircraft";
    structuralAnalysisClass = "Analysis.FEM.FEMAnalysis";
    aerodynamicAnalysisClass = "Analysis.CFD.CFDAnalysis";
  }
}
