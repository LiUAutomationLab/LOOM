MT AlignSolid {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Align: move a solid so a face or edge of it (at, a point on it) lines up with a face or edge of another solid (target, targetAt). kind face: flat face to flat face, mode mate puts them face to face (normals opposite, as a part sits on another), align makes them face the same way in one plane, and offset leaves a gap; a round face to a round face makes the axes one (concentric). kind edge: a straight or circular edge onto another, axis on axis. Only the turn and shift needed are made. kind point lines up two points instead: the vertex, the middle of a straight edge, the centre of a circular edge or the centre of a face under each pick (a shift only). flip turns the result the other way round (face to face: mate and align swap; axis on axis: pointing the other way). axes keeps only those world axes of the shift (as xy: the height is left alone). angle turns the body that much about the target face's normal (through its centre) or the target axis once it is lined up."; useWhen "Use it to position a solid so a specific face or edge aligns with a face or edge of another solid."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Solid target required;
    parameter List<Point> targetAt required;
    parameter String kind domain ["face", "edge", "point"] default "face";
    parameter String mode domain ["mate", "align"] default "mate";
    parameter Length offset default 0 m;
    parameter Boolean flip default false;
    parameter String axes default "xyz";
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
  }
  algorithm {
    operation alignSolid;
  }
}
