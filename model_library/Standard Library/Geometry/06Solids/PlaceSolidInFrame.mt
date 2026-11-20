MT PlaceSolidInFrame {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Rigidly place a native solid in a supplied right-handed orthonormal XYZ frame, preserving volume and topology."; }
  methodSignature {
    input Solid solid source configuration.solid;
    input Point origin source configuration.origin;
    input List<List<Real>> axes source configuration.axes;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Point origin default {coordinates: [0 m, 0 m, 0 m]};
    parameter List<List<Real>> axes default [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
  }
  algorithm {
    operation placeSolidInFrame;
    arguments { solid = inputs.solid; origin = inputs.origin; axes = inputs.axes; }
  }
}
