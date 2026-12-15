MT DatumFeature {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Makes a face of a part datum A, B or C: the faces the part is located from. Geometric tolerances name it. The letter is shown on the model and put on the drawing. The shape stays as it was."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter String letter default "A";
  }
  steps {
    operation datumFeature;
  }
}
