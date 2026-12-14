MT ParetoFront {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "The runs no other run beats on every objective at once.";
    concepts {
      Optimization.ParetoFront;
    }
  }

  engineering {
    module Optimization.Interfaces.StudyResult runs;
    require interface runs.contract as runsPort cardinality [1, 1];
  }

}
