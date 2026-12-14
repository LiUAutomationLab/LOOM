MT OffsetSolid {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Offsets every face of a solid by a distance: positive grows the solid all round (a skin, a clearance, a coating, a mould cavity), negative shrinks it. corners round keeps convex corners rounded with the offset as radius; sharp extends the faces until they meet."; useWhen "Use it to grow or shrink a solid uniformly by a distance, unlike OffsetFace which moves only selected faces."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Length distance domain [-1000 m,1000 m] default 2 mm;
    parameter String corners domain ["round", "sharp"] default "round";
  }
  algorithm {
    operation offsetSolid;
  }
}
