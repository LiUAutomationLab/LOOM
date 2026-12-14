MT Surrogate {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "A fast model fitted to study runs that stands in for the evaluator.";
    concepts {
      Optimization.Surrogate;
    }
  }

  configuration {
    parameter String kind domain ["polynomial", "radial basis", "gaussian process", "random forest"] default "radial basis";
  }

  engineering {
    module Optimization.Interfaces.StudyResult runs;
    require interface runs.contract as runsPort cardinality [1, 1];
  }

}
