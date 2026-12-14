MT Controller {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "Reads signals and gives commands by a control law or program.";
    concepts {
      Mechatronics.Controller;
    }
  }

  configuration {
    parameter String kind domain ["PLC", "microcontroller", "robot controller", "PC"] default "PLC";
    parameter Real cycleTime domain [0, 10] default 0.01;
  }

  engineering {
    module Mechatronics.Interfaces.SignalInterface inputs;
    module Mechatronics.Interfaces.SignalInterface outputs;
    require interface inputs.contract as inputPort cardinality [0, 1024];
    expose interface outputs.contract as outputPort cardinality [0, 1024];
  }

}
