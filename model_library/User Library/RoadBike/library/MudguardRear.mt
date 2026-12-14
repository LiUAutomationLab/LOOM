MT MudguardRear {
  // A part of the RoadBike: drawn with the rear wheel's axle centre on the origin, the axle along Y, x forward, z up (like Wheel.mt).
  // An angle phi round the axle is measured from +x (forward) toward +z (up).
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A 35 mm polycarbonate rear mudguard: a channel section revolved round the axle 12 mm clear of the 28 mm tyre, from in front of the seat tube (phi 30 deg) round the back to below the axle (phi 200 deg), a boss drilled 5 mm that bolts to the seatstay bridge, and two 4 mm stainless stays from the guard's rear edge to tabs drilled 5 mm for the dropout eyelets. Each body has its own material (solids)."; }

  methodSignature {
    values configuration;
    output List<Solid> solids source algorithm.parts;
  }

  configuration {
    parameter Length tyreRadius domain [0.3 m,0.37 m] default 0.34 m;
    parameter Angle phiStart domain [-30 deg,90 deg] default 30 deg;
    parameter Angle phiEnd domain [120 deg,240 deg] default 200 deg;
    parameter Angle mountPhi domain [30 deg,150 deg] default 62 deg;
    parameter Length mountHeight domain [0.003 m,0.03 m] default 0.008 m;
    parameter Angle stayPhi domain [-30 deg,240 deg] default 165 deg;
    parameter Length eyeletX domain [-0.05 m,0.1 m] default 0 m;
    parameter Length eyeletZ domain [-0.05 m,0.1 m] default -0.015 m;
    parameter Length eyeletY domain [0.05 m,0.1 m] default 0.08 m;
  }

  algorithm {
    // the guard's inner face clears the tyre by 12 mm; its section is 35 mm wide, 1.5 mm thick, its edges turned down 6 mm
    let Length inner = inputs.tyreRadius + 0.012 m;
    let Length outer = inner + 0.0015 m;
    module Geometry.Points.PointXYZ axleLeft;
    axleLeft.x = 0 m; axleLeft.y = -0.1 m; axleLeft.z = 0 m;
    module Geometry.Points.PointXYZ axleRight;
    axleRight.x = 0 m; axleRight.y = 0.1 m; axleRight.z = 0 m;
    module Geometry.Curves.TwoPointLine axle;
    axle.startPoint = axleLeft.point; axle.endPoint = axleRight.point;

    // section, drawn at the top (u across the wheel, v up), revolved over the guard's arc and turned round to it
    module Geometry.Planes.StandardPlane side;
    side.orientation = "YZ";
    module Geometry.Sketches.Sketch section;
    section.plane = side.plane;
    section.entities = [
      "point a -17.5mm 347.5mm", "point b -12.5mm 353.5mm", "point c 12.5mm 353.5mm", "point d 17.5mm 347.5mm",
      "point e 16.3mm 346.5mm", "point f 11.8mm 352mm", "point g -11.8mm 352mm", "point h -16.3mm 346.5mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d e", "line l5 e f", "line l6 f g", "line l7 g h", "line l8 h a",
      "dim dx O a -17.5mm", "dim dx O b -12.5mm", "dim dx O c 12.5mm", "dim dx O d 17.5mm",
      "dim dx O e 16.3mm", "dim dx O f 11.8mm", "dim dx O g -11.8mm", "dim dx O h -16.3mm",
      "dim dy O a #0", "dim dy O d #0", "dim dy O b #1", "dim dy O c #1", "dim dy O e #2", "dim dy O h #2", "dim dy O f #3", "dim dy O g #3"
    ];
    section.dimensions = [outer - 0.006 m, outer, inner - 0.0055 m, inner];
    module Geometry.Solids.RevolveProfile arc;
    arc.profile = section.profile; arc.axis = axle.line; arc.angle = inputs.phiEnd - inputs.phiStart; arc.symmetric = true;
    module Geometry.Operations.RotateSolid guardBlade;
    guardBlade.solid = arc.solid; guardBlade.axis = axle.line; guardBlade.angle = 90 deg - (inputs.phiStart + inputs.phiEnd) * 0.5;

    // mount: a boss on top of the guard at mountPhi, drilled 5.5 mm through (boss and wall) along the radius for the bolt into the seatstay bridge
    module Geometry.Planes.StandardPlane level;
    level.orientation = "XY";
    module Geometry.Sketches.Sketch bossOutline;
    bossOutline.plane = level.plane;
    bossOutline.entities = ["rectangle boss centre O 16mm 16mm round 3mm", "circle bolt O 2.5mm"];
    module Geometry.Solids.ExtrudeClosedProfile bossAtTop;
    bossAtTop.profile = bossOutline.profile; bossAtTop.plane = level.plane;
    bossAtTop.startOffset = outer - 0.0005 m; bossAtTop.distance = inputs.mountHeight + 0.0005 m;
    module Geometry.Operations.RotateSolid mountBoss;
    mountBoss.solid = bossAtTop.solid; mountBoss.axis = axle.line; mountBoss.angle = 90 deg - inputs.mountPhi;
    module Geometry.Boolean.BooleanUnion guardBody;
    guardBody.target = guardBlade.solid; guardBody.tool = mountBoss.solid;
    // the bolt hole: 5.5 mm clearance through the boss and the guard's wall under it
    module Geometry.Sketches.Sketch boltOutline;
    boltOutline.plane = level.plane;
    boltOutline.entities = ["circle bolt O 2.75mm"];
    module Geometry.Solids.ExtrudeClosedProfile boltBlank;
    boltBlank.profile = boltOutline.profile; boltBlank.plane = level.plane;
    boltBlank.startOffset = inner - 0.002 m; boltBlank.distance = inputs.mountHeight + 0.006 m;
    module Geometry.Operations.RotateSolid boltPath;
    boltPath.solid = boltBlank.solid; boltPath.axis = axle.line; boltPath.angle = 90 deg - inputs.mountPhi;
    module Geometry.Boolean.BooleanDifference guardDrilled;
    guardDrilled.target = guardBody.solid; guardDrilled.tool = boltPath.solid;
    module Geometry.Operations.AssignMaterial guard;
    guard.solid = guardDrilled.solid; guard.material = "Polycarbonate"; guard.colour = "#1b1c1e";

    // stays: a 4 mm stainless rod each side from the guard's edge at stayPhi to an eyelet tab drilled 5 mm for the dropout eyelets; the rod
    // lies on the tab's outer face, so it runs clear of the dropout it is bolted to
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    let List<Solid> parts = [guard.solid];
    let Length gx = (outer - 0.004 m) * cos(inputs.stayPhi);
    let Length gz = (outer - 0.004 m) * sin(inputs.stayPhi);
    module Collections.Math.SquareRootReal reach;
    reach.value = ((gx - inputs.eyeletX) / 1 m) * ((gx - inputs.eyeletX) / 1 m) + ((gz - inputs.eyeletZ) / 1 m) * ((gz - inputs.eyeletZ) / 1 m);
    let Length tx = inputs.eyeletX + 0.009 m * ((gx - inputs.eyeletX) / 1 m) / reach.root;
    let Length tz = inputs.eyeletZ + 0.009 m * ((gz - inputs.eyeletZ) / 1 m) / reach.root;
    // eyelet tab outline: a slot round the eyelet and the stay's end, drilled 5.5 mm on the eyelet (the same both sides)
    module Geometry.Sketches.Sketch tabOutline;
    tabOutline.plane = front.plane;
    tabOutline.entities = [
      "point e 0mm -15mm", "dim dx O e #0", "dim dy O e #1", "point t 5mm -8mm", "dim dx O t #2", "dim dy O t #3",
      "slot tab e t 10mm", "circle hole e 2.75mm"
    ];
    tabOutline.dimensions = [inputs.eyeletX, inputs.eyeletZ, tx, tz];
    for each s in [-1, 1] {
      module Geometry.Points.PointXYZ guardEnd;
      guardEnd.x = gx; guardEnd.y = s * 0.0165 m; guardEnd.z = gz;
      module Geometry.Points.PointXYZ tabEnd;
      tabEnd.x = tx; tabEnd.y = s * (inputs.eyeletY + 0.004 m); tabEnd.z = tz;
      module Geometry.Weldments.BentTube stay;
      stay.points = [tabEnd.point, guardEnd.point];
      stay.diameter = 0.004 m; stay.wall = 0 m; stay.material = "Stainless Steel 304";
      module Geometry.Solids.ExtrudeClosedProfile tab;
      tab.profile = tabOutline.profile; tab.plane = front.plane;
      tab.startOffset = if s > 0 then 0 m - inputs.eyeletY - 0.002 m else inputs.eyeletY; tab.distance = 0.002 m;
      module Geometry.Boolean.BooleanUnion stayAndTab;
      stayAndTab.target = stay.solid; stayAndTab.tool = tab.solid;
      module Geometry.Operations.AssignMaterial stayPart;
      stayPart.solid = stayAndTab.solid; stayPart.material = "Stainless Steel 304";
      append stayPart.solid to parts;
    }
  }
}
