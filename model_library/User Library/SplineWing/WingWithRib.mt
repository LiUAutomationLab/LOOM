MT WingWithRib {
  descriptor { usage Template; }
  naturalLanguage { summary "A solid rib sliced from the saved SplineWing. The wing is retained as a hidden public reference, so it can be shown without changing the rib geometry."; }
  methodSignature {
    input Length station source configuration.station;
    input Length thickness source configuration.thickness;
    output Solid wing source algorithm.wing.solid;
    output Solid rib source algorithm.rib.solid;
  }
  configuration {
    parameter Length station default -2.5 m;
    parameter Length thickness domain [0.001 m, 1 m] default 0.04 m;
  }
  algorithm {
    module SplineWing.SplineWing wing;
    module SplineWing.library.Rib rib;
    rib.wing = wing.solid;
    rib.station = inputs.station;
    rib.thickness = inputs.thickness;
    wing.visibility = false;
    rib.visibility = true;
    outputs.wing.visibility = false;
  }
}
