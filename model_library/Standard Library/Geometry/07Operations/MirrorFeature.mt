MT MirrorFeature {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Mirrors a feature across a plane: feature is the result of a hole, cut, pocket, boss (a Union that added material) or fillet (for example feature = hole1.solid), and the same feature is made on the other side of the plane, on that result. A cut by a tool solid cuts the mirrored tool; a Hole wizard hole is made again as a real hole; any other feature mirrors the material it removed and the material it added. The result of a Mirror feature (or of a feature pattern) can be mirrored again: every feature it stands for is mirrored, so a corner notch mirrored across YZ and then across XZ is on all four corners. Use Mirror features for several features at once; Mirror (MirrorSolid) copies a whole body instead. The output takes the place of the feature's result, so later features read mirror.solid."; useWhen "Use it to duplicate one feature across a plane; for several features at once use MirrorFeatures."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid feature required;
    parameter Plane plane required;
  }
  algorithm {
    operation mirrorFeature;
  }
}
