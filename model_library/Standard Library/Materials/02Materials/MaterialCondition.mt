MT MaterialCondition {
  descriptor { role Declaration; }
  about {
    summary "The state a material is delivered or used in: heat treatment, temper, cold work.";
    concepts {
      Materials.MaterialCondition;
    }
  }

  parameters {
    parameter String designation default "as rolled";
  }

}
