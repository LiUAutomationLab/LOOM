MT WrapOnFace {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Wrap a closed profile round a cylinder or a cone face at its true lengths and raise it on the face (mode emboss) or cut it into the face (mode engrave). Unlike Emboss and Engrave with wrap, it has no quarter-turn limit: the outline goes as far round the face as it reaches (less than all the way), and a cone unrolls to a sector so lettering on a tapered face keeps its lengths. at is a point on the round face (pick it in the 3D view); the profile is drawn on a plane touching the face, its up direction running along the face (the cylinder axis, or the cone's generator). height is how far it stands proud or how deep it is cut, along the face normal. Inner loops (holes, the insides of letters) are kept. On a smooth free-form face the pick anchors the centre of the profile. The wrap traces shortest local surface paths from that centre: radial lengths are preserved and the outline follows the curvature. Keep the outline within the selected face."; useWhen "Use it to wrap a profile around a cylinder or cone face at true lengths, raising or cutting it."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter ClosedProfile profile required;
    parameter List<Point> at required;
    parameter Length height domain [0.000001 m,1000 m] default 1 mm;
    parameter String mode domain ["emboss", "engrave"] default "emboss";
  }
  algorithm {
    operation wrapOnFace;
  }
}
