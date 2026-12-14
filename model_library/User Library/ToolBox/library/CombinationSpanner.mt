MT CombinationSpanner {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A 17 mm combination spanner lying flat on the plane z = 0 along +X: a ring end with a twelve-point bore at the origin, an open jaw turned 15 degrees at the far end, and a tapered shank with a recessed panel on both faces (Engrave). The ends are chamfered discs; the outline of the shank flares into them through arcs. One chrome steel body."; }
  methodSignature {
    output Solid solid source algorithm.tagged.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";

    // ring end: a chamfered disc 9 mm thick
    module Geometry.Points.PointXYZ ringLow;
    ringLow.x = 0 mm; ringLow.y = 0 mm; ringLow.z = 0 mm;
    module Geometry.Points.PointXYZ ringHigh;
    ringHigh.x = 0 mm; ringHigh.y = 0 mm; ringHigh.z = 9 mm;
    module Geometry.Curves.TwoPointLine ringAxis;
    ringAxis.startPoint = ringLow.point;
    ringAxis.endPoint = ringHigh.point;
    module Geometry.Solids.Cylinder ringDisc;
    ringDisc.axis = ringAxis.line;
    ringDisc.radius = 13.5 mm;
    module Geometry.Operations.ChamferEdges ringChamfered;
    ringChamfered.solid = ringDisc.solid;
    ringChamfered.distance = 1.5 mm;
    ringChamfered.selector = "circular";

    // open end: a chamfered disc 7 mm thick, centred on the same mid-height as the ring
    module Geometry.Points.PointXYZ headLow;
    headLow.x = 200 mm; headLow.y = 0 mm; headLow.z = 1 mm;
    module Geometry.Points.PointXYZ headHigh;
    headHigh.x = 200 mm; headHigh.y = 0 mm; headHigh.z = 8 mm;
    module Geometry.Curves.TwoPointLine headAxis;
    headAxis.startPoint = headLow.point;
    headAxis.endPoint = headHigh.point;
    module Geometry.Solids.Cylinder headDisc;
    headDisc.axis = headAxis.line;
    headDisc.radius = 19 mm;
    module Geometry.Operations.ChamferEdges headChamfered;
    headChamfered.solid = headDisc.solid;
    headChamfered.distance = 0.7 mm;
    headChamfered.selector = "circular";

    // shank: a tapered bar 5.5 mm thick; its outline flares into both ends through 9 mm arcs
    module Geometry.Planes.OffsetPlane shankLow;
    shankLow.plane = ground.plane;
    shankLow.distance = 1.75 mm;
    module Geometry.Sketches.Sketch shankOutline;
    shankOutline.plane = shankLow.plane;
    shankOutline.entities = [
      "point ca 16.569mm 14.625mm",
      "point ta 9.821mm 8.669mm",
      "point ua 16.637mm 5.625mm",
      "point cb 177.391mm 15.831mm",
      "point tb 184.764mm 10.669mm",
      "point ub 177.459mm 6.831mm",
      "point cc 16.569mm -14.625mm",
      "point tc 9.821mm -8.669mm",
      "point uc 16.637mm -5.625mm",
      "point cd 177.391mm -15.831mm",
      "point td 184.764mm -10.669mm",
      "point ud 177.459mm -6.831mm",
      "arc fc cc tc uc cw",
      "line low uc ud",
      "arc fd cd ud td cw",
      "line endB td tb",
      "arc fb cb tb ub cw",
      "line high ub ua",
      "arc fa ca ua ta cw",
      "line endA ta tc"
    ];
    module Geometry.Solids.ExtrudeClosedProfile shank;
    shank.profile = shankOutline.profile;
    shank.plane = shankOutline.plane;
    shank.distance = 5.5 mm;
    module Geometry.Operations.FilletEdges shankEased;
    shankEased.solid = shank.solid;
    shankEased.radius = 1 mm;
    shankEased.selector = "top,bottom";
    module Geometry.Boolean.BooleanUnion shankRing;
    shankRing.target = shankEased.solid;
    shankRing.tool = ringChamfered.solid;
    module Geometry.Boolean.BooleanUnion blank;
    blank.target = shankRing.solid;
    blank.tool = headChamfered.solid;

    // twelve-point bore through the ring: two hexagons, 17 mm across flats
    module Geometry.Sketches.Sketch boreOutline;
    boreOutline.plane = ground.plane;
    boreOutline.entities = [
      "point q0 9.815mm 0mm",
      "point q1 8.5mm 2.278mm",
      "point q2 8.5mm 4.907mm",
      "point q3 6.223mm 6.223mm",
      "point q4 4.908mm 8.5mm",
      "point q5 2.278mm 8.5mm",
      "point q6 0mm 9.815mm",
      "point q7 -2.278mm 8.5mm",
      "point q8 -4.907mm 8.5mm",
      "point q9 -6.223mm 6.223mm",
      "point q10 -8.5mm 4.907mm",
      "point q11 -8.5mm 2.278mm",
      "point q12 -9.815mm 0mm",
      "point q13 -8.5mm -2.278mm",
      "point q14 -8.5mm -4.908mm",
      "point q15 -6.223mm -6.223mm",
      "point q16 -4.908mm -8.5mm",
      "point q17 -2.278mm -8.5mm",
      "point q18 0mm -9.815mm",
      "point q19 2.278mm -8.5mm",
      "point q20 4.908mm -8.5mm",
      "point q21 6.223mm -6.223mm",
      "point q22 8.5mm -4.908mm",
      "point q23 8.5mm -2.278mm",
      "line e0 q0 q1",
      "line e1 q1 q2",
      "line e2 q2 q3",
      "line e3 q3 q4",
      "line e4 q4 q5",
      "line e5 q5 q6",
      "line e6 q6 q7",
      "line e7 q7 q8",
      "line e8 q8 q9",
      "line e9 q9 q10",
      "line e10 q10 q11",
      "line e11 q11 q12",
      "line e12 q12 q13",
      "line e13 q13 q14",
      "line e14 q14 q15",
      "line e15 q15 q16",
      "line e16 q16 q17",
      "line e17 q17 q18",
      "line e18 q18 q19",
      "line e19 q19 q20",
      "line e20 q20 q21",
      "line e21 q21 q22",
      "line e22 q22 q23",
      "line e23 q23 q0"
    ];
    module Geometry.Solids.ExtrudeSymmetric boreTool;
    boreTool.profile = boreOutline.profile;
    boreTool.plane = boreOutline.plane;
    boreTool.distance = 30 mm;
    module Geometry.Boolean.BooleanDifference bored;
    bored.target = blank.solid;
    bored.tool = boreTool.solid;

    // open jaw: a 17 mm slot with a hexagon seat, turned 15 degrees from the shank
    module Geometry.Sketches.Sketch jawOutline;
    jawOutline.plane = ground.plane;
    jawOutline.entities = [
      "point j0 236.437mm 18.563mm",
      "point j1 195.965mm 7.719mm",
      "point j2 193.432mm -1.76mm",
      "point j3 200.365mm -8.702mm",
      "point j4 240.837mm 2.142mm",
      "line f0 j0 j1",
      "line f1 j1 j2",
      "line f2 j2 j3",
      "line f3 j3 j4",
      "line f4 j4 j0"
    ];
    module Geometry.Solids.ExtrudeSymmetric jawTool;
    jawTool.profile = jawOutline.profile;
    jawTool.plane = jawOutline.plane;
    jawTool.distance = 30 mm;
    module Geometry.Boolean.BooleanDifference jawed;
    jawed.target = bored.solid;
    jawed.tool = jawTool.solid;

    // recessed panel on both faces of the shank
    module Geometry.Planes.OffsetPlane shankTop;
    shankTop.plane = ground.plane;
    shankTop.distance = 7.25 mm;
    module Geometry.Points.PointXYZ underPoint;
    underPoint.x = 0 mm; underPoint.y = 0 mm; underPoint.z = 1.75 mm;
    module Geometry.Planes.PlaneThroughPointNormal shankUnder;
    shankUnder.point = underPoint.point;
    shankUnder.nx = 0; shankUnder.ny = 0; shankUnder.nz = -1;
    module Geometry.Sketches.Sketch panelTop;
    panelTop.plane = shankTop.plane;
    panelTop.entities = [
      "point ca 34mm 0mm",
      "point cb 158mm 0mm",
      "point a1 34mm 3mm",
      "point a2 34mm -3mm",
      "point b1 158mm 3mm",
      "point b2 158mm -3mm",
      "arc endA ca a1 a2",
      "line low a2 b2",
      "arc endB cb b2 b1",
      "line high b1 a1"
    ];
    module Geometry.Operations.Engrave panelledTop;
    panelledTop.solid = jawed.solid;
    panelledTop.profile = panelTop.profile;
    panelledTop.plane = panelTop.plane;
    panelledTop.depth = 1.2 mm;
    module Geometry.Sketches.Sketch panelUnder;
    panelUnder.plane = shankUnder.plane;
    panelUnder.entities = [
      "point ca 34mm 0mm",
      "point cb 158mm 0mm",
      "point a1 34mm 3mm",
      "point a2 34mm -3mm",
      "point b1 158mm 3mm",
      "point b2 158mm -3mm",
      "arc endA ca a1 a2",
      "line low a2 b2",
      "arc endB cb b2 b1",
      "line high b1 a1"
    ];
    module Geometry.Operations.Engrave panelled;
    panelled.solid = panelledTop.solid;
    panelled.profile = panelUnder.profile;
    panelled.plane = panelUnder.plane;
    panelled.depth = 1.2 mm;
    module Geometry.Operations.AssignMaterial tagged;
    tagged.solid = panelled.solid;
    tagged.material = "Steel 4140 #c9cdd2";
  }
}
