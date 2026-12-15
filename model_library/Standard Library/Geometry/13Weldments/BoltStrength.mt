MT BoltStrength {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Checks bolts under a load: click the bolts and type the load in kN. Shear, tension and both together are held against EN 1993-1-8, and so is the plate: bearing on the hole and tear-out at the edge. Size and strength class are read from the bolts when they have them. A class or a plate strength that is missing is told, and then the check does not pass. A hand calculation: it does not replace a design check by a responsible engineer."; useWhen "Use it on a bolted joint whose load you know."; }
  outputs {
    output List<Solid> joint;
    output Real utilisation;
    output Boolean passes;
  }
  parameters {
    parameter List<Solid> joint required;
    parameter Real shear domain [0,1000000] default 0;
    parameter Real tension domain [0,1000000] default 0;
    parameter String grade domain ["", "4.6", "5.8", "8.8", "10.9", "12.9", "A2-50", "A2-70", "A4-70", "A4-80"] default "";
    parameter Integer shearPlanes domain [1,10] default 1;
    parameter Boolean threadInShear default true;
    parameter Length plateThickness domain [0 m,1 m] default 0 m;
    parameter String plateMaterial default "";
    parameter Real plateStrength domain [0,5000] default 0;
    parameter Length edgeDistance domain [0 m,10 m] default 0 m;
    parameter Length sideDistance domain [0 m,10 m] default 0 m;
    parameter Length pitch domain [0 m,10 m] default 0 m;
    parameter Real partialFactor domain [1,10] default 1.25;
    parameter Length hole domain [0 m,1 m] default 0 m;
    parameter String size default "";
    parameter Integer count domain [0,10000] default 0;
  }
  steps {
    operation boltStrength;
  }
}
