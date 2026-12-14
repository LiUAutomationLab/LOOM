MT Motor {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "An electric machine that turns power into rotation.";
    concepts {
      Mechatronics.Motor;
    }
  }

  configuration {
    parameter Real ratedPower domain [0, 10000000] default 100;
    parameter Real ratedSpeed domain [0, 100000] default 3000;
  }

  engineering {
    module Mechatronics.Interfaces.PowerInterface power;
    require interface power.contract as powerPort cardinality [1, 1];
  }

}
