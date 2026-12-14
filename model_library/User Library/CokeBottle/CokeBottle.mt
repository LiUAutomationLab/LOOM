MT CokeBottle {
  // This file's kind (role) and whether it is reusable (Template).
  descriptor {
    role Assembly;
    version "0.3";
    usage Template;
    hide_construction [
      "sketches",
      "profiles",
      "curves",
      "lines",
      "planes",
      "points"
    ];
  }

  // One plain sentence for the library.
  naturalLanguage { summary "An 8 oz contour glass cola bottle as an assembly of four parts: the fluted Georgia green glass is the base; the cola is made from the glass's inside, filled to a level; the sealing liner sits on the glass's lip and the 21-tooth crown on the liner."; }

  // What comes out: each part where the assembly put it.
  methodSignature {
    values configuration;
    output Solid glass source algorithm.glass.solid;
    output Solid cola source algorithm.cola.solid;
    output Solid seal source algorithm.sealOnLip.solid;
    output Solid crown source algorithm.crownOnSeal.solid;
  }

  // Changeable inputs: the bottle's shape, how full it is and the liner.
  configuration {
    parameter Length lowerBulgeRadius domain [26.5 mm,30 mm] default 28 mm;
    parameter Length waistRadius domain [20.5 mm,24 mm] default 21.8 mm;
    parameter Length upperBulgeRadius domain [25.5 mm,28.5 mm] default 27.5 mm;
    parameter Length wall domain [1.5 mm,3.5 mm] default 2.5 mm;
    parameter Length fillHeight domain [120 mm,170 mm] default 160 mm;
    parameter Length linerThickness domain [0.2 mm,2 mm] default 0.8 mm;
  }

  // Steps: the glass is the base (nothing moves it); the cola is made from its inside; the liner and the crown are drawn at their
  // own origins and placed on the glass's lip by joints, so they follow the glass when its shape changes.
  algorithm {
    // the base part: it stays where it is drawn, and every other part is placed from it
    module CokeBottle.library.Glass glass;
    glass.lowerBulgeRadius = inputs.lowerBulgeRadius;
    glass.waistRadius = inputs.waistRadius;
    glass.upperBulgeRadius = inputs.upperBulgeRadius;
    glass.wall = inputs.wall;

    // made in context: the cola is the glass's inside, filled to the level
    module CokeBottle.library.Cola cola;
    cola.inside = glass.inside;
    cola.fillHeight = inputs.fillHeight;

    // the parts' own origin, where each was drawn
    module Geometry.Points.PointXYZ partOrigin;
    partOrigin.x = 0 mm; partOrigin.y = 0 mm; partOrigin.z = 0 mm;

    // the liner on the lip, the crown on the liner (its roof one liner thickness above the lip)
    module CokeBottle.library.Seal seal;
    seal.thickness = inputs.linerThickness;
    module Geometry.Joints.RigidJoint sealOnLip;
    sealOnLip.solid = seal.solid; sealOnLip.parent = glass.solid;
    sealOnLip.fromPoint = partOrigin.point; sealOnLip.toPoint = glass.lip;
    module CokeBottle.library.Crown crown;
    module Geometry.Joints.RigidJoint crownOnSeal;
    crownOnSeal.solid = crown.solid; crownOnSeal.parent = sealOnLip.solid;
    crownOnSeal.fromPoint = partOrigin.point; crownOnSeal.toPoint = glass.lip; crownOnSeal.offset = inputs.linerThickness;
  }
}
