MT AdjustableWrench {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A 250 mm adjustable wrench lying flat on the plane z = 0, handle along +X from the origin: a forged body (one sketch of lines and splines: tapered handle with a hang hole, head with the fixed jaw turned 20 degrees and a window for the worm), a recessed panel on both faces of the handle (Engrave), a sliding jaw and a worm screw (a core with a square helical thread, Coil). Three bodies."; }
  methodSignature {
    output Solid body source algorithm.bodyTagged.solid;
    output Solid jaw source algorithm.jawTagged.solid;
    output Solid worm source algorithm.wormTagged.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    module Geometry.Planes.OffsetPlane topFace;
    topFace.plane = ground.plane;
    topFace.distance = 12 mm;
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 mm; origin.y = 0 mm; origin.z = 0 mm;
    module Geometry.Planes.PlaneThroughPointNormal underFace;
    underFace.point = origin.point;
    underFace.nx = 0; underFace.ny = 0; underFace.nz = -1;

    // body: outline with the hang hole and the worm window as inner loops, 12 mm thick
    module Geometry.Sketches.Sketch bodyOutline;
    bodyOutline.plane = ground.plane;
    bodyOutline.entities = [
      "point f1 216.187mm 25.965mm",
      "point f2 184.238mm 14.337mm",
      "point f3 197.235mm -21.372mm",
      "point b1 190mm -28.5mm",
      "point b2 176mm -31.5mm",
      "point b3 160mm -26mm",
      "point b4 148mm -18.5mm",
      "point hb 134mm -14.9mm",
      "point eb 13mm -13mm",
      "point ec 13mm 0mm",
      "point et 13mm 13mm",
      "point ht 134mm 14.9mm",
      "point u1 149mm 17mm",
      "point u2 161mm 23.5mm",
      "point u3 171mm 31mm",
      "point u4 184mm 37mm",
      "point u5 199mm 38.6mm",
      "point f0 212.425mm 36.302mm",
      "point w1 180.234mm -24.367mm",
      "point w2 191.51mm -20.263mm",
      "point w3 184.67mm -1.469mm",
      "point w4 173.393mm -5.573mm",
      "line jawFace f1 f2",
      "line slide f2 f3",
      "spline lobe f3 b1 b2 b3 b4 hb",
      "line under hb eb",
      "arc endRound ec eb et cw",
      "line over et ht",
      "spline hump ht u1 u2 u3 u4 u5 f0",
      "line jawTip f0 f1",
      "circle hang ec 5.5mm",
      "line wa w1 w2",
      "line wb w2 w3",
      "line wc w3 w4",
      "line wd w4 w1"
    ];
    module Geometry.Solids.ExtrudeClosedProfile bodyBlank;
    bodyBlank.profile = bodyOutline.profile;
    bodyBlank.plane = bodyOutline.plane;
    bodyBlank.distance = 12 mm;

    // forged look: the rims of both faces are rounded
    module Geometry.Operations.FilletEdges bodyEased;
    bodyEased.solid = bodyBlank.solid;
    bodyEased.radius = 1 mm;
    bodyEased.selector = "top,bottom";

    // recessed panel on both faces of the handle, leaving a raised rim
    module Geometry.Sketches.Sketch panelTop;
    panelTop.plane = topFace.plane;
    panelTop.entities = [
      "point ca 32mm 0mm",
      "point cb 124mm 0mm",
      "point a1 32mm 9mm",
      "point a2 32mm -9mm",
      "point b1 124mm 10.2mm",
      "point b2 124mm -10.2mm",
      "arc endA ca a1 a2",
      "line low a2 b2",
      "arc endB cb b2 b1",
      "line high b1 a1"
    ];
    module Geometry.Operations.Engrave panelledTop;
    panelledTop.solid = bodyEased.solid;
    panelledTop.profile = panelTop.profile;
    panelledTop.plane = panelTop.plane;
    panelledTop.depth = 2.5 mm;
    module Geometry.Sketches.Sketch panelUnder;
    panelUnder.plane = underFace.plane;
    panelUnder.entities = [
      "point ca 32mm 0mm",
      "point cb 124mm 0mm",
      "point a1 32mm 9mm",
      "point a2 32mm -9mm",
      "point b1 124mm 10.2mm",
      "point b2 124mm -10.2mm",
      "arc endA ca a1 a2",
      "line low a2 b2",
      "arc endB cb b2 b1",
      "line high b1 a1"
    ];
    module Geometry.Operations.Engrave panelled;
    panelled.solid = panelledTop.solid;
    panelled.profile = panelUnder.profile;
    panelled.plane = panelUnder.plane;
    panelled.depth = 2.5 mm;

    // sliding jaw: rides on the flat front of the head, below the fixed jaw, with a 0.05 mm sliding clearance
    module Geometry.Sketches.Sketch jawOutline;
    jawOutline.plane = ground.plane;
    jawOutline.entities = [
      "point j1 191.809mm -6.32mm",
      "point j2 223.712mm 5.292mm",
      "point j3 225.422mm 0.594mm",
      "point j4 217.994mm -17.008mm",
      "point j5 206.549mm -26.495mm",
      "point j6 200.018mm -28.872mm",
      "line a j1 j2",
      "line b j2 j3",
      "line c j3 j4",
      "line d j4 j5",
      "line e j5 j6",
      "line f j6 j1"
    ];
    module Geometry.Solids.ExtrudeClosedProfile jawBlank;
    jawBlank.profile = jawOutline.profile;
    jawBlank.plane = jawOutline.plane;
    jawBlank.distance = 12 mm;

    module Geometry.Operations.FilletEdges jawEased;
    jawEased.solid = jawBlank.solid;
    jawEased.radius = 1 mm;
    jawEased.selector = "top,bottom";

    // worm: a core in the window, parallel to the slide, with a square thread wound round it
    module Geometry.Points.PointXYZ wormA;
    wormA.x = 185.7009 mm;
    wormA.y = -21.845 mm;
    wormA.z = 6 mm;
    module Geometry.Points.PointXYZ wormB;
    wormB.x = 179.2025 mm;
    wormB.y = -3.9908 mm;
    wormB.z = 6 mm;
    module Geometry.Curves.TwoPointLine wormAxis;
    wormAxis.startPoint = wormA.point;
    wormAxis.endPoint = wormB.point;
    module Geometry.Solids.Cylinder wormCore;
    wormCore.axis = wormAxis.line;
    wormCore.radius = 4.6 mm;
    module Geometry.Points.PointXYZ threadA;
    threadA.x = 185.2904 mm;
    threadA.y = -20.7174 mm;
    threadA.z = 6 mm;
    module Geometry.Curves.TwoPointLine threadAxis;
    threadAxis.startPoint = threadA.point;
    threadAxis.endPoint = wormB.point;
    module Geometry.Solids.Coil wormThread;
    wormThread.axis = threadAxis.line;
    wormThread.radius = 5 mm;
    wormThread.pitch = 3.2 mm;
    wormThread.turns = 5;
    wormThread.wire = 1.6 mm;
    wormThread.section = "square";
    module Geometry.Boolean.BooleanUnion wormThreaded;
    wormThreaded.target = wormCore.solid;
    wormThreaded.tool = wormThread.solid;

    // the pin the worm turns on: part of the worm, and its hole is cut from the body, so the two touch
    module Geometry.Points.PointXYZ pinA;
    pinA.x = 187.2399 mm;
    pinA.y = -26.0736 mm;
    pinA.z = 6 mm;
    module Geometry.Points.PointXYZ pinB;
    pinB.x = 177.6634 mm;
    pinB.y = 0.2378 mm;
    pinB.z = 6 mm;
    module Geometry.Curves.TwoPointLine pinAxis;
    pinAxis.startPoint = pinA.point;
    pinAxis.endPoint = pinB.point;
    module Geometry.Solids.Cylinder pin;
    pin.axis = pinAxis.line;
    pin.radius = 1.5 mm;
    module Geometry.Boolean.BooleanUnion wormSolid;
    wormSolid.target = wormThreaded.solid;
    wormSolid.tool = pin.solid;
    module Geometry.Boolean.BooleanDifference bodyPinned;
    bodyPinned.target = panelled.solid;
    bodyPinned.tool = pin.solid;

    module Geometry.Operations.AssignMaterial bodyTagged;
    bodyTagged.solid = bodyPinned.solid;
    bodyTagged.material = "Steel 4140 #c9cdd2";
    module Geometry.Operations.AssignMaterial jawTagged;
    jawTagged.solid = jawEased.solid;
    jawTagged.material = "Steel 4140 #c9cdd2";
    module Geometry.Operations.AssignMaterial wormTagged;
    wormTagged.solid = wormSolid.solid;
    wormTagged.material = "Steel 4140 #26282b";
  }
}
