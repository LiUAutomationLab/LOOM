MT Coil {
  descriptor { version "0.3"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native helical coil (a spring) wound about an axis line, starting at the axis start point and running along its direction. Radius is to the centre of the wire, pitch is the rise per turn, turns may be fractional, wire is the wire diameter (round) or side (square). Hand is right or left. The wire must be thinner than the coil is wide, and the pitch at least the wire size. drive picks the two inputs that fix the coil: pitch and turns (the default), height and turns (pitch = height / turns) or height and pitch (turns = height / pitch). place says what radius measures to: the wire centre (centre), the inside of the coil or its outside. diameter above zero is used instead of radius (twice it). operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step. axisAt (a click on axisSolid) takes the axis from what you click instead of an axis line: a round face (its axis), a circular edge (through its centre, square to it) or a straight edge (along it). From a round face it winds along the face (a spring round a shaft or in a bore) from the end nearest the click, from a straight edge along the edge, from a circular edge out of the material from the rim's centre. With no axis and no click it stands on the origin along +Z."; useWhen "Use it to create a helical spring wound about an axis line, specifying radius, pitch, and turns."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Line axis optional;
    parameter Length radius domain [0.000001 m,100 m] default 10 mm;
    parameter Length pitch domain [0.000001 m,100 m] default 5 mm;
    parameter Real turns domain [0.1,1000] default 5;
    parameter Length wire domain [0.000001 m,100 m] default 2 mm;
    parameter String section domain ["round", "square"] default "round";
    parameter String hand domain ["right", "left"] default "right";
    parameter String drive domain ["pitch and turns", "height and turns", "height and pitch"] default "pitch and turns";
    parameter Length height domain [0 m,1000 m] default 0 m;
    parameter String place domain ["centre", "inside", "outside"] default "centre";
    parameter Length diameter domain [0 m,200 m] default 0 m;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  algorithm {
    operation coilSolid;
  }
}
