MT Sensor {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "Measures a quantity and gives it as a signal.";
    concepts {
      Mechatronics.Sensor;
    }
  }

  configuration {
    parameter String quantity default "position";
    parameter Real resolution domain [0, 1000000] default 0.001;
  }

  engineering {
    module Mechatronics.Interfaces.SignalInterface signal;
    module Mechatronics.Interfaces.PowerInterface power;
    expose interface signal.contract as signalPort cardinality [1, 1];
    require interface power.contract as powerPort cardinality [0, 1];
  }

}
