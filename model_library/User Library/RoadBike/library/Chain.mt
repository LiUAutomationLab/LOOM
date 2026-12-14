MT Chain {
  // A part of the RoadBike: drawn with the rear axle on the origin, x forward, z up, the chain on its chainline.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A 1/2 in road chain as one 5 mm wide band: its outline sketched round the chainring and the cog (two arcs joined by two tangent lines), offset 8 mm inward for its inside, and extruded on the chainline."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.chain.solid;
  }

  configuration {
    parameter Length chainstay domain [0.38 m,0.46 m] default 0.41 m;
    parameter Length bbDrop domain [0 m,0.1 m] default 0.07 m;
    parameter Integer ring domain [30,56] default 50;
    parameter Integer cog domain [11,28] default 19;
    parameter Length chainline domain [0.04 m,0.05 m] default 0.0442 m;
  }

  algorithm {
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Sketches.Sketch loop;
    loop.plane = front.plane;
    loop.entities = [
      "point c 410mm -70mm", "dim dx O c #0", "dim dy O c #1",
      "point ft 400mm 35mm", "point fb 400mm -175mm", "point rt -5mm 42mm", "point rb -5mm -42mm",
      "arc ring c fb ft", "arc cog O rt rb",
      "line upper ft rt", "line lower rb fb",
      "tangent upper ring", "tangent upper cog", "tangent lower ring", "tangent lower cog",
      "dim radius ring #2", "dim radius cog #3",
      "offset inside -8mm ring upper cog lower"
    ];
    loop.dimensions = [inputs.chainstay, 0 m - inputs.bbDrop, inputs.ring * 0.00202 m + 0.004 m, inputs.cog * 0.00202 m + 0.004 m];
    module Geometry.Solids.ExtrudeClosedProfile band;
    band.profile = loop.profile; band.plane = front.plane;
    band.startOffset = 0 m - inputs.chainline - 0.0025 m; band.distance = 0.005 m;
    module Geometry.Operations.AssignMaterial chain;
    chain.solid = band.solid; chain.material = "Steel";
  }
}
