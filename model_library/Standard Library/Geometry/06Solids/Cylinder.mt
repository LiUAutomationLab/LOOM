MT Cylinder {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Native closed circular cylinder on an oriented straight Line. End caps are flat; radius is a physical length. No curved sweep, hollow section or rounded cap is implied."; }
  methodSignature {
    input Line axis source configuration.axis;
    input Length radius source configuration.radius;
    output Solid solid;
  }
  configuration {
    parameter Line axis required;
    parameter Length radius domain [0.000001 m,10 m] default 0.08 m;
  }
  algorithm {
    operation cylinder;
    arguments { axis = inputs.axis; radius = inputs.radius; }
  }
}
