MT BrakeHoses {
  descriptor { generatedBy "tools/models/gen_bicycle.py"; role Part; version "0.1"; usage Template; }
  about { summary "The two flexible brake hoses from the lever blades to the banjos, at their rest route (flexible parts, drawn in the bike's coordinates; the root fixes them to the frame)."; }
  outputs {
    output List<Solid> parts source steps.parts;
  }
  parameters {
    parameter Length rake domain [0.02 m,0.07 m] default 0.0455 m;
    parameter Length wheelR domain [0.2 m,0.45 m] default 0.34 m;
    parameter Length bbX domain [0.3 m,0.6 m] default 0.41 m;
    parameter Length bbDrop domain [0 m,0.15 m] default 0.07 m;
    parameter Length seatLen domain [0.35 m,0.75 m] default 0.56 m;
    parameter Angle seatAngle domain [60 deg,85 deg] default 73.5 deg;
    parameter Length headTopX domain [0.6 m,1.1 m] default 0.795 m;
    parameter Length headTopZ domain [0.6 m,1.0 m] default 0.855 m;
    parameter Angle headAngle domain [60 deg,85 deg] default 73 deg;
    parameter Length headLen domain [0.08 m,0.3 m] default 0.17 m;
  }
  steps {
    let List<Solid> parts = [];
    let Length az = inputs.wheelR;
    let Length stx = inputs.bbX - inputs.seatLen * cos(inputs.seatAngle);
    let Length stz = inputs.wheelR - inputs.bbDrop + inputs.seatLen * sin(inputs.seatAngle);
    let Length htx = inputs.headTopX;
    let Length htz = inputs.headTopZ;
    let Length hbx = inputs.headTopX + inputs.headLen * cos(inputs.headAngle);
    let Length hbz = inputs.headTopZ - inputs.headLen * sin(inputs.headAngle);
    let Length axleToCrown = (hbz - az + inputs.rake * cos(inputs.headAngle)) / sin(inputs.headAngle);
    let Length fx = hbx + axleToCrown * cos(inputs.headAngle) + inputs.rake * sin(inputs.headAngle);
    let Length bx = inputs.headTopX - 0.0415 m * cos(inputs.headAngle) + 0.10 m;
    let Length bz = inputs.headTopZ + 0.0415 m * sin(inputs.headAngle) + 0.012 m;
    module Geometry.Points.PointXYZ hoseFront1p0;
    hoseFront1p0.x = bx + 0.18 m;
    hoseFront1p0.y = (0 m - 0.215 m);
    hoseFront1p0.z = bz - 0.1 m;
    module Geometry.Points.PointXYZ hoseFront1p1;
    hoseFront1p1.x = bx + 0.1 m;
    hoseFront1p1.y = (0 m - 0.15 m);
    hoseFront1p1.z = bz - 0.17 m;
    module Geometry.Points.PointXYZ hoseFront1p2;
    hoseFront1p2.x = hbx + 0.03 m;
    hoseFront1p2.y = (0 m - 0.07 m);
    hoseFront1p2.z = hbz + 0.03 m;
    module Geometry.Points.PointXYZ hoseFront1p3;
    hoseFront1p3.x = (fx + 0.03 m);
    hoseFront1p3.y = (0 m - 0.075 m);
    hoseFront1p3.z = (az + 0.1 m);
    module Geometry.Points.PointXYZ hoseFront1p4;
    hoseFront1p4.x = (fx + 0.072 m * sin(40 deg));
    hoseFront1p4.y = -0.0695 m;
    hoseFront1p4.z = (az + 0.072 m * cos(40 deg));
    module Geometry.Curves.InterpolatedCurve hoseFront1path;
    hoseFront1path.points = [hoseFront1p0.point, hoseFront1p1.point, hoseFront1p2.point, hoseFront1p3.point, hoseFront1p4.point];
    module Geometry.Solids.PipeAlongCurve hoseFront1pipe;
    hoseFront1pipe.path = hoseFront1path.curve;
    hoseFront1pipe.radius = 0.0025 m;
    module Geometry.Operations.AssignMaterial hoseFront_1;
    hoseFront_1.solid = hoseFront1pipe.solid;
    hoseFront_1.material = "Rubber";
    append hoseFront_1.solid to parts;
    module Geometry.Points.PointXYZ hoseRear2p0;
    hoseRear2p0.x = bx + 0.18 m;
    hoseRear2p0.y = 0.215 m;
    hoseRear2p0.z = bz - 0.1 m;
    module Geometry.Points.PointXYZ hoseRear2p1;
    hoseRear2p1.x = bx + 0.17 m;
    hoseRear2p1.y = 0.16 m;
    hoseRear2p1.z = bz - 0.1 m;
    module Geometry.Points.PointXYZ hoseRear2p2;
    hoseRear2p2.x = bx + 0.06 m;
    hoseRear2p2.y = 0.12 m;
    hoseRear2p2.z = bz - 0.045 m;
    module Geometry.Points.PointXYZ hoseRear2p3;
    hoseRear2p3.x = bx - 0.01 m;
    hoseRear2p3.y = 0.04 m;
    hoseRear2p3.z = bz - 0.005 m;
    module Geometry.Points.PointXYZ hoseRear2p4;
    hoseRear2p4.x = htx - 0.03 m;
    hoseRear2p4.y = 0.03 m;
    hoseRear2p4.z = htz + 0.026 m;
    module Geometry.Points.PointXYZ hoseRear2p5;
    hoseRear2p5.x = stx + 0.07 m;
    hoseRear2p5.y = 0.03 m;
    hoseRear2p5.z = stz + 0.026 m;
    module Geometry.Points.PointXYZ hoseRear2p6;
    hoseRear2p6.x = stx - 0.005 m;
    hoseRear2p6.y = (0 m - 0.032 m);
    hoseRear2p6.z = stz - 0.045 m;
    module Geometry.Points.PointXYZ hoseRear2p7;
    hoseRear2p7.x = (0 m - 0.03 m);
    hoseRear2p7.y = (0 m - 0.06 m);
    hoseRear2p7.z = az + 0.14 m;
    module Geometry.Points.PointXYZ hoseRear2p8;
    hoseRear2p8.x = (0 m - 0.072 m * sin(35 deg));
    hoseRear2p8.y = -0.0695 m;
    hoseRear2p8.z = (az + 0.072 m * cos(35 deg));
    module Geometry.Curves.InterpolatedCurve hoseRear2path;
    hoseRear2path.points = [hoseRear2p0.point, hoseRear2p1.point, hoseRear2p2.point, hoseRear2p3.point, hoseRear2p4.point, hoseRear2p5.point, hoseRear2p6.point, hoseRear2p7.point, hoseRear2p8.point];
    module Geometry.Solids.PipeAlongCurve hoseRear2pipe;
    hoseRear2pipe.path = hoseRear2path.curve;
    hoseRear2pipe.radius = 0.0025 m;
    module Geometry.Operations.AssignMaterial hoseRear_2;
    hoseRear_2.solid = hoseRear2pipe.solid;
    hoseRear_2.material = "Rubber";
    append hoseRear_2.solid to parts;
  }
}
