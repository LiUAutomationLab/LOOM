MT WeldStrength {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Checks fillet welds under a load: click the weld beads and type the load in kN and the ultimate strength of the weaker part joined. The stress on the throat is held against EN 1993-1-8, the simplified method. Leg and length are read from the beads. Without the strength it says so and does not pass. A hand calculation: it does not replace a design check by a responsible engineer."; useWhen "Use it on a fillet weld whose load you know."; }
  outputs {
    output List<Solid> joint;
    output Real utilisation;
    output Boolean passes;
  }
  parameters {
    parameter List<Solid> joint required;
    parameter Real shear domain [0,1000000] default 0;
    parameter Real tension domain [0,1000000] default 0;
    parameter Real strength domain [0,5000] default 0;
    parameter Real correlation domain [0.8,1] default 1;
    parameter Real partialFactor domain [1,10] default 1.25;
    parameter Length leg domain [0 m,0.1 m] default 0 m;
    parameter Length length domain [0 m,1000 m] default 0 m;
  }
  steps {
    operation weldStrength;
  }
}
