MT ExtrudeSurface {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  about { summary "A surface made by sweeping a spline along a straight direction: the spline passes through points (a wing section, a duct profile), and the surface is that curve moved length along (dx, dy, dz). The direction need not be of unit length. Use it for a skin or panel of constant section, then thicken it with ThickenSurface; the thickness becomes a parameter. Give curve instead of points to sweep any curve (a sketch path, a section line, a polyline). extent symmetric sweeps length in all, half each way; two sides sweeps length one way and length2 the other; startOffset moves the start along the direction first. directionFrom picks where the direction comes from: xyz (dx, dy, dz), plane normal (square to plane: a sketch's plane or a datum plane; with no plane, square to the plane the curve lies in) or line or edge (along axis, or a click on a straight edge or round face: axisAt on axisSolid). flip turns it the other way."; useWhen "Use it to create a surface by moving a spline along a straight direction, unlike SweepSurface which follows a curved path."; }
  outputs {
    value List<Point> points source parameters.points;
    value Curve curve source parameters.curve optional;
    value Real dx source parameters.dx;
    value Real dy source parameters.dy;
    value Real dz source parameters.dz;
    value Length length source parameters.length;
    value String extent source parameters.extent;
    value Length length2 source parameters.length2;
    value Length startOffset source parameters.startOffset;
    value String directionFrom source parameters.directionFrom;
    value Plane plane source parameters.plane optional;
    value Line axis source parameters.axis optional;
    value Solid axisSolid source parameters.axisSolid optional;
    value List<Point> axisAt source parameters.axisAt;
    value Boolean flip source parameters.flip;
    output Surface surface;
  }
  parameters {
    parameter List<Point> points default [];
    parameter Curve curve optional;
    parameter Real dx domain [-1000,1000] default 1;
    parameter Real dy domain [-1000,1000] default 0;
    parameter Real dz domain [-1000,1000] default 0;
    parameter Length length domain [0.00001 m,1000 m] default 100 mm;
    parameter String extent domain ["one side", "symmetric", "two sides"] default "one side";
    parameter Length length2 domain [0 m,1000 m] default 0 m;
    parameter Length startOffset domain [-1000 m,1000 m] default 0 m;
    parameter String directionFrom domain ["xyz", "plane normal", "line or edge"] default "xyz";
    parameter Plane plane optional;
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
    parameter Boolean flip default false;
  }
  steps {
    operation extrudeSurface;
  }
}
