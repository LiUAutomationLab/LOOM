MT AnnularSectorProfile {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A ring sector in the plane x = centerX: two true arcs about the centre, at outerRadius and innerRadius from startAngle to endAngle, closed by two straight ends. Angles are measured from +y towards +z. The sweep must be below 360 degrees. points are places along the two arcs (segments + 1 on each, outer arc first); the profile itself does not depend on segments."; useWhen "Use it to create a closed profile for a ring sector with specific inner and outer radii."; }
  outputs {
    output List<Point> points;
    output ClosedProfile profile;
  }
  parameters {
    parameter Length centerX default 0 m;
    parameter Length centerY default 0 m;
    parameter Length centerZ default 0 m;
    parameter Length innerRadius domain [0.001 m,100 m] default 0.9 m;
    parameter Length outerRadius domain [0.001 m,100 m] default 1 m;
    parameter Angle startAngle default 0 deg;
    parameter Angle endAngle default 180 deg;
    parameter Integer segments domain [1,63] default 16;
  }
  steps {
    operation annularSector;
  }
}
