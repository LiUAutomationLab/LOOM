MT MirrorFeatures {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Mirrors several features across a plane at once: features lists the results of features made one after the other on the same body (for example features = [notch.solid, boss.solid, hole1.solid]), and each of them is made again on the other side of the plane, on the latest of them. Cuts cut the mirrored tool, Hole wizard holes stay real holes, bosses and fillets mirror the material they added or removed; a mirrored or patterned feature in the list brings all its copies. The features must all lead to the last one (each made on an earlier one's result). The output takes the place of the latest result."; useWhen "Use it to mirror several features across a plane at once; for a single feature use MirrorFeature."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter List<Solid> features required;
    parameter Plane plane required;
  }
  steps {
    operation mirrorFeatures;
  }
}
