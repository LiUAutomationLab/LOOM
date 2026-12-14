MT MaterialCondition {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "The state a material is delivered or used in: heat treatment, temper, cold work.";
    concepts {
      Materials.MaterialCondition;
    }
  }

  configuration {
    parameter String designation default "as rolled";
  }

}
