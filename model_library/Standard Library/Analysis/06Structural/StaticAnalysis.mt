MT StaticAnalysis {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "Predicts the deformation and stress of a design under steady loads.";
    concepts {
      Analysis.StaticAnalysis;
    }
  }

  configuration {
    parameter String method domain ["beam", "frame", "finite element", "hand calculation"] default "finite element";
    parameter Boolean nonlinear default false;
  }

  engineering {
    module Analysis.Interfaces.AnalysisModel model;
    module Analysis.Interfaces.AnalysisResult result;
    require interface model.contract as modelPort cardinality [1, 1];
    expose interface result.contract as resultPort cardinality [1, 1];
  }

}
