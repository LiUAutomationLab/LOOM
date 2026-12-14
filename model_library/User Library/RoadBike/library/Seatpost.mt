MT Seatpost {
  // A part of the RoadBike: drawn on its own axis along Z, the origin where it leaves the seat tube.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A 27.2 mm seatpost: a hollow post running insertion deep into the seat tube, and a saddle clamp cradle across its head. The saddle rails sit on top of the cradle, at z = exposed + 24 mm."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.post.solid;
  }

  configuration {
    parameter Length exposed domain [0.08 m,0.3 m] default 0.16 m;
    parameter Length insertion domain [0.08 m,0.2 m] default 0.12 m;
  }

  algorithm {
    module Geometry.Solids.HollowTube tube;
    tube.x1 = 0 m; tube.y1 = 0 m; tube.z1 = 0 m - inputs.insertion;
    tube.x2 = 0 m; tube.y2 = 0 m; tube.z2 = inputs.exposed;
    tube.radius = 0.0136 m; tube.wall = 0.0016 m;

    // clamp cradle: a rounded block across the head, seen from the side, 54 mm wide
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Sketches.Sketch cradleOutline;
    cradleOutline.plane = front.plane;
    cradleOutline.entities = [
      "point c 0mm 172mm", "dim dx O c 0mm", "dim dy O c #0",
      "rectangle cradle centre c 44mm 24mm round 6mm"
    ];
    cradleOutline.dimensions = [inputs.exposed + 0.012 m];
    module Geometry.Solids.ExtrudeClosedProfile cradle;
    cradle.profile = cradleOutline.profile; cradle.plane = front.plane;
    cradle.startOffset = -0.027 m; cradle.distance = 0.054 m;

    module Geometry.Boolean.BooleanUnion assembled;
    assembled.target = tube.solid; assembled.tool = cradle.solid;
    module Geometry.Operations.AssignMaterial post;
    post.solid = assembled.solid; post.material = "Aluminium 6061"; post.colour = "#26272a";
  }
}
