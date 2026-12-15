MT MateSolids {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Mates every solid of a list to the same parent frame, as MateSolid does one. A sub-assembly (a wheel, a fork) is built in its own coordinates and its whole parts list is mated to the parent in one step: its frame (fromPoint, from axis) onto the parent's frame (toPoint, to axis), then spun by angle and slid by offset. Picking instead of typing: click a face, hole or edge on one part of the list (fromPoint, fromEntity; the frame is found once, on fromSolid or else on the part of the list nearest the click, and the whole list moves by it) and one on the parent (toPoint, toEntity, parent); flip on puts two flat faces against each other. axisEnds picks (new inserts): when both picks are round (a round face, a hole, a circular rim) the clicks choose the way round instead of flip: the end of the part nearest its click goes in first, into the opening of the parent nearest its click; flat faces still follow flip."; useWhen "Use it to mate a list of solids to the same parent frame, applying the same alignment to each."; }
  outputs {
    value Solid parent source parameters.parent optional;
    value Solid fromSolid source parameters.fromSolid optional;
    output List<Solid> mated;
  }
  parameters {
    parameter List<Solid> solids required;
    parameter Point fromPoint required;
    parameter Real fromNx default 0; parameter Real fromNy default 0; parameter Real fromNz default 1;
    parameter Point toPoint required;
    parameter Real toNx default 0; parameter Real toNy default 0; parameter Real toNz default 1;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
    parameter Length offset default 0 m;
    parameter Solid parent optional;
    parameter String fromEntity domain ["point", "face", "edge"] default "point";
    parameter String toEntity domain ["point", "face", "edge"] default "point";
    parameter String relation domain ["coincident", "parallel", "perpendicular", "pointOnPlane", "pointOnLine", "lineOnPlane"] default "coincident";
    parameter Boolean flip default false;
    parameter String axisEnds domain ["flip", "picks"] default "flip";
    parameter String toFrame domain ["world", "parent"] default "world";
    parameter String fromFrame domain ["world", "part"] default "world";
    parameter Solid fromSolid optional;
  }
  steps {
    operation mateSolids;
  }
}
