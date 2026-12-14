// expected volume: 168000 mm3
// A tapering duct block: a 60 x 60 mm square at the bottom lofted to a 30 x 30 mm square 80 mm above it. Each section is a sketch on
// its own plane (the top one on an OffsetPlane at the height), and one LoftSketches joins them with straight sides. Not a box with
// its sides cut away: the sections are the design, the loft is one feature, and changing a section changes the whole duct.
// Volume of a frustum = h/3 * (A1 + A2 + sqrt(A1*A2)) = 80/3 * (3600 + 900 + 1800) = 168000 mm3.
MT DuctLoft {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (part-modelling): a tapering duct, two square sections lofted with straight sides."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.duct.solid;
  }
  configuration {
    parameter Length inlet domain [0.01 m,1 m] default 60 mm;
    parameter Length outlet domain [0.01 m,1 m] default 30 mm;
    parameter Length length domain [0.01 m,2 m] default 80 mm;
  }
  algorithm {
    module Geometry.Planes.StandardPlane bottom;
    bottom.orientation = "XY";
    module Geometry.Sketches.Sketch inletSection;
    inletSection.plane = bottom.plane;
    inletSection.entities = ["rectangle s centre O #0 #0"];
    inletSection.dimensions = [inputs.inlet];
    module Geometry.Planes.OffsetPlane outletPlane;
    outletPlane.plane = bottom.plane;
    outletPlane.distance = inputs.length;
    module Geometry.Sketches.Sketch outletSection;
    outletSection.plane = outletPlane.plane;
    outletSection.entities = ["rectangle s centre O #0 #0"];
    outletSection.dimensions = [inputs.outlet];
    module Geometry.Solids.LoftSketches duct;
    duct.profiles = [inletSection.profile, outletSection.profile];
  }
}
