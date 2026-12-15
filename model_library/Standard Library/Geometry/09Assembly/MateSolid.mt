MT MateSolid {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Puts a part onto its parent by matching a face, hole or edge on each (against, aligned, on axis): the part moves, the parent stays."; useWhen "Use it to position a part by matching a face, hole, or edge on it to a corresponding feature on a parent part."; }
  outputs {
    value Solid solid source parameters.solid;
    value Point fromPoint source parameters.fromPoint;
    value Real fromNx source parameters.fromNx;
    value Real fromNy source parameters.fromNy;
    value Real fromNz source parameters.fromNz;
    value Point toPoint source parameters.toPoint;
    value Real toNx source parameters.toNx;
    value Real toNy source parameters.toNy;
    value Real toNz source parameters.toNz;
    value Solid parent source parameters.parent optional;
    value Solid fromSolid source parameters.fromSolid optional;
    value List<Solid> solids source parameters.solids;
    output Solid solid;
    output List<Solid> solids;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Solid> solids default [];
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
    operation mateSolid;
  }
}
