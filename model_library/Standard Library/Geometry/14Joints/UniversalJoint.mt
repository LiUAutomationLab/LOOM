MT UniversalJoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Universal (Cardan) joint: puts a part's frame (fromPoint and the axis fromNx, fromNy, fromNz, in the part's own coordinates) onto the parent's frame (toPoint and the axis toNx, toNy, toNz), the origins and the axes coinciding, then turns the part about two crossed axes through that centre: angle1 about the parent plane's x direction and angle2 about the cross piece's y direction, which turns with it. It cannot spin about its own axis, as a drive shaft's joint. Each angle stays within -limit .. limit; a value outside is an error that names the limit. Picks, parent, relation, flip and toFrame as on the other frame joints. A part of several bodies is given as solids instead of solid."; useWhen "Use it for a drive shaft or steering column joint that bends in two directions but passes on rotation, unlike a ball joint that also spins."; }
  outputs {
    value Solid parent source parameters.parent optional;
    output Solid solid;
    output List<Solid> solids;
  }
  parameters {
    parameter Solid solid required unless solids;
    parameter List<Solid> solids default [];
    parameter Point fromPoint required;
    parameter Real fromNx default 0; parameter Real fromNy default 0; parameter Real fromNz default 1;
    parameter Point toPoint required;
    parameter Real toNx default 0; parameter Real toNy default 0; parameter Real toNz default 1;
    parameter Angle angle1 domain [-180 deg,180 deg] default 0 deg;
    parameter Angle angle2 domain [-180 deg,180 deg] default 0 deg;
    parameter Angle limit domain [0 deg,180 deg] default 45 deg;
    parameter Solid parent optional;
    parameter String fromEntity domain ["point", "face", "edge"] default "point";
    parameter String toEntity domain ["point", "face", "edge"] default "point";
    parameter String relation domain ["coincident", "parallel", "perpendicular", "pointOnPlane", "pointOnLine", "lineOnPlane"] default "coincident";
    parameter Boolean flip default false;
    parameter String axisEnds domain ["flip", "picks"] default "flip";
    parameter String toFrame domain ["world", "parent"] default "world";
    parameter String fromFrame domain ["world", "part"] default "world";
  }
  steps {
    operation universalJoint;
  }
}
