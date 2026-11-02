MT Sphere {
  descriptor {
    version "0.11"; usage Template;  implementation Primitive;
  }
  naturalLanguage { summary "Native closed sphere at an MT-supplied center with an explicit physical radius."; }
  methodSignature {
    value Point center source configuration.center;
    value Length radius source configuration.radius;
    output Solid solid;
  }
  configuration {
    parameter Point center required;
    parameter Length radius domain [0.000001 m,1000 m] default 0.08 m;
  }
  algorithm {
    operation sphere;
    arguments { center = inputs.center; radius = inputs.radius; }
  }
}
