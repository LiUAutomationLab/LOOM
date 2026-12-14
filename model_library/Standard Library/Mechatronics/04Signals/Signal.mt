MT Signal {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "A named signal with its type, unit, range and sampling.";
    concepts {
      Mechatronics.Signal;
    }
  }

  configuration {
    parameter String signalType domain ["analog", "digital", "bus"] default "analog";
    parameter String unit default "";
  }

  engineering {
    module Mechatronics.Interfaces.SignalInterface signal;
    expose interface signal.contract as signalPort cardinality [1, 1];
  }

}
