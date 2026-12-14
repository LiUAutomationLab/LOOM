MT Torus {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native true torus about a centre point with a directed axis (nx, ny, nz). majorRadius is the ring radius and minorRadius the tube radius, which must be smaller. Use it for tyres, rims, o-rings and bearings. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step. The direction can also come from geometry: directionFrom plane normal (the normal of plane) or line or edge (axis, or a click on a straight edge or a round face: axisAt on axisSolid); reverse turns it the other way."; useWhen "Use it to create a donut-shaped solid with constant major and minor radii around a specific axis."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Point center required;
    parameter Real nx default 0;
    parameter Real ny default 0;
    parameter Real nz default 1;
    parameter String directionFrom domain ["xyz", "plane normal", "line or edge"] default "xyz";
    parameter Plane plane optional;
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
    parameter Boolean reverse default false;
    parameter Length majorRadius domain [0.000002 m,1000 m] default 0.3 m;
    parameter Length minorRadius domain [0.000001 m,1000 m] default 0.02 m;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
  }
  algorithm {
    operation torus;
    arguments { center = inputs.center; normal = [inputs.nx, inputs.ny, inputs.nz]; majorRadius = inputs.majorRadius; minorRadius = inputs.minorRadius; operation = inputs.operation; targets = inputs.targets; directionFrom = inputs.directionFrom; plane = inputs.plane; axis = inputs.axis; axisSolid = inputs.axisSolid; axisAt = inputs.axisAt; reverse = inputs.reverse; }
  }
}
