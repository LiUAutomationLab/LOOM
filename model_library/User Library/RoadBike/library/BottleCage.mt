MT BottleCage {
  // A part of the RoadBike: drawn with the lower bottle boss centre on the origin, on the down tube's surface; +x along the down tube toward
  // the head tube, +z out of the tube (away from its axis). The bottle lies with its axis along +x, 42 mm above the origin, its base at x = -45 mm.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "An aluminium bottle cage for a 74 mm bottle: a 3 mm mounting strap sketched with two 5.5 mm slots 64 mm apart (the standard bottle-boss spacing), two 5 mm rod hoops bent round the bottle, each on a short post welded to the strap (the bottle stands 5.5 mm off the strap, clear of the screw heads), and a bent foot that holds the bottle's base."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.cage.solid;
  }

  configuration { }

  algorithm {
    let Length axisZ = 0.0455 m;   // the bottle 5.5 mm over the strap: clear of the M5 screw heads (5 mm) on it
    let Length hoopR = 0.0395 m;
    // a bent rod follows a circle when its bend points stand at R / cos(half the turn) and it bends at (about) R
    let Length hoopV = hoopR / cos(20 deg);

    // strap: 115 mm long, 14 mm wide, 3 mm thick, slotted for the two M5 boss bolts (slots run along the tube, 10 mm long)
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch strapOutline;
    strapOutline.plane = top.plane;
    strapOutline.entities = [
      "point c 37.5mm 0mm", "rectangle strap centre c 115mm 14mm round 6mm",
      "point s1 -2.5mm 0mm", "point s2 2.5mm 0mm", "slot lowerSlot s1 s2 5.5mm",
      "point s3 61.5mm 0mm", "point s4 66.5mm 0mm", "slot upperSlot s3 s4 5.5mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile strap;
    strap.profile = strapOutline.profile; strap.plane = top.plane; strap.distance = 0.003 m;

    // hoops: 5 mm rod bent round the bottle (240 degrees of a 39.5 mm radius), their bottoms through the strap, clear of the slots
    let List<Solid> rods = [];
    for each hx in [0.032 m, 0.09 m] {
      module Geometry.Points.PointXYZ h1;
      h1.x = hx; h1.y = 0 m - hoopV * sin(120 deg); h1.z = axisZ - hoopV * cos(120 deg);
      module Geometry.Points.PointXYZ h2;
      h2.x = hx; h2.y = 0 m - hoopV * sin(80 deg); h2.z = axisZ - hoopV * cos(80 deg);
      module Geometry.Points.PointXYZ h3;
      h3.x = hx; h3.y = 0 m - hoopV * sin(40 deg); h3.z = axisZ - hoopV * cos(40 deg);
      module Geometry.Points.PointXYZ h4;
      h4.x = hx; h4.y = 0 m; h4.z = axisZ - hoopV;
      module Geometry.Points.PointXYZ h5;
      h5.x = hx; h5.y = hoopV * sin(40 deg); h5.z = axisZ - hoopV * cos(40 deg);
      module Geometry.Points.PointXYZ h6;
      h6.x = hx; h6.y = hoopV * sin(80 deg); h6.z = axisZ - hoopV * cos(80 deg);
      module Geometry.Points.PointXYZ h7;
      h7.x = hx; h7.y = hoopV * sin(120 deg); h7.z = axisZ - hoopV * cos(120 deg);
      module Geometry.Weldments.BentTube hoop;
      hoop.points = [h1.point, h2.point, h3.point, h4.point, h5.point, h6.point, h7.point];
      hoop.diameter = 0.005 m; hoop.wall = 0 m; hoop.radius = 0.0385 m; hoop.material = "Aluminium 6061";
      append hoop.solid to rods;
      // a 5 mm post under the hoop's bottom, welded to the strap: the bottle stands 5.5 mm proud, so the hoop no longer reaches it
      module Geometry.Points.PointXYZ postFoot;
      postFoot.x = hx; postFoot.y = 0 m; postFoot.z = 0.0015 m;
      module Geometry.Points.PointXYZ postTop;
      postTop.x = hx; postTop.y = 0 m; postTop.z = axisZ - hoopV + 0.004 m;
      module Geometry.Curves.TwoPointLine postAxis;
      postAxis.startPoint = postFoot.point; postAxis.endPoint = postTop.point;
      module Geometry.Solids.Cylinder post;
      post.axis = postAxis.line; post.radius = 0.0025 m;
      append post.solid to rods;
    }

    // foot: from the strap's lower end down under the bottle's base and up across it
    module Geometry.Points.PointXYZ f1;
    f1.x = -0.012 m; f1.y = 0 m; f1.z = 0.0025 m;
    module Geometry.Points.PointXYZ f2;
    f2.x = -0.0475 m; f2.y = 0 m; f2.z = 0.0025 m;
    module Geometry.Points.PointXYZ f3;
    f3.x = -0.0475 m; f3.y = 0 m; f3.z = 0.03 m;
    module Geometry.Weldments.BentTube foot;
    foot.points = [f1.point, f2.point, f3.point];
    foot.diameter = 0.005 m; foot.wall = 0 m; foot.radius = 0.008 m; foot.material = "Aluminium 6061";

    module Geometry.Boolean.BooleanUnion welded;
    welded.target = strap.solid; welded.tool = foot.solid; welded.tools = rods;
    module Geometry.Operations.AssignMaterial cage;
    cage.solid = welded.solid; cage.material = "Aluminium 6061"; cage.colour = "#1b1c1e";
  }
}
