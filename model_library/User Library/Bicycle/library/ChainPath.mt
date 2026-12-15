MT ChainPath {
  descriptor { generatedBy "tools/models/gen_bicycle.py"; version "0.1"; usage Template; }
  about { summary "Pin centres of a 112-pitch bicycle chain, computed from the frame parameters it reads: chainring top to cassette cog top, a wrap on the cog, the two derailleur jockey wheels, the lower run and the chainring wrap. The first pin is repeated at the end so every pitch has a successor."; }
  outputs {
    output List<Point> pins source steps.pins;
  }
  parameters {
    parameter Length wheelR domain [0.2 m,0.45 m] default 0.34 m;
    parameter Length bbX domain [0.3 m,0.6 m] default 0.41 m;
    parameter Length bbDrop domain [0 m,0.15 m] default 0.07 m;
  }
  steps {
    let Length az = inputs.wheelR;
    let Length bbx = inputs.bbX;
    let Length bbz = inputs.wheelR - inputs.bbDrop;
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
