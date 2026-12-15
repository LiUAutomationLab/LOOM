MT PipeLengths {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Pieces of pipe cut to the length you can buy: a straight longer than longest becomes full lengths and a rest, with a butt weld or a coupling between. When the rest would be shorter than the pipe is wide the last two are made equal. longest 0 takes it from the Line class of the route, and with none nothing is cut. Pipe fittings does this by itself. The coupling is a stand-in shape: no standard is named for its size."; useWhen "Use it when a straight is longer than the pipe you buy."; }
  outputs {
    output List<Solid> pieces;
    output Integer cuts;
  }
  parameters {
    parameter Curve route required;
    parameter List<Solid> pieces required;
    parameter Length longest domain [0 m,100 m] default 0 m;
    parameter String join domain ["", "butt weld", "coupling"] default "";
  }
  steps {
    operation pipeLengths;
  }
}
