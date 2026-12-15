MT BondStrength {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Checks a glued, soldered or brazed joint under a load: click the bond layer and type the load in kN and the strength from the data sheet of the product. The mean stress over the area is held against that strength and the safety factor. The app has no strengths of glue or solder: without one it says so and does not pass. A hand calculation: it does not replace a design check by a responsible engineer."; useWhen "Use it on a lap joint with a bond layer whose load you know."; }
  outputs {
    output List<Solid> joint;
    output Real utilisation;
    output Boolean passes;
  }
  parameters {
    parameter List<Solid> joint required;
    parameter Real shear domain [0,1000000] default 0;
    parameter Real tension domain [0,1000000] default 0;
    parameter Real shearStrength domain [0,5000] default 0;
    parameter Real tensionStrength domain [0,5000] default 0;
    parameter Real safetyFactor domain [1,100] default 3;
    parameter Real area domain [0,1000000000] default 0;
  }
  steps {
    operation bondStrength;
  }
}
