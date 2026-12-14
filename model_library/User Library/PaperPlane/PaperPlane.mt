MT PaperPlane {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A paper dart folded from one A4 sheet, for Simulation > Flight. It flies along +X: the tail is at x = 0 and the nose at x = length, z is up. Two flat wing panels meet along the centre fold and are tilted up by the dihedral; below them hangs the keel you hold when you throw it. The folds that stack up at the nose of a real dart are thicker plates: one on the front of each wing (wingFoldLeft, wingFoldRight) and one in the keel (noseFold). They are what puts the centre of mass ahead of the middle of the wing, which a dart needs to fly straight. A steel paper clip can be slid along the keel to move the centre of mass. The model is a schematic of the folded shape, not a fold-by-fold copy: the layer counts are chosen so the whole plane weighs about as much as the A4 sheet it is made from (5 g at 80 g/m2). The outputs wingArea, meanChord and neutralPoint describe the wing for the flight simulation; mass and centre of mass come from the solids."; }
  methodSignature {
    values configuration;
    output Solid wingLeft source algorithm.wingLeftPaper.solid;
    output Solid wingRight source algorithm.wingRightPaper.solid;
    output Solid keel source algorithm.keelPaper.solid;
    output Solid noseFold source algorithm.noseFoldPaper.solid;
    output Solid wingFoldLeft source algorithm.wingFoldLeftPaper.solid;
    output Solid wingFoldRight source algorithm.wingFoldRightPaper.solid;
    output Solid paperClip source algorithm.clipSteel.solid;
    output Real wingArea source algorithm.wingArea;
    output Real meanChord source algorithm.meanChord;
    output Real neutralPoint source algorithm.neutralPoint;
  }
  configuration {
    parameter Length length domain [0.15 m,0.4 m] default 0.28 m;
    parameter Length span domain [0.06 m,0.3 m] default 0.12 m;
    parameter Length tipChord domain [0.005 m,0.2 m] default 0.03 m;
    parameter Angle dihedral domain [-10 deg,30 deg] default 10 deg;
    parameter Length keelDepth domain [0.01 m,0.05 m] default 0.025 m;
    // 80 g/m2 copier paper is about 0.1 mm thick
    parameter Length paperThickness domain [0.00005 m,0.0003 m] default 0.0001 m;
    // how far back from the nose the stacked folds reach
    parameter Length noseFoldLength domain [0.02 m,0.2 m] default 0.1 m;
    // paper clip: where its front end sits behind the nose, and how long it is (a longer clip is a heavier one)
    parameter Length clipFromNose domain [0 m,0.3 m] default 0.02 m;
    parameter Length clipLength domain [0.001 m,0.06 m] default 0.03 m;
  }

  algorithm {
    let Length half = 0.5 * inputs.span;
    let Length tipY = half * cos(inputs.dihedral);
    let Length tipZ = half * sin(inputs.dihedral);
    let Length wingT = inputs.paperThickness;
    let Length wingFoldT = 8 * inputs.paperThickness;
    let Length keelT = 4 * inputs.paperThickness;
    let Length foldT = 12 * inputs.paperThickness;
    let Length foldX = inputs.length - inputs.noseFoldLength;
    // the lower edge of the keel runs straight from keelDepth at the tail to 4 mm at the nose
    let Length foldDepth = inputs.keelDepth + (0.004 m - inputs.keelDepth) * (foldX / inputs.length);

    // Wings: root along the centre fold from tail to nose, tip chord at the trailing edge; the leading edge sweeps from the nose to the tip.
    module Geometry.Solids.PlanarQuadPlate wingLeft;
    wingLeft.ax = 0 m;             wingLeft.ay = 0 m;   wingLeft.az = 0 m;
    wingLeft.bx = inputs.length;   wingLeft.by = 0 m;   wingLeft.bz = 0 m;
    wingLeft.cx = inputs.tipChord; wingLeft.cy = tipY;  wingLeft.cz = tipZ;
    wingLeft.dx = 0 m;             wingLeft.dy = tipY;  wingLeft.dz = tipZ;
    wingLeft.thickness = wingT;
    module Geometry.Solids.PlanarQuadPlate wingRight;
    wingRight.ax = 0 m;             wingRight.ay = 0 m;      wingRight.az = 0 m;
    wingRight.bx = 0 m;             wingRight.by = 0 m - tipY; wingRight.bz = tipZ;
    wingRight.cx = inputs.tipChord; wingRight.cy = 0 m - tipY; wingRight.cz = tipZ;
    wingRight.dx = inputs.length;   wingRight.dy = 0 m;      wingRight.dz = 0 m;
    wingRight.thickness = wingT;

    // Keel: the folded strip under the wings, in the plane of symmetry, from the tail to where the nose folds begin.
    module Geometry.Solids.PlanarQuadPlate keel;
    keel.ax = 0 m;   keel.ay = 0 m - 0.5 * keelT; keel.az = 0 m;
    keel.bx = 0 m;   keel.by = 0 m - 0.5 * keelT; keel.bz = 0 m - inputs.keelDepth;
    keel.cx = foldX; keel.cy = 0 m - 0.5 * keelT; keel.cz = 0 m - foldDepth;
    keel.dx = foldX; keel.dy = 0 m - 0.5 * keelT; keel.dz = 0 m;
    keel.thickness = keelT;
    // Nose fold: the same strip carried on to the nose, three times as thick, standing for the layers folded in there.
    module Geometry.Solids.PlanarQuadPlate noseFold;
    noseFold.ax = foldX;         noseFold.ay = 0 m - 0.5 * foldT; noseFold.az = 0 m;
    noseFold.bx = foldX;         noseFold.by = 0 m - 0.5 * foldT; noseFold.bz = 0 m - foldDepth;
    noseFold.cx = inputs.length; noseFold.cy = 0 m - 0.5 * foldT; noseFold.cz = 0 m - 0.004 m;
    noseFold.dx = inputs.length; noseFold.dy = 0 m - 0.5 * foldT; noseFold.dz = 0 m;
    noseFold.thickness = foldT;

    // Wing folds: the layers folded in over the front of each wing, lying on top of it between the centre fold and the leading edge.
    // The leading edge runs from the nose to the tip; edgeBack and edgeFront are the points on it at the back of the fold and 5 mm behind the nose.
    let Real edgeBack = inputs.noseFoldLength / (inputs.length - inputs.tipChord);
    let Real edgeFront = 0.005 m / (inputs.length - inputs.tipChord);
    let Length upX = wingT * wingLeft.nx;
    let Length upY = wingT * wingLeft.ny;
    let Length upZ = wingT * wingLeft.nz;
    module Geometry.Solids.PlanarQuadPlate wingFoldLeft;
    wingFoldLeft.ax = foldX + upX;                    wingFoldLeft.ay = upY;                    wingFoldLeft.az = upZ;
    wingFoldLeft.bx = inputs.length + upX;            wingFoldLeft.by = upY;                    wingFoldLeft.bz = upZ;
    wingFoldLeft.cx = inputs.length - 0.005 m + upX;
    wingFoldLeft.cy = tipY * edgeFront + upY;
    wingFoldLeft.cz = tipZ * edgeFront + upZ;
    wingFoldLeft.dx = foldX + upX;
    wingFoldLeft.dy = tipY * edgeBack + upY;
    wingFoldLeft.dz = tipZ * edgeBack + upZ;
    wingFoldLeft.thickness = wingFoldT;
    module Geometry.Solids.PlanarQuadPlate wingFoldRight;
    wingFoldRight.ax = foldX + upX;
    wingFoldRight.ay = 0 m - upY;
    wingFoldRight.az = upZ;
    wingFoldRight.bx = foldX + upX;
    wingFoldRight.by = 0 m - tipY * edgeBack - upY;
    wingFoldRight.bz = tipZ * edgeBack + upZ;
    wingFoldRight.cx = inputs.length - 0.005 m + upX;
    wingFoldRight.cy = 0 m - tipY * edgeFront - upY;
    wingFoldRight.cz = tipZ * edgeFront + upZ;
    wingFoldRight.dx = inputs.length + upX;
    wingFoldRight.dy = 0 m - upY;
    wingFoldRight.dz = upZ;
    wingFoldRight.thickness = wingFoldT;

    // Paper clip: a 1 x 2 mm steel bar beside the nose fold (30 mm of it weighs about half a gram).
    module Geometry.Points.PointXYZ clipCorner;
    clipCorner.x = inputs.length - inputs.clipFromNose - inputs.clipLength;
    clipCorner.y = 0.5 * foldT;
    clipCorner.z = 0 m - 0.003 m;
    module Geometry.Solids.Box clip;
    clip.corner = clipCorner.point;
    clip.sizeX = inputs.clipLength;
    clip.sizeY = 0.001 m;
    clip.sizeZ = 0.002 m;

    module Geometry.Operations.AssignMaterial wingLeftPaper;
    wingLeftPaper.solid = wingLeft.solid; wingLeftPaper.material = "Paper";
    module Geometry.Operations.AssignMaterial wingRightPaper;
    wingRightPaper.solid = wingRight.solid; wingRightPaper.material = "Paper";
    module Geometry.Operations.AssignMaterial keelPaper;
    keelPaper.solid = keel.solid; keelPaper.material = "Paper";
    module Geometry.Operations.AssignMaterial noseFoldPaper;
    noseFoldPaper.solid = noseFold.solid; noseFoldPaper.material = "Paper";
    module Geometry.Operations.AssignMaterial wingFoldLeftPaper;
    wingFoldLeftPaper.solid = wingFoldLeft.solid; wingFoldLeftPaper.material = "Paper";
    module Geometry.Operations.AssignMaterial wingFoldRightPaper;
    wingFoldRightPaper.solid = wingFoldRight.solid; wingFoldRightPaper.material = "Paper";
    module Geometry.Operations.AssignMaterial clipSteel;
    clipSteel.solid = clip.solid; clipSteel.material = "Steel";

    // What the flight simulation needs to know about the wing, as plain numbers in metres.
    // Planform seen from above: a trapezoid with the root chord = length and the tip chord at the trailing edge.
    let Real root = inputs.length / 1 m;
    let Real taper = inputs.tipChord / inputs.length;
    let Real wingArea = (root + inputs.tipChord / 1 m) * (tipY / 1 m);
    let Real meanChord = 2 * root * (1 + taper + taper * taper) / (3 * (1 + taper));
    // the mean chord's leading edge lies this far behind the nose; the neutral point is a quarter of the mean chord further back
    let Real meanChordStart = (root - inputs.tipChord / 1 m) * (1 + 2 * taper) / (3 * (1 + taper));
    let Real neutralPoint = root - meanChordStart - 0.25 * meanChord;
  }
}
