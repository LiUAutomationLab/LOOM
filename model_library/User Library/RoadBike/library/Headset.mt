MT Headset {
  // A part of the RoadBike: drawn with the head tube bottom on the origin, z up the steering axis (the head tube runs from z = 0 to headLen).
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "An integrated IS42/28.6 headset for a 1-1/8 in steerer: a crown race under the head tube, two 41.8 mm cartridge bearings (28.6 mm inner race) at the ends of the 41.8 mm head tube bore, a split compression ring and a dust cover on the upper bearing (stack 6 mm above the head tube), and the top cap with its M6 x 30 bolt on top of the stem. Each body is its own solid with its own material (solids). The head tube is bored 41.8 mm."; }

  methodSignature {
    values configuration;
    output List<Solid> solids source algorithm.parts;
  }

  configuration {
    parameter Length headLen domain [0.1 m,0.22 m] default 0.17 m;
    parameter Length spacers domain [0 m,0.04 m] default 0.02 m;
    parameter Length stemHeight domain [0.035 m,0.045 m] default 0.04 m;
  }

  algorithm {
    let Length stack = 0.006 m;
    let Length capZ = inputs.headLen + stack + inputs.spacers + inputs.stemHeight;
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Points.PointXYZ axisLow;
    axisLow.x = 0 m; axisLow.y = 0 m; axisLow.z = -0.1 m;
    module Geometry.Points.PointXYZ axisHigh;
    axisHigh.x = 0 m; axisHigh.y = 0 m; axisHigh.z = 0.5 m;
    module Geometry.Curves.TwoPointLine axis;
    axis.startPoint = axisLow.point; axis.endPoint = axisHigh.point;

    // crown race: on the fork's 28.6 mm crown race seat, just under the lower bearing
    module Geometry.Sketches.Sketch raceSection;
    raceSection.plane = front.plane;
    raceSection.entities = ["point p 14.3mm -2mm", "rectangle r p 6mm 2mm"];
    module Geometry.Solids.RevolveProfile crownRace;
    crownRace.profile = raceSection.profile; crownRace.axis = axis.line; crownRace.angle = 360 deg;

    // bearings: 41.8 mm OD seated in the 41.8 mm head tube bore, inner race 28.6 mm on the steerer, 8 mm high, their outer edges rounded; one at each end of the head tube
    module Geometry.Sketches.Sketch lowerSection;
    lowerSection.plane = front.plane;
    lowerSection.entities = ["point p 14.3mm 0mm", "rectangle r p 6.6mm 8mm round 0.6mm"];
    module Geometry.Solids.RevolveProfile lowerRing;
    lowerRing.profile = lowerSection.profile; lowerRing.axis = axis.line; lowerRing.angle = 360 deg;
    module Geometry.Sketches.Sketch upperSection;
    upperSection.plane = front.plane;
    upperSection.entities = ["point p 14.3mm 162mm", "dim dx O p 14.3mm", "dim dy O p #0", "rectangle r p 6.6mm 8mm round 0.6mm"];
    upperSection.dimensions = [inputs.headLen - 0.008 m];
    module Geometry.Solids.RevolveProfile upperRing;
    upperRing.profile = upperSection.profile; upperRing.axis = axis.line; upperRing.angle = 360 deg;

    // compression ring (a split cone on the steerer, on top of the upper bearing) and the dust cover round it, 6 mm above the head tube
    module Geometry.Sketches.Sketch ringSection;
    ringSection.plane = front.plane;
    ringSection.entities = [
      "point a 14.3mm 170mm", "point b 16.5mm 170mm", "point c 17.5mm 176mm", "point d 14.3mm 176mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d a",
      "dim dx O a 14.3mm", "dim dx O b 16.5mm", "dim dx O c 17.5mm", "dim dx O d 14.3mm",
      "dim dy O a #0", "dim dy O b #0", "dim dy O c #1", "dim dy O d #1"
    ];
    ringSection.dimensions = [inputs.headLen, inputs.headLen + stack];
    module Geometry.Solids.RevolveProfile compressionRing;
    compressionRing.profile = ringSection.profile; compressionRing.axis = axis.line; compressionRing.angle = 360 deg;
    module Geometry.Sketches.Sketch coverSection;
    coverSection.plane = front.plane;
    coverSection.entities = [
      "point a 17.5mm 170mm", "point b 23mm 170mm", "point c 23mm 172mm", "point d 19mm 176mm", "point e 17.5mm 176mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d e", "line l5 e a",
      "dim dx O a 17.5mm", "dim dx O b 23mm", "dim dx O c 23mm", "dim dx O d 19mm", "dim dx O e 17.5mm",
      "dim dy O a #0", "dim dy O b #0", "dim dy O c #1", "dim dy O d #2", "dim dy O e #2"
    ];
    coverSection.dimensions = [inputs.headLen, inputs.headLen + 0.002 m, inputs.headLen + stack];
    module Geometry.Solids.RevolveProfile dustCover;
    dustCover.profile = coverSection.profile; dustCover.axis = axis.line; dustCover.angle = 360 deg;

    // top cap on the stem, drilled for the bolt, and the M6 x 30 socket cap screw into the steerer's star nut
    module Geometry.Sketches.Sketch capSection;
    capSection.plane = front.plane;
    capSection.entities = ["point p 3.2mm 236mm", "dim dx O p 3.2mm", "dim dy O p #0", "rectangle r p 12.8mm 5mm round 1mm"];
    capSection.dimensions = [capZ];
    module Geometry.Solids.RevolveProfile topCapTurned;
    topCapTurned.profile = capSection.profile; topCapTurned.axis = axis.line; topCapTurned.angle = 360 deg;
    module Geometry.Points.PointXYZ boltHead;
    boltHead.x = 0 m; boltHead.y = 0 m; boltHead.z = capZ + 0.005 m;
    module Geometry.Points.PointXYZ boltTip;
    boltTip.x = 0 m; boltTip.y = 0 m; boltTip.z = capZ - 0.05 m;
    module Geometry.Curves.TwoPointLine boltAxis;
    boltAxis.startPoint = boltHead.point; boltAxis.endPoint = boltTip.point;
    module Geometry.Hardware.IsoScrew topCapBolt;
    topCapBolt.size = "M6"; topCapBolt.length = 0.03 m; topCapBolt.axis = boltAxis.line; topCapBolt.material = "Stainless Steel 304";
    module Geometry.Operations.SetProperty topCapTorque;     // the top cap only takes up bearing play: snug, not tight
    topCapTorque.solid = topCapBolt.solid; topCapTorque.name = "Torque"; topCapTorque.value = "2 Nm";

    // materials: steel bearings, aluminium races, ring, cover and cap
    module Geometry.Operations.AssignMaterial race;
    race.solid = crownRace.solid; race.material = "Steel";
    module Geometry.Operations.AssignMaterial lowerBearing;
    lowerBearing.solid = lowerRing.solid; lowerBearing.material = "Steel";
    module Geometry.Operations.AssignMaterial upperBearing;
    upperBearing.solid = upperRing.solid; upperBearing.material = "Steel";
    module Geometry.Operations.AssignMaterial ring;
    ring.solid = compressionRing.solid; ring.material = "Aluminium 6061";
    module Geometry.Operations.AssignMaterial cover;
    cover.solid = dustCover.solid; cover.material = "Aluminium 6061";
    module Geometry.Operations.AssignMaterial topCap;
    topCap.solid = topCapTurned.solid; topCap.material = "Aluminium 6061";
    let List<Solid> parts = [race.solid, lowerBearing.solid, upperBearing.solid, ring.solid, cover.solid, topCap.solid, topCapTorque.solid];
  }
}
