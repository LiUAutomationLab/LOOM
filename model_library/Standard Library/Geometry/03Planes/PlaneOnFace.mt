MT PlaneOnFace {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A reference plane through a point with a normal typed as numbers (x, y, z and nx, ny, nz). To put a plane on a face of a solid without working out numbers, use Plane from face (solid and a picked point), which follows the face when the part changes. Sketch axes: u is level, the world Z axis crossed with the normal (+X when the normal is straight up or down), v = normal x u. The direction can also come from geometry: directionFrom plane normal (the normal of plane) or line or edge (axis, or a click on a straight edge or a round face: axisAt on axisSolid); reverse turns it the other way."; useWhen "Use it to define a plane by a specific point and a normal vector with numeric components."; }
  methodSignature {
    values configuration;
    output Plane plane;
  }
  configuration {
    parameter Length x default 0 m;
    parameter Length y default 0 m;
    parameter Length z default 0 m;
    parameter Real nx default 0;
    parameter Real ny default 0;
    parameter Real nz default 1;
    parameter String directionFrom domain ["xyz", "plane normal", "line or edge"] default "xyz";
    parameter Plane plane optional;
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
    parameter Boolean reverse default false;
  }
  algorithm {
    operation planeOnFace;
  }
}
