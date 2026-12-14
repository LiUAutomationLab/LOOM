MT IsoFastenerSeries {
  descriptor { version "0.2"; usage Template; }
  naturalLanguage { summary "The same ISO fastener at every point of at, all pointing the way (dx, dy, dz) points, as a list of parts from one module: the fifty screws of a panel are one line in the tree, and each is still a line of the bill of materials. part is screw, bolt, nut or washer (the stack parts are for Fastener stack); size, length, detail and pitch work as in Fastener part. Pair it with Hole series of the same size."; useWhen "Place the same ISO fastener at multiple points in one module, like a row of screws, instead of defining each one individually."; }
  methodSignature {
    values configuration;
    output List<Solid> parts source algorithm.parts;
  }
  configuration {
    parameter List<Point> at required;
    parameter String part domain ["screw", "bolt", "nut", "washer"] default "screw";
    parameter String size domain ["M3", "M4", "M5", "M6", "M8", "M10", "M12", "M16", "M20", "1/4", "5/16", "3/8", "7/16", "1/2", "5/8", "3/4"] default "M6";
    parameter Length length domain [0 m,1 m] default 0.02 m;
    parameter Length dx domain [-1 m,1 m] default 0 m;
    parameter Length dy domain [-1 m,1 m] default 0 m;
    parameter Length dz domain [-1 m,1 m] default -0.01 m;
    parameter String material default "Steel";
    parameter String colour default "";
    parameter String detail domain ["cosmetic", "modeled"] default "cosmetic";
    parameter String pitch default "coarse";
  }
  algorithm {
    let List<Solid> parts = [];
    for each spot in inputs.at {
      module Geometry.Points.PointOffset tip;
      tip.referencePoint = spot;
      tip.dx = inputs.dx;
      tip.dy = inputs.dy;
      tip.dz = inputs.dz;
      module Geometry.Curves.TwoPointLine direction;
      direction.startPoint = spot; direction.endPoint = tip.point;
      module Geometry.Hardware.FastenerPart item;
      item.part = inputs.part;
      item.size = inputs.size;
      item.length = inputs.length;
      item.axis = direction.line;
      item.material = inputs.material; item.colour = inputs.colour;
      item.detail = inputs.detail; item.pitch = inputs.pitch;
      append item.solid to parts;
    }
  }
}
