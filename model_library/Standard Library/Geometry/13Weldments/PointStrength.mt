MT PointStrength {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Checks clinch points or spot welds under a load: click the points and type the load in kN and the force one point held in a test. No reliable formula gives the strength of a clinch point, so the app asks for the tested force: without it the check does not pass. A hand calculation: it does not replace a design check by a responsible engineer."; useWhen "Use it on clinched or spot welded sheets when you have a test of one point."; }
  outputs {
    output List<Solid> joint;
    output Real utilisation;
    output Boolean passes;
  }
  parameters {
    parameter List<Solid> joint required;
    parameter Real shear domain [0,1000000] default 0;
    parameter Real tension domain [0,1000000] default 0;
    parameter Real shearEach domain [0,100000] default 0;
    parameter Real tensionEach domain [0,100000] default 0;
    parameter Real safetyFactor domain [1,100] default 2;
    parameter Integer count domain [0,10000] default 0;
  }
  steps {
    operation pointStrength;
  }
}
