MT TranslateSolid {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Moves a solid by a distance along X, Y and Z (dx, dy, dz) without turning it."; useWhen "Use it to shift a solid by specific X, Y, and Z distances without rotating it."; }
  outputs {
    value Solid solid source parameters.solid;
    value Length dx source parameters.dx;
    value Length dy source parameters.dy;
    value Length dz source parameters.dz;
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter Length dx default 0 m; parameter Length dy default 0 m; parameter Length dz default 0 m;
  }
  steps {
    operation translateSolid;
  }
}
