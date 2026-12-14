MT BottomBracket {
  // A part of the RoadBike: drawn with the crank axis on the origin along Y, like the frame's bottom-bracket shell around it.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A threaded BSA bottom bracket for a 24 mm crank spindle in a 68 mm shell: two bearing cups revolved from one section, each pressed into the 34.8 mm bore and flanged against the shell face."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.bracket.solid;
  }

  configuration { }

  algorithm {
    module Geometry.Planes.StandardPlane side;
    side.orientation = "YZ";
    module Geometry.Points.PointXYZ axisA;
    axisA.x = 0 m; axisA.y = -0.1 m; axisA.z = 0 m;
    module Geometry.Points.PointXYZ axisB;
    axisB.x = 0 m; axisB.y = 0.1 m; axisB.z = 0 m;
    module Geometry.Curves.TwoPointLine axis;
    axis.startPoint = axisA.point; axis.endPoint = axisB.point;

    // one cup section (u along the axle, v the radius): the spindle bore, the part in the shell, and the flange outside it
    module Geometry.Sketches.Sketch cupSection;
    cupSection.plane = side.plane;
    cupSection.entities = [
      "point a 22mm 12mm", "point b 22mm 17.4mm", "point c 34mm 17.4mm", "point d 34mm 22mm", "point e 41mm 22mm", "point f 41mm 12mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d e", "line l5 e f", "line l6 f a"
    ];
    module Geometry.Solids.RevolveProfile rightCup;
    rightCup.profile = cupSection.profile; rightCup.axis = axis.line; rightCup.angle = 360 deg;
    module Geometry.Points.PointXYZ mirrorAt;
    mirrorAt.x = 0 m; mirrorAt.y = 0 m; mirrorAt.z = 0 m;
    module Geometry.Operations.MirrorSolid leftCup;
    leftCup.solid = rightCup.solid; leftCup.point = mirrorAt.point; leftCup.nx = 0; leftCup.ny = 1; leftCup.nz = 0;
    module Geometry.Boolean.BooleanUnion cups;
    cups.target = rightCup.solid; cups.tool = leftCup.solid; cups.bodies = "keep all";
    module Geometry.Operations.AssignMaterial bracket;
    bracket.solid = cups.solid; bracket.material = "Steel";
  }
}
