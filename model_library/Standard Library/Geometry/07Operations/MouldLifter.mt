MT MouldLifter {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A lifter for an undercut on the inside of a moulded part, such as the catch of a snap hook. Click the mould half inside the part, the part, the parting plane, then the undercut, on any face of it. The steel over it comes out of the half as a slanted bar. Pushed up with the part, the bar moves away from the wall until the part is free; it tells the least stroke. The app looks for the way it can go and refuses when the part stands in the way. No rod or guide is made."; useWhen "Use it after Shut-offs or Core and cavity, when a catch on the inside keeps the part on the core. For a hole in the side use Side core."; }
  outputs {
    output Solid half;
    output Solid lifter;
    output Length stroke;
  }
  parameters {
    parameter Solid half required;
    parameter Solid part required;
    parameter Plane plane required;
    parameter List<Point> at required;
    parameter Length thickness domain [0.0005 m,1 m] default 6 mm;
    parameter Angle angle domain [3 deg,20 deg] default 8 deg;
  }
  steps {
    operation mouldLifter;
  }
}
