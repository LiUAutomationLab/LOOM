MT PlaceByMatrix {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Carries a solid by a rigid motion given as a rotation matrix (m11 to m33, row by row, each row a direction the part's x, y and z axes are turned onto) and a shift (dx, dy, dz): the placement an assembly file gives each instance of a part. Material is kept."; useWhen "Use it to move a solid by a specific rotation matrix and translation vector, for example when you have the exact numbers."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Real m11 default 1; parameter Real m12 default 0; parameter Real m13 default 0;
    parameter Real m21 default 0; parameter Real m22 default 1; parameter Real m23 default 0;
    parameter Real m31 default 0; parameter Real m32 default 0; parameter Real m33 default 1;
    parameter Length dx default 0 m; parameter Length dy default 0 m; parameter Length dz default 0 m;
  }
  algorithm {
    operation placeByMatrix;
  }
}
