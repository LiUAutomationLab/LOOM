MT RibbonCable {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A flat ribbon cable along a route: ways wires side by side at pitch. It bends over its flat side only; a warning names the corners where the route turns it sideways. up is the way its flat side looks."; useWhen "Use it for a flat cable between two boards. For a round cable use Cable run."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Curve route required;
    parameter Integer ways domain [2,200] default 10;
    parameter Length pitch domain [0.1 mm,0.02 m] default 1.27 mm;
    parameter Length thickness domain [0.05 mm,0.01 m] default 0.9 mm;
    parameter Real upX default 0;
    parameter Real upY default 0;
    parameter Real upZ default 1;
    parameter String material default "PVC Rigid";
    parameter String colour default "#9aa0a6";
  }
  steps {
    operation ribbonCable;
  }
}
