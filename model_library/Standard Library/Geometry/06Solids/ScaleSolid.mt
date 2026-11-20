MT ScaleSolid {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Apply three explicit positive scale factors about the world origin to a native solid. Exact transformed topology is retained."; }
  methodSignature {
    input Solid solid source configuration.solid;
    input List<Real> factors source configuration.factors;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Real> factors default [1, 1, 1];
  }
  algorithm {
    operation scaleSolid;
    arguments { solid = inputs.solid; factors = inputs.factors; }
  }
}
