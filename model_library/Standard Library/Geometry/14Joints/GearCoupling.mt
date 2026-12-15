MT GearCoupling {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  about { summary "Gear coupling: the follower gear (as drawn) turns about its axis line when the driver turns. Bind driverAngle to the same parameter as the driver's joint; the follower turns by ratio times the driver angle, ratio being the driver's teeth over the follower's (20 teeth driving 40 is 0.5). kind external turns it the other way, internal (a ring gear) or belt (a belt or chain) the same way; phase is a fixed turn added to mesh the teeth. angle is the follower's angle, to drive more of the train. Drive joints moves both. driverSolid, the driving gear, reads the ratio from the teeth of the two parts. driverRadius and followerRadius (the two pitch circles; 0 for none) set the ratio from the gears themselves instead of ratio. flip turns the follower the other way. axisAt (a click on axisSolid, or on the follower itself when axisSolid is not given) takes the axis from what you click instead of an axis line: a round face (its axis), a circular edge (through its centre, square to it) or a straight edge (along it); click the follower's bore or shaft."; useWhen "Use it to rotate a follower gear about its axis when a driver turns, using a fixed ratio and phase."; }
  outputs {
    output Solid solid;
    output Angle angle;
  }
  parameters {
    parameter Solid solid required;
    parameter Line axis optional;
    parameter Angle driverAngle domain [-360 deg,360 deg] default 0 deg;
    parameter Real ratio default 1;
    parameter Integer driverTeeth domain [0,10000] default 0;
    parameter Integer followerTeeth domain [0,10000] default 0;
    parameter String kind domain ["external", "internal", "belt"] default "external";
    parameter Angle phase domain [-360 deg,360 deg] default 0 deg;
    parameter Solid driverSolid optional;
    parameter Length driverRadius default 0 m;
    parameter Length followerRadius default 0 m;
    parameter Boolean flip default false;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  steps {
    operation gearCoupling;
  }
}
