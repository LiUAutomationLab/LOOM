MT AxisNormalToFace {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "An axis standing square out of a face at a picked point, length long, along the face outward normal there (flat or curved faces): a hole axis, a pin, a post. at is the point on the face."; useWhen "Create a line perpendicular to a face at a specific point, for a hole axis or pin."; }
  outputs {
    output Line axis;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Length length domain [0.000001 m,1000 m] default 50 mm;
  }
  steps {
    operation axisNormalToFace;
  }
}
