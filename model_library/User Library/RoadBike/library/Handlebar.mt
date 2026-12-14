MT Handlebar {
  // A part of the RoadBike: drawn with the bar clamp centre on the origin, the bar across Y, x forward, z up.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A 420 mm compact drop bar: one bent 23.8 mm tube (tops, forward bends, drops) with a 31.8 mm clamp section in the middle, and two brake-shift hoods sketched from the side, rounded and set on the bends. Each hood has a brake port and a shift port where the hose and the housing leave it, backwards under the tape."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.ported.solid;
  }

  configuration {
    parameter Length width domain [0.36 m,0.46 m] default 0.42 m;
    parameter Length reach domain [0.06 m,0.1 m] default 0.08 m;
    parameter Length drop domain [0.11 m,0.14 m] default 0.125 m;
  }

  algorithm {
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

    // hoods: a side outline sitting on each forward bend, 26 mm wide, rounded
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Sketches.Sketch hoodOutline;
    hoodOutline.plane = front.plane;
    hoodOutline.entities = [
      "point a 60mm -10mm", "point b 112mm -14mm", "point c 118mm 18mm", "point d 100mm 34mm", "point e 70mm 14mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d e", "line l5 e a",
      "fillet f2 b 6mm", "fillet f3 c 8mm", "fillet f4 d 8mm", "fillet f5 e 10mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile leftHoodBlank;
    leftHoodBlank.profile = hoodOutline.profile; leftHoodBlank.plane = front.plane;
    leftHoodBlank.startOffset = w - 0.013 m; leftHoodBlank.distance = 0.026 m;
    module Geometry.Operations.FilletEdges leftHood;
    leftHood.solid = leftHoodBlank.solid; leftHood.radius = 0.004 m;
    module Geometry.Points.PointXYZ mirrorAt;
    mirrorAt.x = 0 m; mirrorAt.y = 0 m; mirrorAt.z = 0 m;
    module Geometry.Operations.MirrorSolid rightHood;
    rightHood.solid = leftHood.solid; rightHood.point = mirrorAt.point; rightHood.nx = 0; rightHood.ny = 1; rightHood.nz = 0;

    module Geometry.Boolean.BooleanUnion assembled;
    assembled.target = tube.solid; assembled.tool = clamp.solid; assembled.tools = [leftHood.solid, rightHood.solid];
    module Geometry.Operations.AssignMaterial bar;
    bar.solid = assembled.solid; bar.material = "Aluminium 6061"; bar.colour = "#26272a";

    // ---- ports: where the brake hose and the shift housing leave each hood, just behind it (x 56 mm, where the tops run straight and
    // the tube's centre is 13 mm in from the bar's width) and under the tube: side by side 7 mm apart, pointing back and 60 deg down
    // (the lines drop into a loop in front of the head tube, which lets the bars turn). Each hose is outboard of its gear cable.
    module Geometry.Points.DirectedPoint brakeLExit;
    brakeLExit.x = 0.056 m; brakeLExit.y = 0.0095 m - w; brakeLExit.z = -0.0175 m; brakeLExit.dx = -0.5; brakeLExit.dy = 0; brakeLExit.dz = -0.866;
    module Geometry.Pipes.PortAt brakeL;
    brakeL.solid = bar.solid; brakeL.at = brakeLExit.point; brakeL.name = "brake L"; brakeL.kind = "hose"; brakeL.size = 0.005 m;
    module Geometry.Points.DirectedPoint shiftLExit;
    shiftLExit.x = 0.056 m; shiftLExit.y = 0.0165 m - w; shiftLExit.z = -0.0175 m; shiftLExit.dx = -0.5; shiftLExit.dy = 0; shiftLExit.dz = -0.866;
    module Geometry.Pipes.PortAt shiftL;
    shiftL.solid = brakeL.solid; shiftL.at = shiftLExit.point; shiftL.name = "shift L"; shiftL.kind = "cable"; shiftL.size = 0.005 m;
    module Geometry.Points.DirectedPoint brakeRExit;
    brakeRExit.x = 0.056 m; brakeRExit.y = w - 0.0095 m; brakeRExit.z = -0.0175 m; brakeRExit.dx = -0.5; brakeRExit.dy = 0; brakeRExit.dz = -0.866;
    module Geometry.Pipes.PortAt brakeR;
    brakeR.solid = shiftL.solid; brakeR.at = brakeRExit.point; brakeR.name = "brake R"; brakeR.kind = "hose"; brakeR.size = 0.005 m;
    module Geometry.Points.DirectedPoint shiftRExit;
    shiftRExit.x = 0.056 m; shiftRExit.y = w - 0.0165 m; shiftRExit.z = -0.0175 m; shiftRExit.dx = -0.5; shiftRExit.dy = 0; shiftRExit.dz = -0.866;
    module Geometry.Pipes.PortAt shiftR;
    shiftR.solid = brakeR.solid; shiftR.at = shiftRExit.point; shiftR.name = "shift R"; shiftR.kind = "cable"; shiftR.size = 0.005 m;
    module Geometry.Operations.SetProperty ported;
    ported.solid = shiftR.solid; ported.name = "Name"; ported.value = "Handlebar";
  }
}
