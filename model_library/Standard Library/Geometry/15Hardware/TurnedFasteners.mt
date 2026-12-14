MT TurnedFasteners {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "The same turned fastener (see Turned fastener) at every point of at, all running along dx, dy, dz, as a list of parts from one module: a type of fastener is defined once (its outline in levels and radii) and reused at as many points as the product has. A fastener type with its own designation is a class built on this one; points whose fasteners lean differently are further modules of the same type."; }
  methodSignature {
    values configuration;
    output List<Solid> parts source algorithm.parts;
  }
  configuration {
    parameter List<Point> at required;
    parameter Real dx domain [-1,1] default 0;
    parameter Real dy domain [-1,1] default 0;
    parameter Real dz domain [-1,1] default 1;
    parameter List<Length> levels default [0 mm, 1 mm, 6 mm];
    parameter List<Length> radii default [3 mm, 2 mm, 2 mm];
    parameter Length bore domain [0 m,0.05 m] default 0 mm;
    parameter List<Length> innerLevels default [];
    parameter List<Length> innerRadii default [];
  }
  algorithm {
    let List<Solid> parts = [];
    for each spot in inputs.at {
      module Geometry.Hardware.TurnedFastener item;
      item.at = spot;
      item.dx = inputs.dx;
      item.dy = inputs.dy;
      item.dz = inputs.dz;
      item.levels = inputs.levels;
      item.radii = inputs.radii;
      item.bore = inputs.bore;
      item.innerLevels = inputs.innerLevels;
      item.innerRadii = inputs.innerRadii;
      append item.solid to parts;
    }
  }
}
