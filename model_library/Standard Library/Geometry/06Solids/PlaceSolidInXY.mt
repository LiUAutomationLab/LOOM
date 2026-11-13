MT PlaceSolidInXY {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Rigidly place a native solid at a world origin with its local X axis turned by heading about +Z."; }
  methodSignature {
    input Solid solid source configuration.solid;
    input Point origin source configuration.origin;
    input Angle heading source configuration.heading;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Point origin default {coordinates: [0 m, 0 m, 0 m]};
    parameter Angle heading default 0 deg;
  }
  algorithm {
    operation placeSolidInXY;
    arguments {
      solid = inputs.solid;
      origin = inputs.origin;
      heading = inputs.heading;
    }
  }
}
