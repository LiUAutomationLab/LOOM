MT SliderJoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Slider (prismatic) joint: puts a part's frame (fromPoint and the axis fromNx, fromNy, fromNz, in the part's own coordinates) onto the parent's frame (toPoint and the axis toNx, toNy, toNz, in the assembly), the axes and the origins coinciding, then lets the part slide along the shared axis by offset. offsetMin and offsetMax are the joint's stops: an offset outside them is an error that names the limit. A drawer, a piston, a telescoping leg. Drive joints gives the offset a slider that stops at the limits. Picking instead of typing: fromEntity face or edge snaps the part frame onto what fromPoint was picked on (a flat face gives the point on it and its outward normal, a round face or circular edge its axis and a circle its centre, a straight edge its direction); toEntity does the same for toPoint on parent. relation coincident (the default) puts origin on origin; parallel only turns the part so the axes are parallel; perpendicular turns its axis square to the parent axis; pointOnPlane brings the part origin onto the parent plane only (it keeps its place in the plane); pointOnLine onto the parent axis line only; lineOnPlane lays the part axis in the parent plane (turned square to its normal and brought onto it). flip turns the parent axis round (faces put against each other). axisEnds picks (new inserts): when both picks are round (a round face, a hole, a circular rim) the clicks choose the way round instead of flip: the end of the part nearest its click goes in first, into the opening of the parent nearest its click; flat faces still follow flip. A part of several bodies (a welded frame with its weld beads, a wheel with its tyre, each body with its own material) is given as solids instead of solid: one joint moves them all, and solids gives them back placed."; useWhen "Use it to constrain a part to slide linearly along an axis, for rotation use RevoluteJoint or for fixed attachment use RigidJoint."; }
  outputs {
    value Solid solid source parameters.solid optional;
    value List<Solid> solids source parameters.solids;
    value List<Solid> parents source parameters.parents;
    value Point fromPoint source parameters.fromPoint;
    value Real fromNx source parameters.fromNx;
    value Real fromNy source parameters.fromNy;
    value Real fromNz source parameters.fromNz;
    value Point toPoint source parameters.toPoint;
    value Real toNx source parameters.toNx;
    value Real toNy source parameters.toNy;
    value Real toNz source parameters.toNz;
    value Solid parent source parameters.parent optional;
    value Point along source parameters.along optional;
    output Solid solid;
    output List<Solid> solids;
  }
  parameters {
    parameter Solid solid required unless solids;
    parameter List<Solid> solids default [];
    parameter List<Solid> parents default [];
    parameter Point fromPoint required;
    parameter Real fromNx default 0; parameter Real fromNy default 0; parameter Real fromNz default 1;
    parameter Point toPoint required;
    parameter Real toNx default 0; parameter Real toNy default 0; parameter Real toNz default 1;
    parameter Length offset default 0 m;
    parameter Length offsetMin default -1000 m;
    parameter Length offsetMax default 1000 m;
    parameter Solid parent optional;
    parameter Point along optional;
    parameter String fromEntity domain ["point", "face", "edge"] default "point";
    parameter String toEntity domain ["point", "face", "edge"] default "point";
    parameter String relation domain ["coincident", "parallel", "perpendicular", "pointOnPlane", "pointOnLine", "lineOnPlane"] default "coincident";
    parameter Boolean flip default false;
    parameter String axisEnds domain ["flip", "picks"] default "flip";
    parameter String toFrame domain ["world", "parent"] default "world";
    parameter String fromFrame domain ["world", "part"] default "world";
  }
  steps {
    operation sliderJoint;
  }
}
