MT Drive {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "Controls the power to a motor from a command signal.";
    concepts {
      Mechatronics.Drive;
    }
  }

  engineering {
    module Mechatronics.Interfaces.SignalInterface command;
    module Mechatronics.Interfaces.PowerInterface output;
    require interface command.contract as commandPort cardinality [1, 1];
    expose interface output.contract as outputPort cardinality [1, 1];
  }

}
