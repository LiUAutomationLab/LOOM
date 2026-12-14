MT OffsetPlane {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A reference plane parallel to another plane, a distance along its normal (a negative distance goes the other way). Use it to place a sketch above or beside another. It keeps the normal and the sketch axes of the plane it starts from. Mind the front plane: XZ has normal -Y, so distance 20 mm from XZ lands at Y = -20 mm; use -20 mm for Y = +20 mm. XY goes up (+Z), YZ goes toward +X."; useWhen "Use it to create a reference plane parallel to an existing one at a specific distance along its normal."; }
  methodSignature {
    values configuration;
    output Plane plane;
  }
  configuration {
    parameter Plane plane required;
    parameter Length distance domain [-1000 m,1000 m] default 0.05 m;
  }
  algorithm {
    operation offsetPlane;
  }
}
