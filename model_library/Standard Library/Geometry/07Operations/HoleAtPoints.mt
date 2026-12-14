MT HoleAtPoints {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Drills a plain round hole at each point you click on a face of a solid, straight into the material along that face's normal. at is the picked points (click them in the 3D view; each need not be exact, it snaps to the face nearest it). diameter is the hole's width. depth is how deep; 0 drills right through. For standard sizes, counterbores, countersinks and taps use Hole wizard. edgeAt (clicks on two straight edges of the face) and edgeDistances (two per hole, in the order of at, or two for the first hole only) place each hole exactly those distances in from the two edges, on the face under its click."; useWhen "Use it to drill round holes at specific points on a face, following that face's normal direction."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.holes.solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Length diameter domain [0.0001 m,0.2 m] default 0.006 m;
    parameter Length depth domain [0 m,10 m] default 0 m;
    parameter List<Point> edgeAt default [];
    parameter List<Length> edgeDistances default [];
  }
  algorithm {
    module Geometry.Hardware.IsoHoleSeries holes;
    holes.solid = inputs.solid;
    holes.at = inputs.at;
    holes.diameter = inputs.diameter;
    holes.depth = inputs.depth;
    holes.edgeAt = inputs.edgeAt;
    holes.edgeDistances = inputs.edgeDistances;
  }
}
