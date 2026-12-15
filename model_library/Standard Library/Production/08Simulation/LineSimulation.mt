MT LineSimulation {
  descriptor { role Declaration; }
  about {
    summary "Runs a line as discrete events to find throughput, waiting and bottlenecks.";
    concepts {
      Production.Simulation;
    }
  }

  parameters {
    parameter Real duration domain [0, 100000000] default 28800;
    parameter Integer seed domain [0, 2147483647] default 0;
  }

  engineering {
    module Production.Interfaces.MaterialFlowPort flow;
    require interface flow.contract as flowPort cardinality [1, 256];
  }

}
