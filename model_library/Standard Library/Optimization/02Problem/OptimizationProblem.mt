MT OptimizationProblem {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "What a study varies, what it seeks and what it must keep, over one evaluator.";
    concepts {
      Optimization.Problem;
    }
  }

  configuration {
    parameter Integer budget domain [1, 1000000] default 100;
  }

  engineering {
    module Optimization.Problem.DesignVariable variables;
    module Optimization.Problem.Objective objectives;
    module Optimization.Problem.Constraint constraints;
    module Optimization.DOE.SamplingPlan sampling;
    module Optimization.Optimizers.Optimizer optimizer;
    module Optimization.Interfaces.Evaluator evaluator;
    module Optimization.Interfaces.StudyResult result;
    require interface evaluator.contract as evaluatorPort cardinality [1, 1];
    expose interface result.contract as resultPort cardinality [1, 1];
  }

}
