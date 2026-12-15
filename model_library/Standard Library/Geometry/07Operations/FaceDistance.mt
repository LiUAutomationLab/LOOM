MT FaceDistance {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A size between two parallel flat faces of a part: the second face moves until it is the typed distance from the first. For an imported body, whose sizes cannot be typed."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> fromAt required;
    parameter List<Point> at required;
    parameter Length distance required;
  }
  steps {
    operation faceDistance;
  }
}
