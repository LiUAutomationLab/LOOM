MT ChainBand {
  descriptor { version "0.1"; usage Template; }
  about { summary "The whole chain as one swept tube through the pin centres: a light stand-in for the 440 link plates, used at medium detail."; }
  outputs {
    output Solid solid source steps.tagged.solid;
  }
  parameters {
    parameter List<Point> pins required;
    parameter Length radius domain [0.0005 m,0.02 m] default 0.0035 m;
  }
  steps {
    // the pin list closes the loop on its first pin; a polyline's two ends must differ, so the last pin is left off
    let List<Point> open = [];
    for each k in range(count(inputs.pins) - 1) { append inputs.pins[k] to open; }
    module Geometry.Curves.Polyline path;
    module Geometry.Solids.PipeAlongCurve band;
    module Geometry.Operations.AssignMaterial tagged;
    path.points = open;
    band.path = path.curve; band.radius = inputs.radius;
    tagged.solid = band.solid; tagged.material = "Steel";
  }
}
