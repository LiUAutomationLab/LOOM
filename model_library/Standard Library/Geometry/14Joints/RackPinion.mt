MT RackPinion {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Couples a rack and a pinion: the rack slides by the pinion radius times the turn angle (or the pinion turns as the rack slides)."; useWhen "Use it to link a sliding rack and a turning pinion so one motion drives the other."; }
  methodSignature {
    values configuration;
    output Solid solid;
    output Length offset;
    output Angle angle;
  }
  configuration {
    parameter Solid solid required;
    parameter Line axis optional;
    parameter String drive domain ["pinion", "rack"] default "pinion";
    parameter Angle driverAngle domain [-360 deg,360 deg] default 0 deg;
    parameter Length driverOffset default 0 m;
    parameter Length radius default 20 mm;
    parameter List<Profile> pitchCircle default [];
    parameter Boolean reverse default false;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  algorithm {
    operation rackPinion;
  }
}
