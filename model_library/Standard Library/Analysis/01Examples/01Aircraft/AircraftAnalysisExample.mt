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
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}
