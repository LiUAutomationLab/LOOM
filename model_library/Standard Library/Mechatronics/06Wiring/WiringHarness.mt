MT WiringHarness {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "The wires and connectors that carry signals and power; its routed geometry is a Geometry cable.";
    concepts {
      Mechatronics.Harness;
    }
  }

  engineering {
    module Mechatronics.Interfaces.SignalInterface signals;
    module Mechatronics.Interfaces.PowerInterface power;
    require interface signals.contract as signalPort cardinality [0, 1024];
    require interface power.contract as powerPort cardinality [0, 64];
  }

}
