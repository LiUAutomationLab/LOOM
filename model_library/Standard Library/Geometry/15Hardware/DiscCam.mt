MT DiscCam {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A disc cam from a table: angles and lifts list where the follower has to stand, and the outline is worked out for the follower that rides on it (roller, knife or flat), so the follower moves as the table says. Between two rows it moves by law: cycloidal starts and stops without a jolt, harmonic is gentler in the middle, straight keeps one speed. A roller that is too big is refused; a pressure angle over 30 degrees is reported."; useWhen "Use it to make the cam; CamFollower then moves the follower along it."; }
  outputs {
    value Line axis source parameters.axis optional;
    value Solid axisSolid source parameters.axisSolid optional;
    output Solid solid;
  }
  parameters {
    parameter List<Angle> angles default [0 deg, 120 deg, 180 deg, 300 deg];
    parameter List<Length> lifts default [0 mm, 10 mm, 10 mm, 0 mm];
    parameter String law domain ["cycloidal", "harmonic", "straight"] default "cycloidal";
    parameter Length baseRadius domain [0.0001 m,5 m] default 20 mm;
    parameter String follower domain ["roller", "knife", "flat"] default "roller";
    parameter Length rollerRadius domain [0.0001 m,1 m] default 5 mm;
    parameter Length width domain [0.0001 m,1 m] default 10 mm;
    parameter Length bore domain [0 m,5 m] default 0 m;
    parameter Angle angle default 0 deg;
    parameter String material default "Steel";
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  steps {
    operation discCam;
  }
}
