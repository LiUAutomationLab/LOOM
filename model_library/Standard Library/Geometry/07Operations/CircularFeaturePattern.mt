MT CircularFeaturePattern {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A ring of copies of a feature on its own body: feature is the result of a cut, hole, boss (a Union that added material) or fillet, and it is made count times in all (the feature itself is the first) about the axis line, spread evenly over angle. A full turn (360 deg) puts equal steps all round; a smaller angle puts the last copy at that angle from the first. Cuts cut the turned tool and Hole wizard holes stay real holes with their notes and records. Use it for a bolt circle of holes or notches round a flange; Circular pattern (CircularPattern) copies whole solids instead. skip lists copy numbers to leave out (the feature itself is 0 and stays; the copies are 1 to count - 1 round the axis), for a bolt circle with some holes missing. The output takes the place of the feature's result. axisAt (a click on axisSolid, or on the feature's body when axisSolid is not given) takes the axis from what you click instead of an axis line: a round face (its axis), a circular edge (through its centre, square to it) or a straight edge (along it). A bolt circle round a flange: click the flange's bore or its rim. spacing instance makes angle the angle between neighbouring instances instead of the angle they are spread over (equal, the default). count2 (more than 1) adds instances the other way round the axis (Direction 2, the feature counted as the first), spaced by angle2 in the same way; angle2 0 uses the step of the first direction (symmetric)."; useWhen "Use it to place copies of a feature in a ring around an axis; for a straight row use LinearFeaturePattern."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid feature required;
    parameter Line axis optional;
    parameter Integer count domain [1,512] default 6;
    parameter Angle angle domain [-360 deg,360 deg] default 360 deg;
    parameter List<Integer> skip default [];
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
    parameter String spacing domain ["equal", "instance"] default "equal";
    parameter Integer count2 domain [1,512] default 1;
    parameter Angle angle2 domain [-360 deg,360 deg] default 0 deg;
  }
  algorithm {
    operation circularFeaturePattern;
  }
}
