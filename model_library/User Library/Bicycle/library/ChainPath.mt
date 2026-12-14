MT ChainPath {
  descriptor { generatedBy "tools/models/gen_bicycle.py"; version "0.1"; usage Template; }
  naturalLanguage { summary "Pin centres of a 112-pitch bicycle chain, computed from the shared frame parameters: chainring top to cassette cog top, a wrap on the cog, the two derailleur jockey wheels, the lower run and the chainring wrap. The first pin is repeated at the end so every pitch has a successor."; }
  methodSignature {
    values configuration;
    output List<Point> pins source algorithm.pins;
  }
  configuration {
    parameter Length wheelbase domain [0.8 m,1.3 m] default 1.00 m;
    parameter Length wheelR domain [0.2 m,0.45 m] default 0.34 m;
    parameter Length bbX domain [0.3 m,0.6 m] default 0.41 m;
    parameter Length bbDrop domain [0 m,0.15 m] default 0.07 m;
    parameter Length seatLen domain [0.35 m,0.75 m] default 0.56 m;
    parameter Angle seatAngle domain [60 deg,85 deg] default 73.5 deg;
    parameter Length headTopX domain [0.6 m,1.1 m] default 0.795 m;
    parameter Length headTopZ domain [0.6 m,1.0 m] default 0.855 m;
    parameter Angle headAngle domain [60 deg,85 deg] default 73 deg;
    parameter Length headLen domain [0.08 m,0.3 m] default 0.17 m;
    parameter Length crankLen domain [0.14 m,0.2 m] default 0.1725 m;
    parameter Angle crankAngle domain [-90 deg,90 deg] default -25 deg;
  }
  algorithm {
    let Length az = inputs.wheelR;
    let Length fx = inputs.wheelbase;
    let Length bbx = inputs.bbX;
    let Length bbz = inputs.wheelR - inputs.bbDrop;
    let Length stx = inputs.bbX - inputs.seatLen * cos(inputs.seatAngle);
    let Length stz = inputs.wheelR - inputs.bbDrop + inputs.seatLen * sin(inputs.seatAngle);
    let Length htx = inputs.headTopX;
    let Length htz = inputs.headTopZ;
    let Length hbx = inputs.headTopX + inputs.headLen * cos(inputs.headAngle);
    let Length hbz = inputs.headTopZ - inputs.headLen * sin(inputs.headAngle);
    let Length rr = 0.1011 m;
    let Length rc = 0.0384 m;
    let Length cy = 0.0473 m;
    let Length cogX = 0 m;
    let Length rj = 0.0202 m;
    let Length j1x = 0 m - 0.004 m;
    let Length j1z = az - 0.07 m;
    let Length j2x = 0 m - 0.0123 m;
    let Length j2z = az - 0.12 m;
    // Pin centres around the loop: chainring top -> cog top, cog wrap, upper jockey (front), lower jockey (rear), lower run, chainring wrap.
    let List<Point> pins = [];
    for each k in range(32) {
      module Geometry.Points.PointXYZ pinUp;
      let Real f = k * 0.03125;
      pinUp.x = bbx + (cogX - bbx) * f; pinUp.y = cy; pinUp.z = bbz + rr + (az + rc - bbz - rr) * f;
      append pinUp.point to pins;
    }
    for each j in range(10) {
      module Geometry.Points.PointXYZ pinCog;
      let Angle t = 90 deg + j * 18.947368 deg;
      pinCog.x = cogX + rc * cos(t); pinCog.y = cy; pinCog.z = az + rc * sin(t);
      append pinCog.point to pins;
    }
    for each j in range(6) {
      module Geometry.Points.PointXYZ pinJ1;
      let Angle t = 90 deg - j * 36 deg;
      pinJ1.x = j1x + rj * cos(t); pinJ1.y = cy; pinJ1.z = j1z + rj * sin(t);
      append pinJ1.point to pins;
    }
    for each j in range(6) {
      module Geometry.Points.PointXYZ pinJ2;
      let Angle t = 90 deg + j * 36 deg;
      pinJ2.x = j2x + rj * cos(t); pinJ2.y = cy; pinJ2.z = j2z + rj * sin(t);
      append pinJ2.point to pins;
    }
    for each k in range(33) {
      module Geometry.Points.PointXYZ pinLow;
      let Real f = (k + 1) * 0.0294118;
      pinLow.x = j2x + (bbx - j2x) * f; pinLow.y = cy; pinLow.z = (j2z - rj) + ((bbz - rr) - (j2z - rj)) * f;
      append pinLow.point to pins;
    }
    for each j in range(25) {
      module Geometry.Points.PointXYZ pinRing;
      let Angle t = j * 7.2 deg - 90 deg;
      pinRing.x = bbx + rr * cos(t); pinRing.y = cy; pinRing.z = bbz + rr * sin(t);
      append pinRing.point to pins;
    }
    append pins[0] to pins;
  }
}
