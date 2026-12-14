// expected volume: 42314.1 mm3
MT SlottedPlate {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A 100 x 60 x 8 mm plate with its four corners rounded R10, a 40 mm slot 10 mm wide in the middle and a hexagon hole 13 mm across flats: built from the rectangle, fillet, slot and polygon shorthands."; }
  methodSignature {
    output Solid solid source algorithm.plate.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch outline;
    outline.plane = top.plane;
    outline.entities = [
      "rectangle r O 100mm 60mm",
      "fillet f1 r.p1 10mm",
      "fillet f2 r.p2 10mm",
      "fillet f3 r.p3 10mm",
      "fillet f4 r.p4 10mm",
      "point s1 30mm 30mm",
      "point s2 70mm 30mm",
      "slot slot1 s1 s2 10mm",
      "point h 15mm 30mm",
      "polygon nut h 6 13mm flats"
    ];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = outline.profile;
    plate.plane = outline.plane;
    plate.distance = 8 mm;
  }
}
