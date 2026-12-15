MT PlaceSolid {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Places a part built at the origin into a larger layout: turns it by `angle` about the vertical axis through the origin, then moves it by (dx, dy, dz). One operation per solid, so a whole assembly can be placed cheaply (see PlaceSolids). Material is kept. axis, when given, is the line to turn about instead of the vertical axis through the origin (right hand about the line's direction), so a part turns about any hinge line before it moves. axisAt (a click on axisSolid, or on the solid itself when axisSolid is not given) takes the axis from what you click instead of an axis line: a round face (its axis), a circular edge (through its centre, square to it) or a straight edge (along it). With nothing clicked and no axis it turns about the vertical axis through the origin. onSketch and copy put the part on a copy of a sketch block instead (Make parts from the layout): its origin on the copy's base point, its x along the copy, its ground on the sketch; it follows the sketch, and angle, dx, dy and dz are then read on the copy."; useWhen "Use it to position a single part built at the origin by rotating it about the vertical axis and moving it."; }
  outputs {
    value Solid solid source parameters.solid;
    value Angle angle source parameters.angle;
    value Length dx source parameters.dx;
    value Length dy source parameters.dy;
    value Length dz source parameters.dz;
    value Line axis source parameters.axis optional;
    value Solid axisSolid source parameters.axisSolid optional;
    value List<Point> axisAt source parameters.axisAt;
    value String space source parameters.space;
    value Boolean moveGrounded source parameters.moveGrounded;
    value Plane onSketch source parameters.onSketch optional;
    value String copy source parameters.copy;
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
    parameter Length dx default 0 m; parameter Length dy default 0 m; parameter Length dz default 0 m;
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
    parameter String space domain ["world", "local"] default "world";
    parameter Boolean moveGrounded default true;
    parameter Plane onSketch optional;
    parameter String copy default "";
  }
  steps {
    operation placeSolid;
  }
}
