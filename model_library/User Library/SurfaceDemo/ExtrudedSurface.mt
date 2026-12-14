MT ExtrudedSurface {
  descriptor { usage Template; }
  naturalLanguage { summary "How to extrude a surface (the CATIA GSD Extrude): an OPEN sketch (a wavy spline, no closed loop) on the XZ plane is swept 200 mm along Y by Surface > Create > Extrude surface. The result is a zero-thickness surface. Thicken surface then turns it into a 2 mm solid panel; delete that step if you only want the surface."; }
  methodSignature {
    output Solid panel source algorithm.thicken_1.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Sketches.Sketch sketch_1;
    sketch_1.plane = plane_xz.plane;
    sketch_1.entities = [
      "point p1 0mm 0mm",
      "point p2 40mm 20mm",
      "point p3 80mm 0mm",
      "point p4 120mm -20mm",
      "point p5 160mm 0mm",
      "spline wave p1 p2 p3 p4 p5"
    ];
    module Geometry.Surfaces.ExtrudeSurface extrude_surface1;
    extrude_surface1.curve = sketch_1.path;
    extrude_surface1.dx = 0;
    extrude_surface1.dy = 1;
    extrude_surface1.dz = 0;
    extrude_surface1.length = 200 mm;
    module Geometry.Surfaces.ThickenSurface thicken_1;
    thicken_1.surface = extrude_surface1.surface;
    thicken_1.thickness = 2 mm;
    thicken_1.side = "normal";
  }
}
