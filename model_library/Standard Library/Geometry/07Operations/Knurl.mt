MT Knurl {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Knurling on a round face, as in other CAD programs: V grooves cut into the cylindrical face nearest at, pitch apart round the circumference and depth deep, over the whole length of the face. style straight cuts them along the axis; diamond cuts two helical sets of opposite hand, angle to the axis, that cross into diamonds. A diamond knurl is heavy (thousands of faces): give it a pitch that suits the part."; useWhen "Use it for a grip on a knob, a thumb screw, a handle or a tool shank."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter String style domain ["straight", "diamond"] default "diamond";
    parameter Length pitch domain [0.0001 m,0.05 m] default 1 mm;
    parameter Length depth domain [0.00001 m,0.01 m] default 0.4 mm;
    parameter Angle angle domain [5 deg,60 deg] default 30 deg;
  }
  algorithm {
    operation knurl;
  }
}
