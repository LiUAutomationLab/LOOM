MT FilletFullRound {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Full round fillet: pick a point on the middle face (at), a flat strip between two parallel side faces, and it is rounded away into one half-round tangent to both sides, radius half the strip's width. The strip's two long edges are found as its longest parallel straight edges (the narrowest pair when they tie). Open CASCADE cannot use a face up exactly, so the radius is one ten-millionth short of half the width and a hairline flat remains on the crown. The side faces should be square to the strip and parallel to each other; for other shapes use Fillet."; useWhen "Use it to round a flat strip between two parallel faces into a half-round, where the radius is fixed by the strip's width."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
  }
  algorithm {
    operation filletFullRound;
  }
}
