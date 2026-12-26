MT MouldedHousing {
  // PLASTIC PART. A part of the controller stand: the centre of the housing's underside is on the origin; the lid's hinge at the back (+y), z up.
  descriptor { role Part; version "0.1"; usage Template; }

  about { summary "An injection-moulded housing, open at the top: a block that widens upward by the draft angle so it leaves the mould, its corners and floor rounded, hollowed to one wall thickness, with a hinge lug at the back, four screw holes in the floor and a printed label on the front (a decal: a record on the part, not geometry). drilled = false gives the part as it leaves the mould, before the hinge hole is drilled: HousingMould makes the tool from that."; }

  outputs {
    output Solid solid source steps.finished.solid;
    output Point foot source steps.footAt.point;
    output Point hinge source steps.hingeAt.point;
  }

  parameters {
    parameter Length length domain [0.08 m,0.3 m] default 0.15 m;
    parameter Length depth domain [0.06 m,0.25 m] default 0.1 m;
    parameter Length height domain [0.03 m,0.12 m] default 0.05 m;
    parameter Length wall domain [0.0015 m,0.004 m] default 0.0025 m;
    parameter Angle draft domain [0.5 deg,5 deg] default 1.5 deg;
    parameter Length housingX domain [0.03 m,0.3 m] default 0.12 m;
    parameter Length housingY domain [0.03 m,0.3 m] default 0.07 m;
    parameter Boolean drilled default true;
  }

  steps {
    // ---- the outside: length x depth at the floor, leaning out by the draft on the way up
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    let List<Point> corners = [];
    let List<Point> uprights = [];                       // a point on each upright edge, half way up, where the corner is rounded
    let Length lean = inputs.height / 2 * tan(inputs.draft);
    let List<Real> cornerX = [-1, 1, 1, -1];
    let List<Real> cornerY = [-1, -1, 1, 1];
    for each k in range(4) {
      module Geometry.Points.PointXYZ corner;
      corner.x = cornerX[k] * inputs.length / 2; corner.y = cornerY[k] * inputs.depth / 2; corner.z = 0 m;
      append corner.point to corners;
      module Geometry.Points.PointXYZ upright;
      upright.x = cornerX[k] * (inputs.length / 2 + lean); upright.y = cornerY[k] * (inputs.depth / 2 + lean); upright.z = inputs.height / 2;
      append upright.point to uprights;
    }
    module Geometry.Profiles.ClosedPolygonProfile footprint;
    footprint.points = corners;
    module Geometry.Solids.ExtrudeDrafted block;
    block.profile = footprint.profile; block.plane = ground.plane; block.distance = inputs.height + 1 mm; block.angle = 0 deg - inputs.draft; block.corners = "natural";
    module Geometry.Operations.FilletEdges cornersRounded;
    cornersRounded.solid = block.solid; cornersRounded.radius = 10 mm; cornersRounded.at = uprights;
    module Geometry.Operations.FilletEdges floorRounded;
    floorRounded.solid = cornersRounded.solid; floorRounded.radius = 4 mm; floorRounded.selector = "bottom";
    module Geometry.Operations.ShellSolid hollowed;
    hollowed.solid = floorRounded.solid; hollowed.thickness = inputs.wall; hollowed.open = "top";
    module Geometry.Points.PointXYZ rimAt;
    rimAt.x = 0 m; rimAt.y = 0 m; rimAt.z = inputs.height;
    module Geometry.Planes.PlaneThroughPointNormal rimPlane;
    rimPlane.point = rimAt.point; rimPlane.nx = 0; rimPlane.ny = 0; rimPlane.nz = 1;
    module Geometry.Operations.TrimByPlane shell;      // drawn 1 mm tall and cut here: a shell leaves the rim of a leaning wall square to the wall, not level
    shell.solid = hollowed.solid; shell.plane = rimPlane.plane; shell.keep = "below";

    // ---- the hinge lug, 30 mm wide, from inside the back wall out to 5.5 mm behind the pin; its top is level with the rim
    let Length rimBack = inputs.depth / 2 + inputs.height * tan(inputs.draft);
    module Geometry.Points.PointXYZ lugCorner;
    lugCorner.x = -0.015 m; lugCorner.y = rimBack - inputs.wall / 2; lugCorner.z = inputs.height - 0.011 m;
    module Geometry.Solids.Box lug;
    lug.corner = lugCorner.point; lug.sizeX = 0.03 m; lug.sizeY = 0.0115 m + inputs.wall / 2; lug.sizeZ = 0.011 m;
    module Geometry.Boolean.BooleanUnion withLug;
    withLug.target = shell.solid; withLug.tool = lug.solid;

    // ---- four M4 clearance holes in the floor, on the machined plate's tapped holes
    let List<Point> floorHoles = [];
    for each sx in [-1, 1] {
      for each sy in [-1, 1] {
        module Geometry.Points.PointXYZ floorHole;
        floorHole.x = sx * inputs.housingX / 2; floorHole.y = sy * inputs.housingY / 2; floorHole.z = inputs.wall;
        append floorHole.point to floorHoles;
      }
    }
    module Geometry.Hardware.IsoHoleSeries screwHoles;
    screwHoles.solid = withLug.solid; screwHoles.at = floorHoles; screwHoles.size = "M4"; screwHoles.depth = inputs.wall * 2;

    // ---- the 4 mm hinge hole is drilled after moulding: across the pull it would need a side core
    module Geometry.Points.PointXYZ pinLeft;
    pinLeft.x = -0.016 m; pinLeft.y = rimBack + 0.006 m; pinLeft.z = inputs.height - 0.0055 m;
    module Geometry.Solids.CylinderAt pinDrill;
    pinDrill.base = pinLeft.point; pinDrill.direction = "X"; pinDrill.height = 0.032 m; pinDrill.radius = 0.002 m;
    module Geometry.Boolean.BooleanDifference hinged;
    hinged.target = screwHoles.solid; hinged.tool = pinDrill.solid;
    module Geometry.Operations.AssignMaterial plastic;
    plastic.solid = if inputs.drilled then hinged.solid else screwHoles.solid; plastic.material = "ABS Plastic"; plastic.colour = "#e8e4da";

    // ---- the label printed on the front
    module Geometry.Points.PointXYZ labelSpot;
    labelSpot.x = 0 m; labelSpot.y = 0 m - inputs.depth / 2 - inputs.height * tan(inputs.draft) / 2; labelSpot.z = inputs.height / 2;
    module Geometry.Decals.SurfaceDecal finished;
    finished.solid = plastic.solid; finished.at = labelSpot.point; finished.artwork = "User Library/CADToolsExample/DecalLogo.svg"; finished.width = 0.06 m;

    // ---- where it is joined: its foot on the plate, and the hinge axis for the lid and its pin
    module Geometry.Points.PointXYZ footAt;
    footAt.x = 0 m; footAt.y = 0 m; footAt.z = 0 m;
    module Geometry.Points.PointXYZ hingeAt;
    hingeAt.x = 0 m; hingeAt.y = rimBack + 0.006 m; hingeAt.z = inputs.height - 0.0055 m;
  }
}
