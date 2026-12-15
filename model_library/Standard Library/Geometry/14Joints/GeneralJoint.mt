MT GeneralJoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "General joint: you choose which of the six ways a part is free. The part frame goes onto the parent frame (its axis is Z), then the part turns by angleX, angleY and angleZ and slides by offsetX, offsetY and offsetZ. A way that is not ticked is locked. A ball that also slides in a tube is turnX, turnY, turnZ and freeZ."; useWhen "Use it when no other joint is free in the right ways: a ball that slides, a gimbal, a part that slides and tilts."; }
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
    parameter Boolean freeX default false;
    parameter Boolean freeY default false;
    parameter Boolean freeZ default false;
    parameter Boolean turnX default false;
    parameter Boolean turnY default false;
    parameter Boolean turnZ default true;
    parameter Length offsetX default 0 m;
    parameter Length offsetY default 0 m;
    parameter Length offsetZ default 0 m;
    parameter Angle angleX domain [-360 deg,360 deg] default 0 deg;
    parameter Angle angleY domain [-360 deg,360 deg] default 0 deg;
    parameter Angle angleZ domain [-360 deg,360 deg] default 0 deg;
    parameter Length slideMax default 0 m;
    parameter Angle turnMax domain [0 deg,360 deg] default 0 deg;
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
    operation generalJoint;
  }
}
