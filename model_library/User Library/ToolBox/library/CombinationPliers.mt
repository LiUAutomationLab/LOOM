MT CombinationPliers {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "180 mm combination pliers, closed, lying along X with the pivot at the origin and the jaws towards +X: two identical halves that cross at a lap joint, a rivet through the pivot, and a dipped grip on each handle. One half is a serrated jaw (sketch), a pivot disc and a bowed handle (Sweep along a rounded path), halved in thickness around the pivot; the other is the same half turned over. Five bodies. The lowest points (rivet head and grips) are 1 mm below z = 0."; }
  methodSignature {
    value String gripMaterial source configuration.gripMaterial;
    output Solid halfA source algorithm.halfATagged.solid;
    output Solid halfB source algorithm.halfB.solid;
    output Solid rivet source algorithm.rivetTagged.solid;
    output Solid gripA source algorithm.gripATagged.solid;
    output Solid gripB source algorithm.gripB.solid;
  }
  configuration {
    parameter String gripMaterial default "TPU 95A #1d4f9c";
  }
  algorithm {
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";

    // jaw: flat gripping face on y = 0 with a row of teeth, tapering to the nose
    module Geometry.Sketches.Sketch jawOutline;
    jawOutline.plane = ground.plane;
    jawOutline.entities = [
      "point p0 0mm 0mm",
      "point p1 19mm 0mm",
      "point p2 21mm 0mm",
      "point p3 22.5mm 0.9mm",
      "point p4 24mm 0mm",
      "point p5 25.5mm 0.9mm",
      "point p6 27mm 0mm",
      "point p7 28.5mm 0.9mm",
      "point p8 30mm 0mm",
      "point p9 31.5mm 0.9mm",
      "point p10 33mm 0mm",
      "point p11 34.5mm 0.9mm",
      "point p12 36mm 0mm",
      "point p13 37.5mm 0.9mm",
      "point p14 39mm 0mm",
      "point p15 40.5mm 0.9mm",
      "point p16 42mm 0mm",
      "point p17 43.5mm 0.9mm",
      "point p18 45mm 0mm",
      "point p19 46.5mm 0.9mm",
      "point p20 48mm 0mm",
      "point p21 50mm 0.8mm",
      "point p22 50mm 4.5mm",
      "point p23 32mm 10mm",
      "point p24 10mm 13.8mm",
      "point p25 0mm 13mm",
      "line l0 p0 p1",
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
      "line l12 p12 p13",
      "line l13 p13 p14",
      "line l14 p14 p15",
      "line l15 p15 p16",
      "line l16 p16 p17",
      "line l17 p17 p18",
      "line l18 p18 p19",
      "line l19 p19 p20",
      "line l20 p20 p21",
      "line l21 p21 p22",
      "line l22 p22 p23",
      "line l23 p23 p24",
      "line l24 p24 p25",
      "line l25 p25 p0"
    ];
    module Geometry.Solids.ExtrudeClosedProfile jaw;
    jaw.profile = jawOutline.profile;
    jaw.plane = jawOutline.plane;
    jaw.distance = 10 mm;

    module Geometry.Operations.FilletEdges jawEased;
    jawEased.solid = jaw.solid;
    jawEased.radius = 0.8 mm;
    jawEased.selector = "top,bottom";

    // pivot disc
    module Geometry.Points.PointXYZ pivotLow;
    pivotLow.x = 0 mm;
    pivotLow.y = 0 mm;
    pivotLow.z = 0 mm;
    module Geometry.Points.PointXYZ pivotHigh;
    pivotHigh.x = 0 mm;
    pivotHigh.y = 0 mm;
    pivotHigh.z = 10 mm;
    module Geometry.Curves.TwoPointLine pivotAxis;
    pivotAxis.startPoint = pivotLow.point;
    pivotAxis.endPoint = pivotHigh.point;
    module Geometry.Solids.Cylinder disc;
    disc.axis = pivotAxis.line;
    disc.radius = 13 mm;

    // handle: a rounded bar swept along a bowed path on the other side of the centre line
    module Geometry.Points.PointXYZ h0;
    h0.x = 0 mm;
    h0.y = -6 mm;
    h0.z = 5 mm;
    module Geometry.Points.PointXYZ h1;
    h1.x = -30 mm;
    h1.y = -18 mm;
    h1.z = 5 mm;
    module Geometry.Points.PointXYZ hGrip;
    hGrip.x = -52.5 mm;
    hGrip.y = -20 mm;
    hGrip.z = 5 mm;
    module Geometry.Points.PointXYZ h2;
    h2.x = -75 mm;
    h2.y = -22 mm;
    h2.z = 5 mm;
    module Geometry.Points.PointXYZ h3;
    h3.x = -130 mm;
    h3.y = -15 mm;
    h3.z = 5 mm;
    module Geometry.Points.PointXYZ hEnd;
    hEnd.x = -132.976 mm;
    hEnd.y = -14.6212 mm;
    hEnd.z = 5 mm;
    module Geometry.Curves.RoundedPolyline handlePath;
    handlePath.points = [h0.point, h1.point, h2.point, h3.point];
    handlePath.radius = 60 mm;
    module Geometry.Profiles.RoundedRectangleProfile handleSection;
    handleSection.centerX = 0 mm; handleSection.centerY = 0 mm; handleSection.centerZ = 0 mm;
    handleSection.ux = 0; handleSection.uy = 1; handleSection.uz = 0;
    handleSection.vx = 0; handleSection.vy = 0; handleSection.vz = 1;
    handleSection.width = 9 mm; handleSection.height = 8 mm; handleSection.cornerRadius = 2.5 mm;
    module Geometry.Solids.Sweep handle;
    handle.profile = handleSection.profile;
    handle.path = handlePath.curve;

    module Geometry.Boolean.BooleanUnion jawDisc;
    jawDisc.target = jawEased.solid;
    jawDisc.tool = disc.solid;
    module Geometry.Boolean.BooleanUnion blank;
    blank.target = jawDisc.solid;
    blank.tool = handle.solid;

    // lap joint: the lower half of the thickness is cleared around the pivot, where the other half passes
    module Geometry.Points.PointXYZ lapLow;
    lapLow.x = 0 mm;
    lapLow.y = 0 mm;
    lapLow.z = -2 mm;
    module Geometry.Points.PointXYZ lapHigh;
    lapHigh.x = 0 mm;
    lapHigh.y = 0 mm;
    lapHigh.z = 5 mm;
    module Geometry.Curves.TwoPointLine lapAxis;
    lapAxis.startPoint = lapLow.point;
    lapAxis.endPoint = lapHigh.point;
    module Geometry.Solids.Cylinder lapTool;
    lapTool.axis = lapAxis.line;
    lapTool.radius = 13.5 mm;
    module Geometry.Boolean.BooleanDifference lapped;
    lapped.target = blank.solid;
    lapped.tool = lapTool.solid;

    // rivet: turned section with a head on each side, and its hole through the half
    module Geometry.Sketches.Sketch rivetSection;
    rivetSection.plane = front.plane;
    rivetSection.entities = [
      "point r1 0mm -1mm",
      "point r2 4.5mm -1mm",
      "point r3 6mm 0mm",
      "point r4 3.5mm 0mm",
      "point r5 3.5mm 10mm",
      "point r6 6mm 10mm",
      "point r7 4.5mm 11mm",
      "point r8 0mm 11mm",
      "line l1 r1 r2",
      "line l2 r2 r3",
      "line l3 r3 r4",
      "line l4 r4 r5",
      "line l5 r5 r6",
      "line l6 r6 r7",
      "line l7 r7 r8",
      "line l8 r8 r1",
      "axis spin r1 r8"
    ];
    module Geometry.Solids.RevolveProfile rivetTurned;
    rivetTurned.profile = rivetSection.profile;
    rivetTurned.axis = rivetSection.axis;
    module Geometry.Boolean.BooleanDifference drilled;
    drilled.target = lapped.solid;
    drilled.tool = rivetTurned.solid;

    // grip: a thicker sleeve along the outer part of the handle, closed over its end
    module Geometry.Curves.RoundedPolyline gripPath;
    gripPath.points = [hGrip.point, h2.point, h3.point, hEnd.point];
    gripPath.radius = 60 mm;
    module Geometry.Profiles.RoundedRectangleProfile gripSection;
    gripSection.centerX = 0 mm; gripSection.centerY = 0 mm; gripSection.centerZ = 0 mm;
    gripSection.ux = 0; gripSection.uy = 1; gripSection.uz = 0;
    gripSection.vx = 0; gripSection.vy = 0; gripSection.vz = 1;
    gripSection.width = 14 mm; gripSection.height = 12 mm; gripSection.cornerRadius = 4 mm;
    module Geometry.Solids.Sweep gripBlank;
    gripBlank.profile = gripSection.profile;
    gripBlank.path = gripPath.curve;
    module Geometry.Boolean.BooleanDifference gripSleeve;
    gripSleeve.target = gripBlank.solid;
    gripSleeve.tool = handle.solid;

    module Geometry.Operations.AssignMaterial halfATagged;
    halfATagged.solid = drilled.solid;
    halfATagged.material = "Steel 1045 #4a4d52";
    module Geometry.Operations.AssignMaterial rivetTagged;
    rivetTagged.solid = rivetTurned.solid;
    rivetTagged.material = "Steel 4140 #c9cdd2";
    module Geometry.Operations.AssignMaterial gripATagged;
    gripATagged.solid = gripSleeve.solid;
    gripATagged.material = inputs.gripMaterial;

    // the other half is the same part turned over about the centre line of the tool
    module Geometry.Points.PointXYZ turnA;
    turnA.x = 0 mm;
    turnA.y = 0 mm;
    turnA.z = 5 mm;
    module Geometry.Points.PointXYZ turnB;
    turnB.x = 100 mm;
    turnB.y = 0 mm;
    turnB.z = 5 mm;
    module Geometry.Curves.TwoPointLine turnAxis;
    turnAxis.startPoint = turnA.point;
    turnAxis.endPoint = turnB.point;
    module Geometry.Operations.RotateSolid halfB;
    halfB.solid = halfATagged.solid;
    halfB.axis = turnAxis.line;
    halfB.angle = 180 deg;
    module Geometry.Operations.RotateSolid gripB;
    gripB.solid = gripATagged.solid;
    gripB.axis = turnAxis.line;
    gripB.angle = 180 deg;
  }
}
