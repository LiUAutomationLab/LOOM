MT Handlebar {
  // A part of the RoadBike: drawn with the bar clamp centre on the origin, the bar across Y, x forward, z up.
  descriptor { role Part; version "0.2"; usage Template; }

  about { summary "A 420 mm compact drop bar: one bent 23.8 mm tube (tops, forward bends, drops) with a 31.8 mm clamp section in the middle, two brake-shift levers on the bends (each a rubber-covered body with its horn, sketched from the side, and a lever blade hanging in front of the drop). Under each lever the bar has a brake port and a shift port where the hose and the housing leave, backwards under the tape. Bodies, in order: bar, left and right lever bodies, left and right blades (the end plugs are the bar tape's)."; }

  outputs {
    output List<Solid> solids source steps.bodies;
  }

  parameters {
    parameter Length width domain [0.36 m,0.46 m] default 0.42 m;
    parameter Length reach domain [0.06 m,0.1 m] default 0.08 m;
    parameter Length drop domain [0.11 m,0.14 m] default 0.125 m;
  }

  steps {
    let Length w = inputs.width * 0.5;
    // the bar's centre line: from the left drop end, round the left bend, along the tops and back down the right
    module Geometry.Points.PointXYZ lEnd;
    lEnd.x = -0.02 m; lEnd.y = 0 m - w; lEnd.z = 0 m - inputs.drop;
    module Geometry.Points.PointXYZ lLow;
    lLow.x = inputs.reach * 0.9; lLow.y = 0 m - w; lLow.z = 0 m - inputs.drop * 0.8;
    module Geometry.Points.PointXYZ lFront;
    lFront.x = inputs.reach; lFront.y = 0 m - w; lFront.z = 0 m;
    module Geometry.Points.PointXYZ lTop;
    lTop.x = 0 m; lTop.y = 0.05 m - w; lTop.z = 0 m;
    module Geometry.Points.PointXYZ rTop;
    rTop.x = 0 m; rTop.y = w - 0.05 m; rTop.z = 0 m;
    module Geometry.Points.PointXYZ rFront;
    rFront.x = inputs.reach; rFront.y = w; rFront.z = 0 m;
    module Geometry.Points.PointXYZ rLow;
    rLow.x = inputs.reach * 0.9; rLow.y = w; rLow.z = 0 m - inputs.drop * 0.8;
    module Geometry.Points.PointXYZ rEnd;
    rEnd.x = -0.02 m; rEnd.y = w; rEnd.z = 0 m - inputs.drop;
    module Geometry.Weldments.BentTube tube;
    tube.points = [lEnd.point, lLow.point, lFront.point, lTop.point, rTop.point, rFront.point, rLow.point, rEnd.point];
    tube.diameter = 0.0238 m; tube.wall = 0.0018 m; tube.radius = 0.035 m; tube.material = "Aluminium 6061";

    // clamp section: 31.8 mm over the middle 100 mm
    module Geometry.Points.PointXYZ clampLeft;
    clampLeft.x = 0 m; clampLeft.y = -0.05 m; clampLeft.z = 0 m;
    module Geometry.Points.PointXYZ clampRight;
    clampRight.x = 0 m; clampRight.y = 0.05 m; clampRight.z = 0 m;
    module Geometry.Curves.TwoPointLine clampAxis;
    clampAxis.startPoint = clampLeft.point; clampAxis.endPoint = clampRight.point;
    module Geometry.Solids.Cylinder clamp;
    clamp.axis = clampAxis.line; clamp.radius = 0.0159 m;

    module Geometry.Boolean.BooleanUnion assembled;
    assembled.target = tube.solid; assembled.tool = clamp.solid;
    module Geometry.Operations.AssignMaterial bar;
    bar.solid = assembled.solid; bar.material = "Aluminium 6061"; bar.colour = "#26272a"; bar.finish = "anodised";

    // ---- brake-shift levers (hydraulic disc, as a road groupset's): on each forward bend a hood, sketched from the side with its horn
    //      standing up at the front, 28 mm wide and rounded, cut to sit round the bar; and a lever blade hanging from the hood's front,
    //      13 mm wide, curving down and back toward the drop. The left ones are drawn, the right ones mirrored.
    module Geometry.Weldments.BentTube barCore;       // the taped bar's shape, solid (bar 23.8 mm + 2.5 mm tape each side): what the hood is cut round
    barCore.points = [lEnd.point, lLow.point, lFront.point, lTop.point, rTop.point, rFront.point, rLow.point, rEnd.point];
    barCore.diameter = 0.0288 m; barCore.wall = 0 m; barCore.radius = 0.035 m; barCore.material = "Aluminium 6061";
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Sketches.Sketch bladeOutline;
    bladeOutline.plane = front.plane;
    bladeOutline.entities = [
      "point p1 118mm 6mm", "point p2 133mm 4mm", "point p3 136mm -32mm", "point p4 126mm -82mm", "point p5 116mm -106mm",
      "point p6 107mm -102mm", "point p7 115mm -80mm", "point p8 123mm -32mm",
      "line l1 p1 p2", "line l2 p2 p3", "line l3 p3 p4", "line l4 p4 p5", "line l5 p5 p6", "line l6 p6 p7", "line l7 p7 p8", "line l8 p8 p1",
      "fillet f3 p3 20mm", "fillet f4 p4 20mm", "fillet f5 p5 4mm", "fillet f6 p6 4mm", "fillet f7 p7 20mm", "fillet f8 p8 20mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile leftBladeBlank;
    leftBladeBlank.profile = bladeOutline.profile; leftBladeBlank.plane = front.plane;
    leftBladeBlank.startOffset = w - 0.0065 m; leftBladeBlank.distance = 0.013 m;
    module Geometry.Operations.FilletEdges leftBladeRounded;
    leftBladeRounded.solid = leftBladeBlank.solid; leftBladeRounded.radius = 0.002 m;
    module Geometry.Sketches.Sketch hoodOutline;
    hoodOutline.plane = front.plane;
    hoodOutline.entities = [
      "point a 60mm -11mm", "point b 104mm -16mm", "point c 130mm -4mm", "point d 134mm 40mm", "point e 118mm 46mm",
      "point f 104mm 24mm", "point g 70mm 15mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d e", "line l5 e f", "line l6 f g", "line l7 g a",
      "fillet f2 b 10mm", "fillet f3 c 8mm", "fillet f4 d 7mm", "fillet f5 e 7mm", "fillet f6 f 14mm", "fillet f7 g 8mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile leftHoodBlank;
    leftHoodBlank.profile = hoodOutline.profile; leftHoodBlank.plane = front.plane;
    leftHoodBlank.startOffset = w - 0.014 m; leftHoodBlank.distance = 0.028 m;
    module Geometry.Operations.FilletEdges leftHoodRounded;
    leftHoodRounded.solid = leftHoodBlank.solid; leftHoodRounded.radius = 0.006 m;
    module Geometry.Boolean.BooleanDifference leftHoodCut;
    leftHoodCut.target = leftHoodRounded.solid; leftHoodCut.tool = barCore.solid; leftHoodCut.tools = [leftBladeRounded.solid];
    module Geometry.Points.PointXYZ mirrorAt;
    mirrorAt.x = 0 m; mirrorAt.y = 0 m; mirrorAt.z = 0 m;
    let List<Solid> leftPieces = [leftHoodCut.solid, leftBladeRounded.solid];
    let List<String> pieceMaterial = ["Natural Rubber", "Aluminium 6061"];
    let List<String> pieceColour = ["#18191b", "#3a3b40"];
    let List<String> leftNames = ["Brake-shift lever body and hood, left", "Brake lever blade, left"];
    let List<String> rightNames = ["Brake-shift lever body and hood, right", "Brake lever blade, right"];
    let List<Solid> leverBodies = [];
    for each k in range(2) {
      module Geometry.Operations.AssignMaterial leftMade;
      leftMade.solid = leftPieces[k]; leftMade.material = pieceMaterial[k]; leftMade.colour = pieceColour[k];
      module Geometry.Operations.SetProperty leftNamed;
      leftNamed.solid = leftMade.solid; leftNamed.name = "Name"; leftNamed.value = leftNames[k];
      module Geometry.Operations.MirrorSolid rightMade;
      rightMade.solid = leftMade.solid; rightMade.point = mirrorAt.point; rightMade.nx = 0; rightMade.ny = 1; rightMade.nz = 0;
      module Geometry.Operations.SetProperty rightNamed;
      rightNamed.solid = rightMade.solid; rightNamed.name = "Name"; rightNamed.value = rightNames[k];
      append leftNamed.solid to leverBodies;
      append rightNamed.solid to leverBodies;
    }

    // ---- ports: where the brake hose and the shift housing leave each hood, just behind it (x 56 mm, where the tops run straight and
    // the tube's centre is 13 mm in from the bar's width) and under the tube: side by side 7 mm apart, pointing back and 60 deg down
    // (the lines drop into a loop in front of the head tube, which lets the bars turn). Each hose is outboard of its gear cable.
    module Geometry.Points.DirectedPoint brakeLExit;
    brakeLExit.x = 0.056 m; brakeLExit.y = 0.0095 m - w; brakeLExit.z = -0.0195 m; brakeLExit.dx = -0.5; brakeLExit.dy = 0; brakeLExit.dz = -0.866;
    module Geometry.Pipes.PortAt brakeL;
    brakeL.solid = bar.solid; brakeL.at = brakeLExit.point; brakeL.name = "brake L"; brakeL.kind = "hose"; brakeL.size = 0.005 m;
    module Geometry.Points.DirectedPoint shiftLExit;
    shiftLExit.x = 0.056 m; shiftLExit.y = 0.0165 m - w; shiftLExit.z = -0.0195 m; shiftLExit.dx = -0.5; shiftLExit.dy = 0; shiftLExit.dz = -0.866;
    module Geometry.Pipes.PortAt shiftL;
    shiftL.solid = brakeL.solid; shiftL.at = shiftLExit.point; shiftL.name = "shift L"; shiftL.kind = "cable"; shiftL.size = 0.005 m;
    module Geometry.Points.DirectedPoint brakeRExit;
    brakeRExit.x = 0.056 m; brakeRExit.y = w - 0.0095 m; brakeRExit.z = -0.0195 m; brakeRExit.dx = -0.5; brakeRExit.dy = 0; brakeRExit.dz = -0.866;
    module Geometry.Pipes.PortAt brakeR;
    brakeR.solid = shiftL.solid; brakeR.at = brakeRExit.point; brakeR.name = "brake R"; brakeR.kind = "hose"; brakeR.size = 0.005 m;
    module Geometry.Points.DirectedPoint shiftRExit;
    shiftRExit.x = 0.056 m; shiftRExit.y = w - 0.0165 m; shiftRExit.z = -0.0195 m; shiftRExit.dx = -0.5; shiftRExit.dy = 0; shiftRExit.dz = -0.866;
    module Geometry.Pipes.PortAt shiftR;
    shiftR.solid = brakeR.solid; shiftR.at = shiftRExit.point; shiftR.name = "shift R"; shiftR.kind = "cable"; shiftR.size = 0.005 m;
    module Geometry.Operations.SetProperty ported;
    ported.solid = shiftR.solid; ported.name = "Name"; ported.value = "Handlebar";
    let List<Solid> bodies = [ported.solid];
    for each piece in leverBodies { append piece to bodies; }
  }
}
