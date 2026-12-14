MT CylindricalJoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Cylindrical joint: puts a part's frame (fromPoint and the axis fromNx, fromNy, fromNz, in the part's own coordinates) onto the parent's frame (toPoint and the axis toNx, toNy, toNz, in the assembly), the axes and the origins coinciding, then lets the part both spin about the shared axis by angle and slide along it by offset, each within its own stops (angleMin..angleMax, offsetMin..offsetMax). A screw cap, a sleeve on a shaft. A value outside its stops is an error that names the limit. Picking instead of typing: fromEntity face or edge snaps the part frame onto what fromPoint was picked on (a flat face gives the point on it and its outward normal, a round face or circular edge its axis and a circle its centre, a straight edge its direction); toEntity does the same for toPoint on parent. relation coincident (the default) puts origin on origin; parallel only turns the part so the axes are parallel; perpendicular turns its axis square to the parent axis; pointOnPlane brings the part origin onto the parent plane only (it keeps its place in the plane); pointOnLine onto the parent axis line only; lineOnPlane lays the part axis in the parent plane (turned square to its normal and brought onto it). flip turns the parent axis round (faces put against each other). axisEnds picks (new inserts): when both picks are round (a round face, a hole, a circular rim) the clicks choose the way round instead of flip: the end of the part nearest its click goes in first, into the opening of the parent nearest its click; flat faces still follow flip. A part of several bodies (a welded frame with its weld beads, a wheel with its tyre, each body with its own material) is given as solids instead of solid: one joint moves them all, and solids gives them back placed."; useWhen "Use it when a part must rotate and slide along a shared axis, unlike a hinge that only rotates."; }
  methodSignature {
    value Solid solid source configuration.solid optional;
    value List<Solid> solids source configuration.solids;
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
    output Solid solid;
    output List<Solid> solids;
  }
  configuration {
    parameter Solid solid required unless solids;
    parameter List<Solid> solids default [];
    parameter Point fromPoint required;
    parameter Real fromNx default 0; parameter Real fromNy default 0; parameter Real fromNz default 1;
    parameter Point toPoint required;
    parameter Real toNx default 0; parameter Real toNy default 0; parameter Real toNz default 1;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
    parameter Angle angleMin domain [-360 deg,360 deg] default -360 deg;
    parameter Angle angleMax domain [-360 deg,360 deg] default 360 deg;
    parameter Length offset default 0 m;
    parameter Length offsetMin default -1000 m;
    parameter Length offsetMax default 1000 m;
    parameter Solid parent optional;
    parameter String fromEntity domain ["point", "face", "edge"] default "point";
    parameter String toEntity domain ["point", "face", "edge"] default "point";
    parameter String relation domain ["coincident", "parallel", "perpendicular", "pointOnPlane", "pointOnLine", "lineOnPlane"] default "coincident";
    parameter Boolean flip default false;
    parameter String axisEnds domain ["flip", "picks"] default "flip";
    parameter String toFrame domain ["world", "parent"] default "world";
  }
  algorithm {
    operation cylindricalJoint;
  }
}
