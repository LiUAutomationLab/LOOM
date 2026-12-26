MT DraftWall {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Gives a curved part the draft it needs to leave a mould. The part stands on its parting plane, whose normal is the way the mould opens. Where the skin leans by angle or more it stays as it is; below that line it becomes a straight wall at the angle, down to the plane, leaving the skin without a crease. Material is added, never taken away. The rim must be one closed line: cut holes after it."; useWhen "Use it on the half of a lofted, swept or freely shaped housing before the wall is made; for flat or conical faces use DraftFaces, to find the line alone use DraftCurve."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter Plane plane required;
    parameter Angle angle domain [0.1 deg,60 deg] default 2 deg;
  }
  steps {
    operation draftWall;
  }
}
