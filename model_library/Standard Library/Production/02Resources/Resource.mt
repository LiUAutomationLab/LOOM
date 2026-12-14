MT Resource {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "Something production uses and that has a capacity: a machine, workstation, worker, fixture, tool or gauge.";
    concepts {
      Production.Resource;
    }
  }

  configuration {
    parameter String kind domain ["machine", "workstation", "worker", "fixture", "tool", "gauge", "buffer", "storage"] default "machine";
    parameter Real availability domain [0, 1] default 0.9;
  }

  engineering {
    module Production.Interfaces.ResourceInterface resource;
    expose interface resource.contract as resourcePort cardinality [1, 1];
  }

}
