MT RivetStrength {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Checks rivets under a load: click the rivets and type the load in kN. A solid rivet is checked by the area of its filled hole (from memory of EN 1993-1-8, not confirmed). A blind rivet is hollow: give the force its maker says one carries. The sheet is checked for bearing and tear-out at the edge. What is missing is told, and then the check does not pass. A hand calculation: it does not replace a design check by a responsible engineer."; useWhen "Use it on a riveted joint whose load you know."; }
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
    parameter Real shearEach domain [0,100000] default 0;
    parameter Real tensionEach domain [0,100000] default 0;
    parameter Integer shearPlanes domain [1,10] default 1;
    parameter Length plateThickness domain [0 m,1 m] default 0 m;
    parameter String plateMaterial default "";
    parameter Real plateStrength domain [0,5000] default 0;
    parameter Length edgeDistance domain [0 m,10 m] default 0 m;
    parameter Length sideDistance domain [0 m,10 m] default 0 m;
    parameter Length pitch domain [0 m,10 m] default 0 m;
    parameter Real partialFactor domain [1,10] default 1.25;
    parameter Integer count domain [0,10000] default 0;
  }
  steps {
    operation rivetStrength;
  }
}
