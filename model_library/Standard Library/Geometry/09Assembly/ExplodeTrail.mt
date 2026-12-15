MT ExplodeTrail {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Trail of an exploded part: the straight line from the middle of the part as designed (solid) to the middle of it exploded (exploded, the output of Exploded view), to show in the 3D view or on a drawing where the part goes back. length is how far it travelled."; useWhen "Draw the straight line connecting the original and exploded positions of a part to show its movement path."; }
  outputs {
    output Line line;
    output Length length;
  }
  parameters {
    parameter Solid solid required;
    parameter Solid exploded required;
  }
  steps {
    operation explodeTrail;
  }
}
