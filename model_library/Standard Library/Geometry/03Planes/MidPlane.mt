MT MidPlane {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The plane halfway between two flat faces of a solid, for symmetric parts: at holds two points, one on each face (pick them in the 3D view). Between two parallel faces (the two sides of a slab, a rib, a flange) it is parallel to them and its normal is the first face outward normal; between two faces that meet at an angle it is the plane that halves that angle, through the line where they meet. It follows the faces when the part changes. planes, two reference planes, gives the plane halfway between them instead (parallel: halfway across; at an angle: the plane that halves it, through the line where they meet); then solid and at are not needed."; useWhen "Use it to find the plane halfway between two flat faces of a solid for symmetric parts."; }
  methodSignature {
    value Solid solid source configuration.solid optional;
    value List<Point> at source configuration.at;
    value List<Plane> planes source configuration.planes;
    output Plane plane;
  }
  configuration {
    parameter Solid solid optional;
    parameter List<Point> at default [];
    parameter List<Plane> planes default [];
  }
  algorithm {
    operation midPlane;
  }
}
