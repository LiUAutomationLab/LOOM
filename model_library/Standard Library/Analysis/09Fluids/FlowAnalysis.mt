MT FlowAnalysis {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "Predicts the flow around or through a design and the forces it causes.";
    concepts {
      Analysis.FlowAnalysis;
    }
  }

  configuration {
    parameter String regime domain ["internal", "external", "glide"] default "external";
    parameter Speed velocity domain [0 m/s, 1000 m/s] default 10 m/s;
  }

  engineering {
    module Analysis.Interfaces.AnalysisModel model;
    module Analysis.Interfaces.AnalysisResult result;
    require interface model.contract as modelPort cardinality [1, 1];
    expose interface result.contract as resultPort cardinality [1, 1];
  }

}
