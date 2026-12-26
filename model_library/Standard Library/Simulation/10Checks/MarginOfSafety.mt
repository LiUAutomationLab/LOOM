MT MarginOfSafety {
  descriptor { role Declaration; }
  about {
    summary "Compares a result with what it may reach and states the margin: margin = allowable / (factorOfSafety x actual) - 1, at or above 0 passes. Saved with a frame check study for its governing check (yield or buckling).";
    concepts {
      Simulation.Check;
    }
  }

  parameters {
    parameter Real factorOfSafety domain [0, 100] default 1.5;
    parameter String quantity default "";
    parameter Real actual default 0;
    parameter Real allowable default 0;
    parameter Real margin default 0;
  }

  engineering {
    module Simulation.Interfaces.AnalysisResult result;
    module Simulation.Interfaces.Criterion criterion;
    require interface result.contract as resultPort cardinality [1, 1];
    require interface criterion.contract as criterionPort cardinality [1, 64];
  }

}
