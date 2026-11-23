MT OrientedBox {
  descriptor { usage Template; }
  naturalLanguage { summary "Rigidly place a native box in an explicit frame. Dimensions and orientation are supplied by MT callers."; }
  methodSignature {
    input Point minimum source configuration.minimum;
    input Point maximum source configuration.maximum;
    input RigidFrame frame source configuration.frame;
    output Solid solid source algorithm.placed.solid;
  }
  configuration {
    parameter Point minimum required;
    parameter Point maximum required;
    parameter RigidFrame frame required;
  }
  algorithm {
    module Geometry.Solids.BoxSolid local;
    local.minimum = inputs.minimum; local.maximum = inputs.maximum;
    module Geometry.Solids.PlaceSolidInFrame placed;
    placed.solid = local.solid; placed.origin = inputs.frame.origin; placed.axes = inputs.frame.axes;
  }
}
