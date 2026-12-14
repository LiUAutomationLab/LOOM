MT Actuator {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "Turns a command signal and power into motion or force.";
    concepts {
      Mechatronics.Actuator;
    }
  }

  configuration {
    parameter String kind domain ["electric", "pneumatic", "hydraulic"] default "electric";
  }

  engineering {
    module Mechatronics.Interfaces.SignalInterface command;
    module Mechatronics.Interfaces.PowerInterface power;
    require interface command.contract as commandPort cardinality [1, 1];
    require interface power.contract as powerPort cardinality [1, 1];
  }

}
