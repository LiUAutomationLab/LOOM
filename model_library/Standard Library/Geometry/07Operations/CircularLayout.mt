MT CircularLayout {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The axis and the angles of a circular pattern (Circular pattern uses it): the axis line given, or the axis of a round face or edge picked on solid (at); count angles spread over angle (spacing spread; a full 360 degrees spreads them round the ring) or angle apart (spacing step); alignment left puts the original first, centre in the middle and right last; reverse turns them all the other way."; }
  methodSignature {
    value Line axis source configuration.axis optional;
    value Solid solid source configuration.solid optional;
    value List<Point> at source configuration.at;
    value Integer count source configuration.count;
    value Angle angle source configuration.angle;
    value String spacing source configuration.spacing;
    value String alignment source configuration.alignment;
    value Boolean reverse source configuration.reverse;
    output Line axis;
    output List<Angle> angles;
  }
  configuration {
    parameter Line axis optional;
    parameter Solid solid optional;
    parameter List<Point> at default [];
    parameter Integer count domain [1,512] default 6;
    parameter Angle angle domain [0.001 deg,360 deg] default 360 deg;
    parameter String spacing domain ["spread", "step"] default "spread";
    parameter String alignment domain ["left", "centre", "right"] default "left";
    parameter Boolean reverse default false;
  }
  algorithm {
    operation circularLayout;
  }
}
