MT GroundSolid {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Ground one part: moves solid by the inverse of the moves (joints, mates, places) the grounded part was given last, so the grounded part goes back to where it was drawn and this part keeps its place relative to it. Ground does it for a whole list."; useWhen "Use it to move a solid back to its drawn position after the grounded part it was attached to has moved."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Solid grounded required;
  }
  algorithm {
    operation groundMove;
  }
}
