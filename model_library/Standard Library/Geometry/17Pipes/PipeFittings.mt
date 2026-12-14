MT PipeFittings {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A route as a fitted pipeline in one module: every straight piece, cut node to node less the elbows' take-out, and every elbow, as a list of parts, each a line of the bill of materials (the elbows by part number, the straights in the cut list and cut plan). bendCount is the route's (Pipe route gives it); route, outsideDiameter, wall, radius, standard, size, material and line work as in Pipe run. A pipe that is cold-bent in one piece is Pipe run; a pipeline of welded fittings is this."; useWhen "Use it to generate the full list of straight pieces and elbows for a route, ready for the bill of materials."; }
  methodSignature {
    values configuration;
    output List<Solid> pieces source algorithm.pieces;
  }
  configuration {
    parameter Curve route required;
    parameter Integer bendCount domain [0,512] default 0;
    parameter Length outsideDiameter domain [0 m,1 m] default 0 m;
    parameter Length wall domain [0 m,0.1 m] default 0 m;
    parameter Length radius domain [0 m,5 m] default 0 m;
    parameter String standard domain specNames("pipe_sizes", "optional") default "";
    parameter String size default "";
    parameter String material default "Steel";
    parameter String colour default "";
    parameter String line default "";
  }
  algorithm {
    let List<Solid> pieces = [];
    for each i in range(0, inputs.bendCount + 1) {
      module Geometry.Pipes.PipePiece straight;
      straight.route = inputs.route;
      straight.piece = "straight";
      straight.index = i;
      straight.outsideDiameter = inputs.outsideDiameter;
      straight.wall = inputs.wall;
      straight.radius = inputs.radius;
      straight.standard = inputs.standard;
      straight.size = inputs.size;
      straight.material = inputs.material; straight.colour = inputs.colour;
      straight.line = inputs.line;
      append straight.solid to pieces;
    }
    for each i in range(0, inputs.bendCount) {
      module Geometry.Pipes.PipePiece elbow;
      elbow.route = inputs.route;
      elbow.piece = "bend";
      elbow.index = i;
      elbow.outsideDiameter = inputs.outsideDiameter;
      elbow.wall = inputs.wall;
      elbow.radius = inputs.radius;
      elbow.standard = inputs.standard;
      elbow.size = inputs.size;
      elbow.material = inputs.material; elbow.colour = inputs.colour;
      elbow.line = inputs.line;
      append elbow.solid to pieces;
    }
  }
}
