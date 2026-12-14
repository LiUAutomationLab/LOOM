MT MarginOfSafety {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "Compares a result with a criterion and states the margin.";
    concepts {
      Analysis.Check;
    }
  }

  configuration {
    parameter Real factorOfSafety domain [0, 100] default 1.5;
  }

  engineering {
    module Analysis.Interfaces.AnalysisResult result;
    module Analysis.Interfaces.Criterion criterion;
    require interface result.contract as resultPort cardinality [1, 1];
    require interface criterion.contract as criterionPort cardinality [1, 64];
  }

}
