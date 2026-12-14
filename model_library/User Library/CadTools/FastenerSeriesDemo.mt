MT FastenerSeriesDemo {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A 120 x 80 x 6 mm steel plate with fasteners the short way: the four corner holes are one Hole series and their four screws one Fastener series (one line each in the Browser, however many holes), and five numbered mounting holes (deckHole0 to deckHole4) show how alike features fold into one row. Threads > Fit check reports whether the screws fit."; }
  methodSignature {
    output Solid plate source algorithm.drilled.solid;
    output List<Solid> screws source algorithm.fixings.parts;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
    module Geometry.Solids.Box blank;
    blank.corner = origin.point;
    blank.sizeX = 120 mm;
    blank.sizeY = 80 mm;
    blank.sizeZ = 6 mm;
    module Geometry.Points.PointXYZ c1;
    c1.x = 10 mm;
    c1.y = 10 mm;
    c1.z = 6 mm;
    module Geometry.Points.PointXYZ c2;
    c2.x = 110 mm;
    c2.y = 10 mm;
    c2.z = 6 mm;
    module Geometry.Points.PointXYZ c3;
    c3.x = 10 mm;
    c3.y = 70 mm;
    c3.z = 6 mm;
    module Geometry.Points.PointXYZ c4;
    c4.x = 110 mm;
    c4.y = 70 mm;
    c4.z = 6 mm;
    module Geometry.Hardware.IsoHoleSeries cornerHoles;
    cornerHoles.solid = blank.solid;
    cornerHoles.at = [c1.point, c2.point, c3.point, c4.point];
    cornerHoles.size = "M5";
    module Geometry.Points.PointXYZ m0;
    m0.x = 30 mm;
    m0.y = 40 mm;
    m0.z = 6 mm;
    module Geometry.Points.PointXYZ m1;
    m1.x = 45 mm;
    m1.y = 40 mm;
    m1.z = 6 mm;
    module Geometry.Points.PointXYZ m2;
    m2.x = 60 mm;
    m2.y = 40 mm;
    m2.z = 6 mm;
    module Geometry.Points.PointXYZ m3;
    m3.x = 75 mm;
    m3.y = 40 mm;
    m3.z = 6 mm;
    module Geometry.Points.PointXYZ m4;
    m4.x = 90 mm;
    m4.y = 40 mm;
    m4.z = 6 mm;
    module Geometry.Hardware.HoleWizard deckHole_0;
    deckHole_0.solid = cornerHoles.solid;
    deckHole_0.at = m0.point;
    deckHole_0.size = "M4";
    module Geometry.Hardware.HoleWizard deckHole_1;
    deckHole_1.solid = deckHole_0.solid;
    deckHole_1.at = m1.point;
    deckHole_1.size = "M4";
    module Geometry.Hardware.HoleWizard deckHole_2;
    deckHole_2.solid = deckHole_1.solid;
    deckHole_2.at = m2.point;
    deckHole_2.size = "M4";
    module Geometry.Hardware.HoleWizard deckHole_3;
    deckHole_3.solid = deckHole_2.solid;
    deckHole_3.at = m3.point;
    deckHole_3.size = "M4";
    module Geometry.Hardware.HoleWizard deckHole_4;
    deckHole_4.solid = deckHole_3.solid;
    deckHole_4.at = m4.point;
    deckHole_4.size = "M4";
    module Geometry.Operations.AssignMaterial drilled; drilled.solid = deckHole_4.solid; drilled.material = "Steel";
    module Geometry.Hardware.IsoFastenerSeries fixings;
    fixings.at = [c1.point, c2.point, c3.point, c4.point];
    fixings.part = "screw";
    fixings.size = "M5";
    fixings.length = 12 mm;
    fixings.dz = -5 mm;
  }
}
