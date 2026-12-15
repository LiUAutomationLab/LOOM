MT MountingBracket {
  descriptor { version "0.1"; usage Instance; }
  about { summary "A flat mounting bracket built by hand in the Studio: an 80 x 50 mm plate 6 mm thick, with two 6 mm bolt holes for M6 screws (at 40, 10 mm and 60, 30 mm from its corner) and its four corners rounded 5 mm. The step names are the ones the Studio gave while it was drawn."; }
  outputs {
    output Solid extrude_closed_profile1 source steps.fillet_edges1.solid;
  }
  parameters { }
  steps {
    // Plate: an 80 x 50 mm rectangle from the origin, extruded 6 mm up.
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Sketches.Sketch sketch_1;
    sketch_1.plane = plane_xy.plane;
    sketch_1.entities = [
      "point p1 80mm 0mm",
      "point p2 80mm 50mm",
      "point p3 0mm 50mm",
      "line l1 O p1",
      "line l2 p1 p2",
      "line l3 p2 p3",
      "line l4 p3 O",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "dim dx p3 p2 #0",
      "dim dy p1 p2 #1"
    ];
    sketch_1.dimensions = [
      80 mm,
      50 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_closed_profile1;
    extrude_closed_profile1.profile = sketch_1.profile;
    extrude_closed_profile1.plane = sketch_1.plane;
    extrude_closed_profile1.distance = 6 mm;
    // Two 6 mm holes for M6 screws, each at a point on the top face; 10 mm deep, so through the 6 mm plate.
    module Geometry.Points.DirectedPoint pick;
    pick.x = 40 mm;
    pick.y = 10 mm;
    pick.z = 6 mm;
    pick.dx = 0;
    pick.dy = 0;
    pick.dz = 1;
    module Geometry.Hardware.HoleWizard hole_wizard1;
    hole_wizard1.size = "M6";
    hole_wizard1.kind = "simple";
    hole_wizard1.fit = "normal";
    hole_wizard1.point = "flat";
    hole_wizard1.spot = "none";
    hole_wizard1.plated = "no";
    hole_wizard1.slotAngle = 0 deg;
    hole_wizard1.solid = extrude_closed_profile1.solid;
    hole_wizard1.diameter = 6 mm;
    hole_wizard1.depth = 10 mm;
    hole_wizard1.slotLength = 0 mm;
    hole_wizard1.at = pick.point;
    module Geometry.Points.DirectedPoint pick_2;
    pick_2.x = 60 mm;
    pick_2.y = 30 mm;
    pick_2.z = 6 mm;
    pick_2.dx = 0;
    pick_2.dy = 0;
    pick_2.dz = 1;
    module Geometry.Hardware.HoleWizard hole_wizard2;
    hole_wizard2.size = "M6";
    hole_wizard2.kind = "simple";
    hole_wizard2.fit = "normal";
    hole_wizard2.point = "flat";
    hole_wizard2.spot = "none";
    hole_wizard2.plated = "no";
    hole_wizard2.slotAngle = 0 deg;
    hole_wizard2.solid = hole_wizard1.solid;
    hole_wizard2.diameter = 6 mm;
    hole_wizard2.depth = 10 mm;
    hole_wizard2.slotLength = 0 mm;
    hole_wizard2.at = pick_2.point;
    // Round the four upright corners of the plate.
    module Geometry.Operations.FilletEdges fillet_edges1;
    fillet_edges1.solid = hole_wizard2.solid;
    fillet_edges1.radius = 5 mm;
    fillet_edges1.selector = "parallel-z";
  }
}