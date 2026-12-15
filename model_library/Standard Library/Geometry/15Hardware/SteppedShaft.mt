MT SteppedShaft {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A shaft from a list of steps: the diameter and the length of each, from the start of the axis on. It can have a bore, chamfered ends, and in the corners between the steps a round or an undercut (DIN 509 form E or F). With a bending moment and a torque it gives two stresses, both together: stress on the plain steps, and peakStress with the notch effect of the corners (DIN 743-2)."; useWhen "Use it to start a shaft; then add a key (KeyJoint), a retaining ring (RingGroove), an O-ring or a spline by a click on its steps."; }
  outputs {
    value Line axis source parameters.axis optional;
    value Solid axisSolid source parameters.axisSolid optional;
    output Solid solid;
    output Length length;
    output Real stress;
    output Real peakStress;
  }
  parameters {
    parameter List<Length> diameters default [20 mm, 30 mm, 25 mm];
    parameter List<Length> lengths default [30 mm, 50 mm, 40 mm];
    parameter Length bore domain [0 m,5 m] default 0 m;
    parameter Length chamfer domain [0 m,0.1 m] default 1 mm;
    parameter Length cornerRadius domain [0 m,0.1 m] default 0 m;
    parameter String undercut domain ["none", "E", "F"] default "none";
    parameter Real bending domain [0,1000000000] default 0;
    parameter Real torque domain [0,1000000000] default 0;
    parameter String material default "Steel";
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  steps {
    operation steppedShaft;
  }
}
