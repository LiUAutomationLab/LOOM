MT Cola {
  // A part of the CokeBottle assembly made from the glass: the glass's inside, a little smaller, filled to a height. It sits where the
  // glass's inside is, so it needs no joint, and it follows any change to the glass's shape.
  descriptor { role Part; version "0.2"; usage Template; }

  naturalLanguage { summary "The cola in the bottle: the glass's inside, a hair smaller so the two do not touch, cut off level at the fill height."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.cola.solid;
  }

  configuration {
    parameter Solid inside required;
    parameter Length fillHeight domain [120 mm,170 mm] default 160 mm;
    parameter Real scale domain [0.95,0.999] default 0.995;   // the liquid drawn this much smaller than the glass's inside, so the two never touch
  }

  algorithm {
    // the headspace above the fill height is taken off the inside
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    module Geometry.Planes.OffsetPlane surface;
    surface.plane = ground.plane; surface.distance = inputs.fillHeight;
    module Geometry.Sketches.Sketch headspaceOutline;
    headspaceOutline.plane = surface.plane;
    headspaceOutline.entities = ["rectangle top centre O 100mm 100mm"];
    module Geometry.Operations.ExtrudeCut filled;
    filled.solid = inputs.inside; filled.profile = headspaceOutline.profile; filled.plane = surface.plane; filled.distance = 100 mm;
    // kept clear of the glass: scaled down a little, the same in every direction, about the centre of the surface, so the surface stays at
    // the fill height and the cola stays a true revolve (an offset of the inside is refused by the kernel where it meets its axis, and a
    // different scale across than along makes the faces free-form, which drawings cannot dimension)
    module Geometry.Points.PointXYZ surfaceCentre;
    surfaceCentre.x = 0 mm; surfaceCentre.y = 0 mm; surfaceCentre.z = inputs.fillHeight;
    module Geometry.Operations.ScaleSolid colaFilled;
    colaFilled.solid = filled.solid; colaFilled.about = [surfaceCentre.point];
    colaFilled.factor = inputs.scale;
    module Geometry.Operations.AssignMaterial cola;
    cola.solid = colaFilled.solid;
    cola.material = "Water #2a1208";
  }
}
