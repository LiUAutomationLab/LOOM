MT MateSolid {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Puts a part onto its parent by matching a face, hole or edge on each (against, aligned, on axis): the part moves, the parent stays."; useWhen "Use it to position a part by matching a face, hole, or edge on it to a corresponding feature on a parent part."; }
  methodSignature {
    value Solid solid source configuration.solid;
    value Point fromPoint source configuration.fromPoint;
    value Real fromNx source configuration.fromNx;
    value Real fromNy source configuration.fromNy;
    value Real fromNz source configuration.fromNz;
    value Point toPoint source configuration.toPoint;
    value Real toNx source configuration.toNx;
    value Real toNy source configuration.toNy;
    value Real toNz source configuration.toNz;
    values configuration;
    value Solid parent source configuration.parent optional;
    value Solid fromSolid source configuration.fromSolid optional;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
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
    parameter Solid fromSolid optional;
  }
  algorithm {
    operation mateSolid;
  }
}
