MT CamFollower {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Cam and follower: the cam (as drawn at angle 0) turns about camAxis by camAngle; the follower (solid, as drawn touching the cam) slides along its line follower (drawn from inside the cam outward, through the point it touches) so it keeps touching the cam. lift is how far it moved from where it is drawn. Turn the cam itself with its own joint (As-built revolute) bound to the same angle. followerType knife (the default) touches the cam with a point on its line; roller rides on it with a wheel of followerRadius centred on the line; flat rests a face square to the line on it (followerRadius is half the face width: the cam must touch it within that). flip makes the follower come from the other end of its line. axisAt (a click on axisSolid, or on the cam when axisSolid is not given) takes camAxis from what you click instead of an axis line: a round face (its axis), a circular edge (through its centre, square to it) or a straight edge (along it); click the cam's bore or its shaft. followerAt (a click on the follower solid) takes the follower line from the follower's own axis instead of a drawn line: click its round face or a straight edge along it; the line starts where it comes nearest the cam axis and points away from the cam."; useWhen "Use it when a cam rotates about an axis and a follower slides along a line, driven by the cam's profile."; }
  methodSignature {
    value Solid solid source configuration.solid;
    value Solid cam source configuration.cam optional;
    value ClosedProfile profile source configuration.profile optional;
    value List<Curve> curves source configuration.curves;
    value List<Point> camAt source configuration.camAt;
    value Line camAxis source configuration.camAxis optional;
    value Angle camAngle source configuration.camAngle;
    value Line follower source configuration.follower optional;
    value List<Point> followerAt source configuration.followerAt;
    value String followerType source configuration.followerType;
    value Length followerRadius source configuration.followerRadius;
    value Boolean flip source configuration.flip;
    value Solid axisSolid source configuration.axisSolid optional;
    value List<Point> axisAt source configuration.axisAt;
    output Solid solid;
    output Length lift;
  }
  configuration {
    parameter Solid solid required;
    parameter Solid cam optional;
    parameter ClosedProfile profile optional;
    parameter List<Curve> curves default [];
    parameter List<Point> camAt default [];
    parameter Line camAxis optional;
    parameter Angle camAngle domain [-360 deg,360 deg] default 0 deg;
    parameter Line follower optional;
    parameter List<Point> followerAt default [];
    parameter String followerType domain ["knife", "roller", "flat"] default "knife";
    parameter Length followerRadius default 0 m;
    parameter Boolean flip default false;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  algorithm {
    operation camFollower;
  }
}
