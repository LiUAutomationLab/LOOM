MT Evaluator {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries how a design point becomes quantities: a model measure, an analysis result or a formula.";
    concepts {
      Interfaces.OptimizationInterface;
    }
  }

  contract {
    interface Evaluator contract {
      field String inputs optional;
      field String outputs optional;
      field String source optional;
    }
  }

}
