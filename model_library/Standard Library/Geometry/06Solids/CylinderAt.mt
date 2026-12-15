MT CylinderAt {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A cylinder without drawing an axis line: from the base centre along X, Y or Z (direction), along a vector (direction vector, dx, dy, dz) or standing on a face out along its normal (direction face, at the pick on solid), height long (negative: the other way). Radius, or diameter above zero. edgeAt (two picks on straight edges of the face) and edgeDistances (two lengths) put its centre on the face picked by at that far in from each edge. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step."; useWhen "Create a cylinder from a base point and direction without drawing an axis line, unlike CylindersAlongLines which requires lines."; }
  outputs {
    value Point base source parameters.base optional;
    value String direction source parameters.direction;
    value Real dx source parameters.dx;
    value Real dy source parameters.dy;
    value Real dz source parameters.dz;
    value Length height source parameters.height;
    value Length radius source parameters.radius;
    value Length diameter source parameters.diameter;
    value Solid solid source parameters.solid optional;
    value List<Point> at source parameters.at;
    value List<Point> edgeAt source parameters.edgeAt;
    value List<Length> edgeDistances source parameters.edgeDistances;
    value String operation source parameters.operation;
    value List<Solid> targets source parameters.targets;
    output Solid solid;
  }
  parameters {
    parameter Point base optional;
    parameter String direction domain ["Z", "X", "Y", "vector", "face"] default "Z";
    parameter Real dx default 0; parameter Real dy default 0; parameter Real dz default 1;
    parameter Length height domain [-100 m,100 m] default 20 mm;
    parameter Length radius domain [0.000001 m,10 m] default 5 mm;
    parameter Length diameter domain [0 m,20 m] default 0 m;
    parameter Solid solid optional;
    parameter List<Point> at default [];
    parameter List<Point> edgeAt default [];
    parameter List<Length> edgeDistances default [];
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
  }
  steps {
    operation cylinderAt;
  }
}
