MT Operation {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "One thing done to a part with one resource: drill, bend, weld, inspect.";
    concepts {
      Production.Operation;
    }
  }

  configuration {
    parameter String process domain ["machining", "forming", "joining", "additive", "casting", "moulding", "assembly", "surface treatment", "inspection"] default "machining";
    parameter Real cycleTime domain [0, 1000000] default 60;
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
