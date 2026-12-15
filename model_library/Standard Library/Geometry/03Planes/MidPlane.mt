MT MidPlane {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  about { summary "The plane halfway between two flat faces of a solid, for symmetric parts: at holds two points, one on each face (pick them in the 3D view). Between two parallel faces (the two sides of a slab, a rib, a flange) it is parallel to them and its normal is the first face outward normal; between two faces that meet at an angle it is the plane that halves that angle, through the line where they meet. It follows the faces when the part changes. planes, two reference planes, gives the plane halfway between them instead (parallel: halfway across; at an angle: the plane that halves it, through the line where they meet); then solid and at are not needed."; useWhen "Use it to find the plane halfway between two flat faces of a solid for symmetric parts."; }
  outputs {
    value Solid solid source parameters.solid optional;
    value List<Point> at source parameters.at;
    value List<Plane> planes source parameters.planes;
    output Plane plane;
  }
  parameters {
    parameter Solid solid optional;
    parameter List<Point> at default [];
    parameter List<Plane> planes default [];
  }
  steps {
    operation midPlane;
  }
}
