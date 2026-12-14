MT OffsetFace {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Offset face: the faces at names (points on them; pick them in the 3D view) move by distance along their outward normals, positive adding material and negative taking it away, while every other face stays where it is and the neighbours extend or trim to meet (Open CASCADE BRepOffset_MakeOffset with an offset per face). Unlike Press pull it works on curved faces: a bore wall offset by -1 mm makes the hole 2 mm wider, a boss offset by +1 mm makes it 2 mm fatter. heal false leaves the neighbouring faces as they are: each picked flat face is thickened on its own (a slab added, or cut for a negative distance) instead of the neighbours being extended or trimmed to meet it (curved faces need heal on)."; useWhen "Use it to move specific faces along their normals to add or remove material, unlike OffsetSolid which moves every face."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Length distance domain [-10 m,10 m] default 1 mm;
    parameter Boolean heal default true;
  }
  algorithm {
    operation offsetFaces;
  }
}
