// expected volume: 45994.1 mm3
MT BlockPlate {
  descriptor { version "0.1"; usage Template; }
  about { summary "A 100 x 60 x 8 mm plate that hangs on two screws: the same keyhole twice, the second turned a quarter, written once as a sketch block and put in with two insert lines."; }
  outputs {
    output Solid solid source steps.plate.solid;
  }
  parameters { }
  steps {
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch outline;
    outline.plane = top.plane;
    outline.entities = [
      "block keyhole = point a -2mm 15mm; point b 2mm 15mm; point c -2mm 4.5mm; point d 2mm 4.5mm; point m 0mm 15mm; line left c a; line right b d; arc round m b a; arc head O c d; vertical left; vertical right; horizontal c d; dim dy O m long; dim dx O m 0mm; dim radius round neck; dim radius head wide",
      "rectangle r O 100mm 60mm",
      "insert k1 keyhole 25mm 30mm fixed",
      "insert k2 keyhole 75mm 30mm turn 90 fixed"
    ];
    outline.sizes = [long = 15 mm, neck = 2 mm, wide = 5 mm];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = outline.profile;
    plate.plane = outline.plane;
    plate.distance = 8 mm;
  }
}
