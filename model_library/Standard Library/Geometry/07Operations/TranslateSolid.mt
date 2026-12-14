MT TranslateSolid {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Moves a solid by a distance along X, Y and Z (dx, dy, dz) without turning it."; useWhen "Use it to shift a solid by specific X, Y, and Z distances without rotating it."; }
  methodSignature {
    value Solid solid source configuration.solid;
    value Length dx source configuration.dx;
    value Length dy source configuration.dy;
    value Length dz source configuration.dz;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Length dx default 0 m; parameter Length dy default 0 m; parameter Length dz default 0 m;
  }
  algorithm {
    operation translateSolid;
  }
}
