MT Crown {
  // A part of the CokeBottle assembly, drawn at its own origin: the inside of its roof (the face on the liner) is at z = 0, the axis is Z.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A steel crown cap: a revolved cap, its skirt crimped into 21 teeth by a wavy column, hollowed to fit over the lip."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.crown.solid;
  }

  configuration { }

  algorithm {
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    // crown: a revolved cap, its skirt crimped into 21 teeth by the same wavy-column trick, then hollowed over the lip
    module Geometry.Sketches.Sketch crownSection;
    crownSection.plane = front.plane;
    crownSection.entities = [
      "point centre 0mm 0.3mm",
      "point p2 11.2mm 0.3mm",
      "point p3 12.9mm -0.15mm",
      "point p4 13.9mm -1.3mm",
      "point p5 14.2mm -2.9mm",
      "point p6 14.7mm -5.7mm",
      "point bottom 0mm -5.7mm",
      "line roof centre p2",
      "spline shoulder p2 p3 p4 p5 p6",
      "line hem p6 bottom",
      "line centreLine bottom centre",
      "axis spin bottom centre"
    ];
    module Geometry.Solids.RevolveProfile crownTurned;
    crownTurned.profile = crownSection.profile;
    crownTurned.axis = crownSection.axis;
    module Geometry.Sketches.Sketch teethOutline;
    teethOutline.plane = ground.plane;
    teethOutline.entities = [
      "point p1 14.7mm 0mm",
      "point p2 13.3mm 2.005mm",
      "point p3 14.047mm 4.333mm",
      "point p4 12.118mm 5.836mm",
      "point p5 12.146mm 8.281mm",
      "point p6 9.86mm 9.148mm",
      "point p7 9.165mm 11.493mm",
      "point p8 6.725mm 11.648mm",
      "point p9 5.371mm 13.684mm",
      "point p10 2.993mm 13.113mm",
      "point p11 1.099mm 14.659mm",
      "point p12 -1.005mm 13.412mm",
      "point p13 -3.271mm 14.331mm",
      "point p14 -4.914mm 12.52mm",
      "point p15 -7.35mm 12.731mm",
      "point p16 -8.386mm 10.516mm",
      "point p17 -10.776mm 9.999mm",
      "point p18 -11.113mm 7.577mm",
      "point p19 -13.244mm 6.378mm",
      "point p20 -12.852mm 3.964mm",
      "point p21 -14.536mm 2.191mm",
      "point p22 -13.45mm 0mm",
      "point p23 -14.536mm -2.191mm",
      "point p24 -12.852mm -3.964mm",
      "point p25 -13.244mm -6.378mm",
      "point p26 -11.113mm -7.577mm",
      "point p27 -10.776mm -9.999mm",
      "point p28 -8.386mm -10.516mm",
      "point p29 -7.35mm -12.731mm",
      "point p30 -4.914mm -12.52mm",
      "point p31 -3.271mm -14.331mm",
      "point p32 -1.005mm -13.412mm",
      "point p33 1.099mm -14.659mm",
      "point p34 2.993mm -13.113mm",
      "point p35 5.371mm -13.684mm",
      "point p36 6.725mm -11.648mm",
      "point p37 9.165mm -11.493mm",
      "point p38 9.86mm -9.148mm",
      "point p39 12.146mm -8.281mm",
      "point p40 12.118mm -5.836mm",
      "point p41 14.047mm -4.333mm",
      "point p42 13.3mm -2.005mm",
      "spline wave p1 p2 p3 p4 p5 p6 p7 p8 p9 p10 p11 p12 p13 p14 p15 p16 p17 p18 p19 p20 p21 p22 p23 p24 p25 p26 p27 p28 p29 p30 p31 p32 p33 p34 p35 p36 p37 p38 p39 p40 p41 p42 p1"
    ];
    module Geometry.Solids.ExtrudeSymmetric teethColumn;   // both ways from the origin: the crown runs from z = -6 mm to just above 0
    teethColumn.profile = teethOutline.profile;
    teethColumn.plane = teethOutline.plane;
    teethColumn.distance = 30 mm;
    module Geometry.Boolean.BooleanIntersection crownCrimped;
    crownCrimped.target = crownTurned.solid;
    crownCrimped.tool = teethColumn.solid;
    module Geometry.Sketches.Sketch crownBore;
    crownBore.plane = front.plane;
    crownBore.entities = [
      "point a 0mm -6.7mm",
      "point b 13.3mm -6.7mm",
      "point knee 13.3mm -1.3mm",
      "point c 12.4mm 0mm",
      "point d 0mm 0mm",
      "line low a b",
      "line side b knee",
      "line chamfer knee c",
      "line under c d",
      "line centreLine d a",
      "axis spin a d"
    ];
    module Geometry.Solids.RevolveProfile crownBoreTurned;
    crownBoreTurned.profile = crownBore.profile;
    crownBoreTurned.axis = crownBore.axis;
    module Geometry.Boolean.BooleanDifference crownHollow;
    crownHollow.target = crownCrimped.solid;
    crownHollow.tool = crownBoreTurned.solid;
    module Geometry.Operations.AssignMaterial crown;
    crown.solid = crownHollow.solid;
    crown.material = "Steel #c8102e";
  }
}
