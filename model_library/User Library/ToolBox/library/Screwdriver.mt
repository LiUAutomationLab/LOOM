MT Screwdriver {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A flat-blade screwdriver lying along +X on the plane z = 0: a turned handle with a domed butt, a belly, a waist and a collar (Revolve of a spline section), six finger flutes (cut with one fluted sleeve drawn as arcs), and a round steel shaft ground to a flat blade (Cylinder intersected with a wedge). Two bodies: handle and shaft."; }
  methodSignature {
    values configuration;
    output Solid handle source algorithm.handleTagged.solid;
    output Solid shaft source algorithm.shaftTagged.solid;
  }
  configuration {
    parameter Length shaftLength domain [60 mm,300 mm] default 140 mm;
    parameter String handleMaterial default "Cellulose Acetate #e0901a";
  }
  algorithm {
    // the axis of the tool is the line y = 0, z = 16.5 mm; sections are drawn on the level plane through it
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    module Geometry.Planes.OffsetPlane axisPlane;
    axisPlane.plane = ground.plane;
    axisPlane.distance = 16.5 mm;
    module Geometry.Planes.StandardPlane side;
    side.orientation = "YZ";
    module Geometry.Planes.OffsetPlane buttPlane;
    buttPlane.plane = side.plane;
    buttPlane.distance = -5 mm;

    // handle: half section turned about the axis
    module Geometry.Sketches.Sketch handleSection;
    handleSection.plane = axisPlane.plane;
    handleSection.entities = [
      "point a0 0mm 0mm",
      "point a1 0.8mm 5mm",
      "point a2 3mm 9.5mm",
      "point a3 8mm 13.5mm",
      "point a4 16mm 15.8mm",
      "point a5 28mm 16.45mm",
      "point a6 40mm 15.5mm",
      "point a7 54mm 13mm",
      "point a8 66mm 11mm",
      "point a9 76mm 11.3mm",
      "point a10 85mm 13.5mm",
      "point a11 92mm 14.5mm",
      "point b1 97mm 14.5mm",
      "point b2 102mm 9.5mm",
      "point b3 102mm 0mm",
      "spline grip a0 a1 a2 a3 a4 a5 a6 a7 a8 a9 a10 a11",
      "line collar a11 b1",
      "line nose b1 b2",
      "line front b2 b3",
      "line centre b3 a0",
      "axis spin a0 b3"
    ];
    module Geometry.Solids.RevolveProfile handleTurned;
    handleTurned.profile = handleSection.profile;
    handleTurned.axis = handleSection.axis;

    // flutes: a sleeve whose bore is a circle with six scallops, slid over the handle and cut away
    module Geometry.Sketches.Sketch fluteOutline;
    fluteOutline.plane = buttPlane.plane;
    fluteOutline.entities = [
      "point c 0mm 16.5mm",
      "circle rim c 30mm",
      "point s0 18.5mm 16.5mm",
      "point a0 16.851mm 11.78mm",
      "point b0 16.851mm 21.22mm",
      "point s1 9.25mm 32.521mm",
      "point a1 12.514mm 28.734mm",
      "point b1 4.338mm 33.454mm",
      "point s2 -9.25mm 32.521mm",
      "point a2 -4.338mm 33.454mm",
      "point b2 -12.514mm 28.734mm",
      "point s3 -18.5mm 16.5mm",
      "point a3 -16.851mm 21.22mm",
      "point b3 -16.851mm 11.78mm",
      "point s4 -9.25mm 0.479mm",
      "point a4 -12.514mm 4.266mm",
      "point b4 -4.338mm -0.454mm",
      "point s5 9.25mm 0.479mm",
      "point a5 4.338mm -0.454mm",
      "point b5 12.514mm 4.266mm",
      "arc f0 s0 a0 b0 cw",
      "arc g0 c b0 a1",
      "arc f1 s1 a1 b1 cw",
      "arc g1 c b1 a2",
      "arc f2 s2 a2 b2 cw",
      "arc g2 c b2 a3",
      "arc f3 s3 a3 b3 cw",
      "arc g3 c b3 a4",
      "arc f4 s4 a4 b4 cw",
      "arc g4 c b4 a5",
      "arc f5 s5 a5 b5 cw",
      "arc g5 c b5 a0"
    ];
    module Geometry.Solids.ExtrudeClosedProfile fluteSleeve;
    fluteSleeve.profile = fluteOutline.profile;
    fluteSleeve.plane = fluteOutline.plane;
    fluteSleeve.distance = 77 mm;
    module Geometry.Boolean.BooleanDifference handleFluted;
    handleFluted.target = handleTurned.solid;
    handleFluted.tool = fluteSleeve.solid;

    // shaft: a rod from inside the handle, its last 24 mm ground flat by a wedge
    module Geometry.Points.PointXYZ rodStart;
    rodStart.x = 70 mm; rodStart.y = 0 mm; rodStart.z = 16.5 mm;
    module Geometry.Points.PointXYZ rodEnd;
    rodEnd.x = 102 mm + inputs.shaftLength; rodEnd.y = 0 mm; rodEnd.z = 16.5 mm;
    module Geometry.Curves.TwoPointLine rodAxis;
    rodAxis.startPoint = rodStart.point;
    rodAxis.endPoint = rodEnd.point;
    module Geometry.Solids.Cylinder rod;
    rod.axis = rodAxis.line;
    rod.radius = 3.25 mm;
    module Geometry.Sketches.Sketch bladeOutline;
    bladeOutline.plane = axisPlane.plane;
    bladeOutline.entities = [
      "point p1 60mm -5mm",
      "point p2 218mm -5mm",
      "point p3 242mm -0.5mm",
      "point p4 242mm 0.5mm",
      "point p5 218mm 5mm",
      "point p6 60mm 5mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p5",
      "line l5 p5 p6",
      "line l6 p6 p1",
      "dim dx O p3 #0",
      "dim dx O p4 #0",
      "dim dx O p2 #1",
      "dim dx O p5 #1"
    ];
    bladeOutline.dimensions = [102 mm + inputs.shaftLength, 78 mm + inputs.shaftLength];
    module Geometry.Solids.ExtrudeSymmetric bladeWedge;
    bladeWedge.profile = bladeOutline.profile;
    bladeWedge.plane = bladeOutline.plane;
    bladeWedge.distance = 12 mm;
    module Geometry.Boolean.BooleanIntersection rodGround;
    rodGround.target = rod.solid;
    rodGround.tool = bladeWedge.solid;

    // the handle is bored for the shaft, so the two bodies touch and do not overlap
    module Geometry.Boolean.BooleanDifference handleBored;
    handleBored.target = handleFluted.solid;
    handleBored.tool = rod.solid;
    module Geometry.Operations.AssignMaterial handleTagged;
    handleTagged.solid = handleBored.solid;
    handleTagged.material = inputs.handleMaterial;
    module Geometry.Operations.AssignMaterial shaftTagged;
    shaftTagged.solid = rodGround.solid;
    shaftTagged.material = "Stainless Steel";
  }
}
