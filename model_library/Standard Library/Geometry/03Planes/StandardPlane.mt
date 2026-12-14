MT StandardPlane {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Creates one of the standard reference planes through the origin. Each has a normal (the way a positive extrude or offset goes) and two sketch axes u (sketch x) and v (sketch y): XY (top): normal +Z, u = +X, v = +Y. XZ (front): normal -Y, toward the viewer in the front view, u = +X, v = +Z; so a positive extrude on XZ grows toward -Y and an Offset plane of +20 mm from XZ sits at Y = -20 mm (use reverse on the extrude, or a negative distance, to go toward +Y). YZ (right): normal +X, u = +Y, v = +Z. Every other plane takes its sketch axes from its normal by the same rule: u is level, the world Z axis crossed with the normal (u = +X when the normal is straight up or down), and v = normal x u."; useWhen "Use it to create a reference plane aligned with the global coordinate system at the origin.";
    concepts {
      Geometry.Plane;
    }
  }

  methodSignature {
    value PlaneSelection orientation source configuration.orientation;
    output Plane plane;
  }

  configuration {
    parameter PlaneSelection orientation default "XY";
  }

  algorithm {
    operation standardPlane;
  }

}
