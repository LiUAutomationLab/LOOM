MT ProcessStep {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "Operations done together at one place, in one setup.";
    concepts {
      Production.ProcessStep;
    }
  }

  configuration {
    parameter Integer number domain [0, 100000] default 10;
  }

  engineering {
    module Production.Interfaces.ProductInterface input;
    module Production.Interfaces.ProductInterface output;
    module Production.Interfaces.ResourceInterface resource;
    require interface input.contract as inputPort cardinality [0, 64];
    expose interface output.contract as outputPort cardinality [1, 1];
    require interface resource.contract as resourcePort cardinality [0, 16];
  }

}
