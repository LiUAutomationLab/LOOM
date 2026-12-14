MT ParameterSweep {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "Runs a design over a range of one or more parameters and records each result.";
    concepts {
      Optimization.Study;
    }
  }

  configuration {
    parameter Integer steps domain [1, 10000] default 10;
  }

  engineering {
    module Optimization.Interfaces.Evaluator evaluator;
    module Optimization.Interfaces.StudyResult result;
    require interface evaluator.contract as evaluatorPort cardinality [1, 1];
    expose interface result.contract as resultPort cardinality [1, 1];
  }

}
