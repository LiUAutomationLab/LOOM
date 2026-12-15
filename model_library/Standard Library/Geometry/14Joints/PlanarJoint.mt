MT PlanarJoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Planar joint: puts a part's frame (fromPoint and its axis) onto a plane of the parent (toPoint and the plane normal toNx, toNy, toNz), then lets the part slide over the plane by offsetX along the plane's x direction (the world X made square to the normal; the world Y for a normal along X) and offsetY along its y direction, and turn about the normal by angle. Each stays within its limits. A puck on a table, a sliding plate. Picking instead of typing: fromEntity face or edge snaps the part frame onto what fromPoint was picked on (a flat face gives the point on it and its outward normal, a round face or circular edge its axis and a circle its centre, a straight edge its direction); toEntity does the same for toPoint on parent. relation coincident (the default) puts origin on origin; parallel only turns the part so the axes are parallel; perpendicular turns its axis square to the parent axis; pointOnPlane brings the part origin onto the parent plane only (it keeps its place in the plane); pointOnLine onto the parent axis line only; lineOnPlane lays the part axis in the parent plane (turned square to its normal and brought onto it). flip turns the parent axis round (faces put against each other). axisEnds picks (new inserts): when both picks are round (a round face, a hole, a circular rim) the clicks choose the way round instead of flip: the end of the part nearest its click goes in first, into the opening of the parent nearest its click; flat faces still follow flip. A part of several bodies (a welded frame with its weld beads, a wheel with its tyre, each body with its own material) is given as solids instead of solid: one joint moves them all, and solids gives them back placed."; useWhen "Use it to let a part slide freely over a flat surface, unlike a Slider joint which moves along a single axis."; }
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
    parameter Length offsetX default 0 m;
    parameter Length offsetY default 0 m;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
    parameter Length offsetXMin default -1000 m;
    parameter Length offsetXMax default 1000 m;
    parameter Length offsetYMin default -1000 m;
    parameter Length offsetYMax default 1000 m;
    parameter Angle angleMin domain [-360 deg,360 deg] default -360 deg;
    parameter Angle angleMax domain [-360 deg,360 deg] default 360 deg;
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
    operation planarJoint;
  }
}
