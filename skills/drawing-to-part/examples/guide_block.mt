// expected volume: 64041.6 mm3
// Read from a three-view drawing (third-angle: the top view above the front view, the right view to its right), sizes in mm.
// Front view (x across, z up): a T, 70 wide and 15 high at the bottom with a stem 30 wide (x 20 to 50) up to 40, and a groove
// 20 wide and 5 high along the bottom (x 25 to 45). Top view (x across, y depth): 40 deep, with a 12 mm hole (circle, centre lines)
// at x 35, 20 from the front; in the front view the hole shows as hidden (dashed) lines from the top down to the groove.
// Right view: 40 deep and 40 high, the groove and the hole hidden. No datum is marked: origin at the bottom-left corner of the back.
// Check by hand before building: front outline 70*15 + 30*25 - 20*5 = 1700 mm2, times 40 deep = 68000;
// hole pi*6^2*35 = 3958.4 (it runs from the top, z 40, down to the groove, z 5). Volume = 68000 - 3958.4 = 64041.6 mm3.
// The front outline is sketched on XZ (u = x, v = z). A positive XZ extrude goes toward -y, so the block spans y 0 to -40 and the
// hole, sketched on XY (u = x, v = y), sits at v = -0.02. A cut through all goes through the whole part along the plane's normal.
MT GuideBlock {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (drawing-to-part): a T-shaped guide block with a bottom groove and a vertical hole, read from three views."; }
  methodSignature {
    output Solid solid source algorithm.hole.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Sketches.Sketch front_outline;
    front_outline.plane = front.plane;
    front_outline.entities = [
      "point p1 0 0",
      "point p2 0.025 0",
      "point p3 0.025 0.005",
      "point p4 0.045 0.005",
      "point p5 0.045 0",
      "point p6 0.07 0",
      "point p7 0.07 0.015",
      "point p8 0.05 0.015",
      "point p9 0.05 0.04",
      "point p10 0.02 0.04",
      "point p11 0.02 0.015",
      "point p12 0 0.015",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p5",
      "line l5 p5 p6",
      "line l6 p6 p7",
      "line l7 p7 p8",
      "line l8 p8 p9",
      "line l9 p9 p10",
      "line l10 p10 p11",
      "line l11 p11 p12",
      "line l12 p12 p1"
    ];
    module Geometry.Solids.ExtrudeClosedProfile block;
    block.profile = front_outline.profile;
    block.plane = front_outline.plane;
    block.distance = 40 mm;
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch hole_outline;
    hole_outline.plane = top.plane;
    hole_outline.entities = ["point c 0.035 -0.02", "circle h c 0.006"];
    module Geometry.Operations.ExtrudeCutThroughAll hole;
    hole.solid = block.solid;
    hole.profile = hole_outline.profile;
    hole.plane = hole_outline.plane;
  }
}
