MT DielessFolding {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "Dieless sheet folding with two rotating cones and a crease wheel (the STILFOLD arrangement), after Kheirandish, Jonsson and Tarkian, Production Engineering 20:37 (2026). A 200 x 200 x 1 mm steel sheet lies on two truncated cones (base 80 mm, tip 45 mm, height 50 mm); a 70 mm crease wheel presses it down 11 mm, then the cones turn at fixed speeds (left -30 to -40 deg/s, right +30 to +40 deg/s) and fold the sheet over 3 s. The geometry is a schematic of the setup at t = 0 (the sheet is two flaps meeting at the crease, each cone has a lug so its turning shows); Simulation > Forming > Play fold moves the bodies over 0 to 3 s in the 3D view. The cone speeds are process inputs for the simulation and the surrogate, not geometry."; }
  methodSignature {
    values configuration;
    output Solid sheetLeft source algorithm.sheetLeftSteel.solid;
    output Solid sheetRight source algorithm.sheetRightSteel.solid;
    output Solid leftCone source algorithm.leftConeSteel.solid;
    output Solid rightCone source algorithm.rightConeSteel.solid;
    output Solid creaseWheel source algorithm.wheelSteel.solid;
  }
  configuration {
    parameter Length sheetSize domain [0.1 m,0.4 m] default 0.2 m;
    parameter Length sheetThickness domain [0.0005 m,0.004 m] default 0.001 m;
    parameter Length wheelDrop domain [0 m,0.02 m] default 0 m;
    // deg/s about each cone axis; the paper samples left in [-40,-30] and right in [30,40] for the time-dependent study
    parameter Real leftConeSpeed domain [-160,-30] default -35;
    parameter Real rightConeSpeed domain [30,160] default 35;
  }

  algorithm {
    // Sheet: two flaps meeting at the crease line (the Y axis), top face at z = 0, so each can fold up about it. Together they are the 200 x 200 x 1 mm square.
    module Geometry.Solids.PlanarQuadPlate sheetLeft;
    sheetLeft.ax = -0.5 * inputs.sheetSize; sheetLeft.ay = -0.5 * inputs.sheetSize; sheetLeft.az = 0 m;
    sheetLeft.bx = 0 m;                     sheetLeft.by = -0.5 * inputs.sheetSize; sheetLeft.bz = 0 m;
    sheetLeft.cx = 0 m;                     sheetLeft.cy = 0.5 * inputs.sheetSize;  sheetLeft.cz = 0 m;
    sheetLeft.dx = -0.5 * inputs.sheetSize; sheetLeft.dy = 0.5 * inputs.sheetSize;  sheetLeft.dz = 0 m;
    sheetLeft.thickness = inputs.sheetThickness;
    module Geometry.Solids.PlanarQuadPlate sheetRight;
    sheetRight.ax = 0 m;                    sheetRight.ay = -0.5 * inputs.sheetSize; sheetRight.az = 0 m;
    sheetRight.bx = 0.5 * inputs.sheetSize; sheetRight.by = -0.5 * inputs.sheetSize; sheetRight.bz = 0 m;
    sheetRight.cx = 0.5 * inputs.sheetSize; sheetRight.cy = 0.5 * inputs.sheetSize;  sheetRight.cz = 0 m;
    sheetRight.dx = 0 m;                    sheetRight.dy = 0.5 * inputs.sheetSize;  sheetRight.dz = 0 m;
    sheetRight.thickness = inputs.sheetThickness;

    // Cones: hollow truncated shells (80 mm base, 45 mm top, 50 mm long, 3 mm wall) leaning 40 degrees, as in the paper's Fig. 6.
    // The 45 mm rims sit just under the sheet either side of the crease; the wide bases are lower and outside. The inner cone runs 2 mm past each end so the cut is clean.
    module Geometry.Points.PointXYZ leftBase;
    leftBase.x = -0.0620 m; leftBase.y = 0 m; leftBase.z = -0.0528 m;
    module Geometry.Points.PointXYZ leftTop;
    leftTop.x = -0.0299 m; leftTop.y = 0 m; leftTop.z = -0.0145 m;
    module Geometry.Curves.TwoPointLine leftAxis;
    leftAxis.startPoint = leftBase.point; leftAxis.endPoint = leftTop.point;
    module Geometry.Solids.Cone leftOuter;
    leftOuter.axis = leftAxis.line; leftOuter.radiusStart = 0.040 m; leftOuter.radiusEnd = 0.0225 m;
    module Geometry.Points.PointXYZ leftBoreBase;
    leftBoreBase.x = -0.06329 m; leftBoreBase.y = 0 m; leftBoreBase.z = -0.05433 m;
    module Geometry.Points.PointXYZ leftBoreTop;
    leftBoreTop.x = -0.02857 m; leftBoreTop.y = 0 m; leftBoreTop.z = -0.01297 m;
    module Geometry.Curves.TwoPointLine leftBoreAxis;
    leftBoreAxis.startPoint = leftBoreBase.point; leftBoreAxis.endPoint = leftBoreTop.point;
    module Geometry.Solids.Cone leftBore;
    leftBore.axis = leftBoreAxis.line; leftBore.radiusStart = 0.0377 m; leftBore.radiusEnd = 0.0188 m;
    module Geometry.Boolean.BooleanDifference leftShell;
    leftShell.target = leftOuter.solid; leftShell.tool = leftBore.solid;
    // A lug on the rim of each cone so you can see it turn (the cones are round, so nothing else shows it).
    module Geometry.Points.PointXYZ leftLugCorner;
    leftLugCorner.x = -0.0660 m; leftLugCorner.y = 0.0340 m; leftLugCorner.z = -0.0590 m;
    module Geometry.Solids.Box leftLug;
    leftLug.corner = leftLugCorner.point;
    leftLug.sizeX = 0.012 m;
    leftLug.sizeY = 0.014 m;
    leftLug.sizeZ = 0.012 m;
    module Geometry.Boolean.BooleanUnion leftCone;
    leftCone.target = leftShell.solid; leftCone.tool = leftLug.solid;

    module Geometry.Points.PointXYZ rightBase;
    rightBase.x = 0.0620 m; rightBase.y = 0 m; rightBase.z = -0.0528 m;
    module Geometry.Points.PointXYZ rightTop;
    rightTop.x = 0.0299 m; rightTop.y = 0 m; rightTop.z = -0.0145 m;
    module Geometry.Curves.TwoPointLine rightAxis;
    rightAxis.startPoint = rightBase.point; rightAxis.endPoint = rightTop.point;
    module Geometry.Solids.Cone rightOuter;
    rightOuter.axis = rightAxis.line; rightOuter.radiusStart = 0.040 m; rightOuter.radiusEnd = 0.0225 m;
    module Geometry.Points.PointXYZ rightBoreBase;
    rightBoreBase.x = 0.06329 m; rightBoreBase.y = 0 m; rightBoreBase.z = -0.05433 m;
    module Geometry.Points.PointXYZ rightBoreTop;
    rightBoreTop.x = 0.02857 m; rightBoreTop.y = 0 m; rightBoreTop.z = -0.01297 m;
    module Geometry.Curves.TwoPointLine rightBoreAxis;
    rightBoreAxis.startPoint = rightBoreBase.point; rightBoreAxis.endPoint = rightBoreTop.point;
    module Geometry.Solids.Cone rightBore;
    rightBore.axis = rightBoreAxis.line; rightBore.radiusStart = 0.0377 m; rightBore.radiusEnd = 0.0188 m;
    module Geometry.Boolean.BooleanDifference rightShell;
    rightShell.target = rightOuter.solid; rightShell.tool = rightBore.solid;
    module Geometry.Points.PointXYZ rightLugCorner;
    rightLugCorner.x = 0.0540 m; rightLugCorner.y = 0.0340 m; rightLugCorner.z = -0.0590 m;
    module Geometry.Solids.Box rightLug;
    rightLug.corner = rightLugCorner.point;
    rightLug.sizeX = 0.012 m;
    rightLug.sizeY = 0.014 m;
    rightLug.sizeZ = 0.012 m;
    module Geometry.Boolean.BooleanUnion rightCone;
    rightCone.target = rightShell.solid; rightCone.tool = rightLug.solid;

    // Crease wheel: a 70 mm washer (22 mm bore, 12 mm wide) above the sheet centre with its axis across the crease (along X), so its rim presses and runs along the crease, lowered by wheelDrop (11 mm in the paper).
    module Geometry.Points.PointXYZ wheelBack;
    wheelBack.x = -0.006 m; wheelBack.y = 0 m; wheelBack.z = 0.040 m + inputs.sheetThickness - inputs.wheelDrop;
    module Geometry.Points.PointXYZ wheelFront;
    wheelFront.x = 0.006 m; wheelFront.y = 0 m; wheelFront.z = 0.040 m + inputs.sheetThickness - inputs.wheelDrop;
    module Geometry.Curves.TwoPointLine wheelAxis;
    wheelAxis.startPoint = wheelBack.point; wheelAxis.endPoint = wheelFront.point;
    module Geometry.Solids.Cylinder wheelOuter;
    wheelOuter.axis = wheelAxis.line; wheelOuter.radius = 0.035 m;
    module Geometry.Points.PointXYZ boreBack;
    boreBack.x = -0.008 m; boreBack.y = 0 m; boreBack.z = 0.040 m + inputs.sheetThickness - inputs.wheelDrop;
    module Geometry.Points.PointXYZ boreFront;
    boreFront.x = 0.008 m; boreFront.y = 0 m; boreFront.z = 0.040 m + inputs.sheetThickness - inputs.wheelDrop;
    module Geometry.Curves.TwoPointLine boreAxis;
    boreAxis.startPoint = boreBack.point; boreAxis.endPoint = boreFront.point;
    module Geometry.Solids.Cylinder wheelBore;
    wheelBore.axis = boreAxis.line; wheelBore.radius = 0.022 m;
    module Geometry.Boolean.BooleanDifference wheel;
    wheel.target = wheelOuter.solid; wheel.tool = wheelBore.solid;

    module Geometry.Operations.AssignMaterial sheetLeftSteel;
    sheetLeftSteel.solid = sheetLeft.solid; sheetLeftSteel.material = "Steel";
    module Geometry.Operations.AssignMaterial sheetRightSteel;
    sheetRightSteel.solid = sheetRight.solid; sheetRightSteel.material = "Steel";
    module Geometry.Operations.AssignMaterial leftConeSteel;
    leftConeSteel.solid = leftCone.solid; leftConeSteel.material = "Steel";
    module Geometry.Operations.AssignMaterial rightConeSteel;
    rightConeSteel.solid = rightCone.solid; rightConeSteel.material = "Steel";
    module Geometry.Operations.AssignMaterial wheelSteel;
    wheelSteel.solid = wheel.solid; wheelSteel.material = "Steel";
  }
}
