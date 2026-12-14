MT MotionLink {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Motion link: ties one joint value to another. Bind driverAngle (or driverLength) to the driving parameter; angle is ratio times driverAngle plus offsetAngle, and length is ratio times driverLength plus perRadian times driverAngle (in radians) plus offsetLength. Bind the follower joint angle or offset to them: Drive joints then moves both. perRadian ties a length to an angle (a pitch radius: 20 mm per radian)."; useWhen "Use it to link one joint's angle or length to another's, applying a ratio or offset between them."; }
  methodSignature {
    values configuration;
    output Angle angle source algorithm.linkedAngle;
    output Length length source algorithm.linkedLength;
  }
  configuration {
    parameter Angle driverAngle domain [-360 deg,360 deg] default 0 deg;
    parameter Length driverLength default 0 m;
    parameter Real ratio default 1;
    parameter Length perRadian default 0 m;
    parameter Angle offsetAngle domain [-360 deg,360 deg] default 0 deg;
    parameter Length offsetLength default 0 m;
  }
  algorithm {
    let Angle linkedAngle = inputs.driverAngle * inputs.ratio + inputs.offsetAngle;
    let Length linkedLength = inputs.driverLength * inputs.ratio + inputs.perRadian * (inputs.driverAngle / 1 rad) + inputs.offsetLength;
  }
}
