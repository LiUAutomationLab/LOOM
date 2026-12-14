MT Seal {
  // A part of the CokeBottle assembly, drawn at its own origin: the face that sits on the lip is at z = 0, the axis is Z.
  descriptor { role Part; version "0.2"; usage Template; }

  naturalLanguage { summary "The sealing liner under the crown: a thin disc, drawn at its own origin with the face that sits on the lip at z = 0."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.seal.solid;
  }

  configuration {
    parameter Length radius domain [8 mm,16 mm] default 12.2 mm;
    parameter Length thickness domain [0.2 mm,2 mm] default 0.8 mm;
  }

  algorithm {
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    // liner: the half section, revolved
    module Geometry.Sketches.Sketch linerSection;
    linerSection.plane = front.plane;
    linerSection.entities = [
      "point a 0mm 0mm",
      "point b 12.2mm 0mm",
      "point c 12.2mm 0.8mm",
      "point d 0mm 0.8mm",
      "line low a b",
      "line side b c",
      "line under c d",
      "line centreLine d a",
      "axis spin a d",
      "coincident O a", "horizontal low", "vertical side", "horizontal under",
      "dim dx a b #0", "dim dy b c #1"
    ];
    linerSection.dimensions = [inputs.radius, inputs.thickness];
    module Geometry.Solids.RevolveProfile linerTurned;
    linerTurned.profile = linerSection.profile;
    linerTurned.axis = linerSection.axis;
    module Geometry.Operations.AssignMaterial seal;
    seal.solid = linerTurned.solid;
    seal.material = "Polyethylene";
  }
}
