MT InletCasing {
  descriptor { role Part; version "0.1"; usage Template; }
  about { summary "Inlet casing of the GasTurbine in two halves: the bellmouth outside, the bearing housing cone inside, and six streamlined struts that carry one from the other. The cone holds the front journal bearing and the thrust bearing; two paws on the lower half stand on the front supports."; }
  outputs {
    output Solid upper source steps.casing.upper;
    output Solid lower source steps.casing.lower;
    output List<Solid> studs source steps.casing.studs;
  }
  parameters {
    parameter Length strutX default -215 mm;
    parameter Length strutChord domain [100 mm,400 mm] default 230 mm;
    parameter Length pawReach domain [750 mm,1200 mm] default 950 mm;
  }
  steps {
    let List<Solid> addUpper = [];
    let List<Solid> addLower = [];
    // the inner cone, two halves
    let List<Length> coneX = [-640 mm, -600 mm, -200 mm, 60 mm, 172 mm, 172 mm, 40 mm, -160 mm, -440 mm, -440 mm, -640 mm];
    let List<Length> coneR = [225 mm, 258 mm, 280 mm, 296 mm, 297 mm, 272 mm, 240 mm, 218 mm, 218 mm, 204 mm, 204 mm];
    module GasTurbine.Parts.Made.Turned coneUpper(x: coneX, r: coneR, startAngle: 0 deg, sweep: 180 deg);
    module GasTurbine.Parts.Made.Turned coneLower(x: coneX, r: coneR, startAngle: 180 deg, sweep: 180 deg);
    append coneUpper.solid to addUpper;
    append coneLower.solid to addLower;
    // six struts, 30 deg from the split
    module GasTurbine.Parts.Made.Airfoil strut;
    strut.x = inputs.strutX; strut.axialChord = inputs.strutChord; strut.coneIn = -400 mm; strut.coneOut = 0 mm;
    strut.hubIn = 262 mm; strut.hubOut = 276 mm; strut.tipIn = 655 mm; strut.tipOut = 568 mm; strut.meanRadius = 430 mm;
    strut.bladeSpeed = 0; strut.swirlIn = 0; strut.swirlOut = 0; strut.thicknessHub = 0.2; strut.thicknessTip = 0.2; strut.edge = 5 mm; strut.sections = 3;
    module GasTurbine.Parts.Made.RingOf struts(solid: strut.solid, count: 6);
    for each one in struts.upper { append one to addUpper; }
    for each one in struts.lower { append one to addLower; }
    // paws, below the nuts of the split flange
    for each side in [1, -1] {
      module Geometry.Points.PointXYZ corner(x: -190 mm, y: if side == 1 then 575 mm else 0 mm - inputs.pawReach, z: -165 mm);
      module Geometry.Solids.Box paw(corner: corner.point, sizeX: 180 mm, sizeY: inputs.pawReach - 575 mm, sizeZ: 93 mm);
      append paw.solid to addLower;
    }
    module GasTurbine.Parts.Made.SplitCasing casing;
    casing.outerX = [-520 mm, -495 mm, -440 mm, -340 mm, -200 mm, 0 mm, 45 mm, 45 mm, 90 mm];
    casing.outerR = [830 mm, 830 mm, 735 mm, 655 mm, 606 mm, 588 mm, 588 mm, 690 mm, 690 mm];
    casing.innerX = [-520 mm, -500 mm, -450 mm, -350 mm, -200 mm, 0 mm, 90 mm];
    casing.innerR = [805 mm, 775 mm, 700 mm, 622 mm, 573 mm, 554 mm, 551.36 mm];
    casing.splitX = [-340 mm, -200 mm, 45 mm];
    casing.splitR = [750 mm, 700 mm, 665 mm];
    casing.splitWidth = 100 mm; casing.splitPitch = 110 mm;
    casing.ringX = [67.5 mm]; casing.ringR = [648 mm]; casing.ringCount = [40]; casing.ringHole = [33 mm]; casing.ringDepth = [50 mm];
    casing.addUpper = addUpper; casing.addLower = addLower;
  }
}
