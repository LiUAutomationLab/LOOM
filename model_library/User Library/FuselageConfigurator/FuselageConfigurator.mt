MT FuselageConfigurator {
  descriptor { version "0.2"; usage Instance; }
  naturalLanguage { summary "Parametric fuselage barrel: frames at the fewest equal stations under a maximum pitch, each with a floor beam and stanchions; stringers around the skin that stop at the window belt; one window per bay on both sides, except in the end bays; a lofted skin. It starts at startX and runs along +x (direction 1) or -x (direction -1); with details false only the skin is made."; }
  methodSignature {
    value Length length source configuration.length;
    value Length radius source configuration.radius;
    value Length maxFramePitch source configuration.maxFramePitch;
    value Length frameDepth source configuration.frameDepth;
    value Length frameThickness source configuration.frameThickness;
    value Length floorZ source configuration.floorZ;
    value Integer stanchionCount source configuration.stanchionCount;
    value Integer stringerCount source configuration.stringerCount;
    value Length stringerRadius source configuration.stringerRadius;
    value Angle beltAngle source configuration.beltAngle;
    value Length windowWidth source configuration.windowWidth;
    value Length windowHeight source configuration.windowHeight;
    value Integer windowEndBays source configuration.windowEndBays;
    value Length startX source configuration.startX;
    value Real direction source configuration.direction;
    value Boolean details source configuration.details;
    output Surface skin source algorithm.skin.surface;
    output List<Solid> frames source algorithm.framePlates;
    output List<Solid> floorBeams source algorithm.floorBeams;
    output List<Solid> stanchions source algorithm.flatStanchions.items;
    output List<Solid> stringers source algorithm.stringers.solids;
    output List<Solid> windows source algorithm.windows;
    output Integer frameCount source algorithm.frameCount;
    output Integer stringerKept source algorithm.stringerKept;
  }
  configuration {
    parameter Length length domain [1 m,60 m] default 10 m;
    parameter Length radius domain [0.3 m,5 m] default 1.5 m;
    parameter Length maxFramePitch domain [0.2 m,2 m] default 0.6 m;
    parameter Length frameDepth domain [0.02 m,0.5 m] default 0.1 m;
    parameter Length frameThickness domain [0.005 m,0.1 m] default 0.03 m;
    parameter Length floorZ domain [-4 m,-0.05 m] default -0.5 m;
    parameter Integer stanchionCount domain [0,8] default 2;
    parameter Integer stringerCount domain [4,60] default 24;
    parameter Length stringerRadius domain [0.005 m,0.1 m] default 0.015 m;
    parameter Angle beltAngle domain [-30 deg,45 deg] default 10 deg;
    parameter Length windowWidth domain [0.05 m,1.5 m] default 0.25 m;
    parameter Length windowHeight domain [0.05 m,1.5 m] default 0.35 m;
    parameter Integer windowEndBays domain [0,10] default 2;
    parameter Length startX default 0 m;
    parameter Real direction domain [-1,1] default 1;
    parameter Boolean details default true;
  }
  algorithm {
    // x runs from startX forward (direction 1) or aft (direction -1, the axes of the wing, tails and nacelles).
    check inputs.direction * inputs.direction == 1;
    // Frames: the fewest equal bays that keep the pitch at or below maxFramePitch.
    module Collections.Math.DivisionsForMaxSpacing bays;
    bays.length = inputs.length; bays.maxSpacing = inputs.maxFramePitch; bays.maxDivisions = 60;
    let Integer frameCount = algorithm.bays.divisions + 1;
    let List<Solid> framePlates = [];
    let List<Solid> floorBeams = [];
    let List<List<Solid>> stanchionRows = [];
    // Details only: frames, floor beams and stanchions.
    if inputs.details {
      for each i in range(algorithm.frameCount) {
        module FuselageConfigurator.library.FuselageFrame frame;
        frame.station = inputs.startX + inputs.direction * i * algorithm.bays.spacing;
        frame.radius = inputs.radius; frame.frameDepth = inputs.frameDepth; frame.frameThickness = inputs.frameThickness;
        frame.floorZ = inputs.floorZ; frame.stanchionCount = inputs.stanchionCount;
        append frame.upperPlate to framePlates;
        append frame.lowerPlate to framePlates;
        append frame.floorBeam to floorBeams;
        append frame.stanchions to stanchionRows;
      }
    }
    module Collections.Lists.Flatten<Solid> flatStanchions;
    flatStanchions.rows = algorithm.stanchionRows;
    // Stringers: evenly spaced around the skin, skipped where they would cross the window belt.
    let Angle beltHalf = (inputs.windowHeight / 2 + inputs.stringerRadius) / inputs.radius * 1 rad;
    let Length stringerRing = inputs.radius - inputs.stringerRadius;
    let List<Line> stringerAxes = [];
    if inputs.details {
      for each j in range(inputs.stringerCount) {
        let Angle a = j * 360 deg / inputs.stringerCount;
        let Boolean rightBelt = a > inputs.beltAngle - beltHalf and a < inputs.beltAngle + beltHalf;
        let Boolean leftBelt = a > 180 deg - inputs.beltAngle - beltHalf and a < 180 deg - inputs.beltAngle + beltHalf;
        if not (rightBelt or leftBelt) {
          module Geometry.Points.PointXYZ aft;
          module Geometry.Points.PointXYZ fore;
          module Geometry.Curves.TwoPointLine stringerAxis;
          aft.x = inputs.startX; aft.y = stringerRing * cos(a); aft.z = stringerRing * sin(a);
          fore.x = inputs.startX + inputs.direction * inputs.length; fore.y = stringerRing * cos(a); fore.z = stringerRing * sin(a);
          stringerAxis.startPoint = aft.point; stringerAxis.endPoint = fore.point;
          append stringerAxis.line to stringerAxes;
        }
      }
    }
    let Integer stringerKept = count(algorithm.stringerAxes);
    module Geometry.Solids.CylindersAlongLines stringers;
    stringers.axes = algorithm.stringerAxes; stringers.radius = inputs.stringerRadius;
    // Windows: one per bay and side, centred in the bay, except windowEndBays at each end.
    check inputs.windowWidth < algorithm.bays.spacing - inputs.frameThickness;
    let List<Solid> windows = [];
    if inputs.details {
      for each b in range(inputs.windowEndBays, algorithm.bays.divisions - inputs.windowEndBays) {
        for each side in [1, -1] {
          module FuselageConfigurator.library.FuselageWindow window;
          window.station = inputs.startX + inputs.direction * (b + 0.5) * algorithm.bays.spacing;
          window.side = side; window.radius = inputs.radius; window.beltAngle = inputs.beltAngle;
          window.width = inputs.windowWidth; window.height = inputs.windowHeight;
          append window.pane to windows;
        }
      }
    }
    // Skin: a loft through the two end circles.
    module Geometry.Points.PointXYZ aftCentre;
    module Geometry.Points.PointXYZ foreCentre;
    module Geometry.Planes.PlaneThroughPointNormal aftPlane;
    module Geometry.Planes.PlaneThroughPointNormal forePlane;
    module Geometry.Profiles.CircleProfile aftCircle;
    module Geometry.Profiles.CircleProfile foreCircle;
    module Geometry.Operations.LoftSurface skin;
    aftCentre.x = inputs.startX;
    foreCentre.x = inputs.startX + inputs.direction * inputs.length;
    aftPlane.point = aftCentre.point; aftPlane.nx = 1; aftPlane.ny = 0; aftPlane.nz = 0;
    forePlane.point = foreCentre.point; forePlane.nx = 1; forePlane.ny = 0; forePlane.nz = 0;
    aftCircle.centerPoint = aftCentre.point; aftCircle.plane = aftPlane.plane; aftCircle.radius = inputs.radius;
    foreCircle.centerPoint = foreCentre.point; foreCircle.plane = forePlane.plane; foreCircle.radius = inputs.radius;
    skin.profiles = [aftCircle.profile, foreCircle.profile];
  }
}
