MT FastenerAssortment {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Loose fasteners for the small bins of a tool box, lying on the plane z = 0: four M8 x 30 hex bolts, six M8 nuts, a stack of four M8 washers with three loose ones beside it, and five M6 x 20 socket head screws. Each kind is one standard part (ISO bolt, nut, washer, screw; the bolt has its real thread, the small screws a plain shank to keep the model light) scattered by a loop over lists of positions and angles (PlaceSolid). Every list fills the area 0..105 mm in X and 0..55 mm in Y, so a caller moves each list into its own bin."; }
  methodSignature {
    output List<Solid> bolts source algorithm.bolts;
    output List<Solid> nuts source algorithm.nuts;
    output List<Solid> washers source algorithm.washers;
    output List<Solid> screws source algorithm.screws;
  }
  configuration {
  }
  algorithm {
    // bolt: lying along +Y through the origin, a flat of the head down
    module ToolBox.library.TbRod boltLine;
    boltLine.x1 = 0 mm; boltLine.y1 = -12 mm; boltLine.z1 = 6.55 mm;
    boltLine.x2 = 0 mm; boltLine.y2 = 18 mm; boltLine.z2 = 6.55 mm;
    module Geometry.Hardware.IsoHexBolt bolt;
    bolt.size = "M8";
    bolt.length = 30 mm;
    bolt.axis = boltLine.axis;
    bolt.detail = "modeled";
    bolt.material = "Steel #a9b0b8";
    let List<Length> boltX = [16 mm, 39 mm, 63 mm, 88 mm];
    let List<Length> boltY = [26 mm, 30 mm, 25 mm, 29 mm];
    let List<Angle> boltTurn = [8 deg, 172 deg, -14 deg, 186 deg];
    let List<Solid> bolts = [];
    for each i in range(4) {
      module Geometry.Operations.PlaceSolid placedBolt;
      placedBolt.solid = bolt.solid;
      placedBolt.angle = boltTurn[i];
      placedBolt.dx = boltX[i];
      placedBolt.dy = boltY[i];
      append placedBolt.solid to bolts;
    }

    // nut: lying flat on the origin
    module ToolBox.library.TbRod upLine;
    upLine.x1 = 0 mm; upLine.y1 = 0 mm; upLine.z1 = 0 mm;
    upLine.x2 = 0 mm; upLine.y2 = 0 mm; upLine.z2 = 10 mm;
    module Geometry.Hardware.IsoNut nut;
    nut.size = "M8"; nut.axis = upLine.axis; nut.material = "Steel #a9b0b8";
    let List<Length> nutX = [13 mm, 34 mm, 57 mm, 80 mm, 94 mm, 57 mm];
    let List<Length> nutY = [14 mm, 38 mm, 15 mm, 40 mm, 14 mm, 15 mm];
    let List<Length> nutZ = [0 mm, 0 mm, 0 mm, 0 mm, 0 mm, 6.85 mm];
    let List<Angle> nutTurn = [10 deg, 25 deg, -8 deg, 17 deg, 40 deg, 22 deg];
    let List<Solid> nuts = [];
    for each i in range(6) {
      module Geometry.Operations.PlaceSolid placedNut;
      placedNut.solid = nut.solid;
      placedNut.angle = nutTurn[i];
      placedNut.dx = nutX[i];
      placedNut.dy = nutY[i];
      placedNut.dz = nutZ[i];
      append placedNut.solid to nuts;
    }

    // washers: a stack of four and three loose
    module Geometry.Hardware.IsoWasher washer;
    washer.size = "M8"; washer.axis = upLine.axis; washer.material = "Steel #a9b0b8";
    let List<Length> washerX = [22 mm, 22 mm, 22 mm, 22 mm, 50 mm, 72 mm, 90 mm];
    let List<Length> washerY = [30 mm, 30 mm, 30 mm, 30 mm, 18 mm, 38 mm, 16 mm];
    let List<Length> washerZ = [0 mm, 1.65 mm, 3.3 mm, 4.95 mm, 0 mm, 0 mm, 0 mm];
    let List<Solid> washers = [];
    for each i in range(7) {
      module Geometry.Operations.PlaceSolid placedWasher;
      placedWasher.solid = washer.solid;
      placedWasher.dx = washerX[i];
      placedWasher.dy = washerY[i];
      placedWasher.dz = washerZ[i];
      append placedWasher.solid to washers;
    }

    // socket head screw: lying along +Y, resting on its head
    module ToolBox.library.TbRod screwLine;
    screwLine.x1 = 0 mm; screwLine.y1 = -8 mm; screwLine.z1 = 5.05 mm;
    screwLine.x2 = 0 mm; screwLine.y2 = 12 mm; screwLine.z2 = 5.05 mm;
    module Geometry.Hardware.IsoScrew screw;
    screw.size = "M6";
    screw.length = 20 mm;
    screw.axis = screwLine.axis;
    screw.material = "Steel 4140 #26282b";
    let List<Length> screwX = [12 mm, 30 mm, 49 mm, 70 mm, 91 mm];
    let List<Length> screwY = [22 mm, 30 mm, 24 mm, 31 mm, 25 mm];
    let List<Angle> screwTurn = [-10 deg, 190 deg, 12 deg, 175 deg, -20 deg];
    let List<Solid> screws = [];
    for each i in range(5) {
      module Geometry.Operations.PlaceSolid placedScrew;
      placedScrew.solid = screw.solid;
      placedScrew.angle = screwTurn[i];
      placedScrew.dx = screwX[i];
      placedScrew.dy = screwY[i];
      append placedScrew.solid to screws;
    }
  }
}
