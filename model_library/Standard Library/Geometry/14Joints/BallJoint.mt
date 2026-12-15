MT BallJoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Ball (spherical) joint: puts a part's frame (fromPoint and the axis fromNx, fromNy, fromNz, in the part's own coordinates) onto the parent's frame (toPoint and the axis toNx, toNy, toNz), the origins and the axes coinciding, then lets the part turn about the shared origin in any direction: tilt leans its axis off the parent's axis toward heading (an angle about the axis, 0 is the parent plane's x direction), and spin turns it about its own axis. tilt may not exceed coneAngle (the joint's cone), spin stays within spinMin and spinMax; a value outside is an error that names the limit. A trailer hitch, a ball-ended link, a hip or shoulder. Picking instead of typing: fromEntity face or edge snaps the part frame onto what fromPoint was picked on (a flat face gives the point on it and its outward normal, a round face or circular edge its axis and a circle its centre, a straight edge its direction); toEntity does the same for toPoint on parent. relation coincident (the default) puts origin on origin; parallel only turns the part so the axes are parallel; perpendicular turns its axis square to the parent axis; pointOnPlane brings the part origin onto the parent plane only (it keeps its place in the plane); pointOnLine onto the parent axis line only; lineOnPlane lays the part axis in the parent plane (turned square to its normal and brought onto it). flip turns the parent axis round (faces put against each other). axisEnds picks (new inserts): when both picks are round (a round face, a hole, a circular rim) the clicks choose the way round instead of flip: the end of the part nearest its click goes in first, into the opening of the parent nearest its click; flat faces still follow flip. A part of several bodies (a welded frame with its weld beads, a wheel with its tyre, each body with its own material) is given as solids instead of solid: one joint moves them all, and solids gives them back placed."; useWhen "Use it to let a part rotate freely in all directions around a single point, unlike a hinge that only turns on one axis."; }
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
    parameter Angle tilt domain [0 deg,180 deg] default 0 deg;
    parameter Angle heading domain [-360 deg,360 deg] default 0 deg;
    parameter Angle spin domain [-360 deg,360 deg] default 0 deg;
    parameter Angle coneAngle domain [0 deg,180 deg] default 45 deg;
    parameter Angle spinMin domain [-360 deg,360 deg] default -360 deg;
    parameter Angle spinMax domain [-360 deg,360 deg] default 360 deg;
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
    operation ballJoint;
  }
}
