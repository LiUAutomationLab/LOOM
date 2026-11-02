MT NoseConfigurator {
  descriptor { usage Instance; }
  naturalLanguage { summary "Nose and forward cabin section: a smooth nose skin from a blended ellipse-parabola law with droop, a straight cabin part, frames with floor beams and stanchions from the cabin joint up to the forward pressure bulkhead, stringer segments between frames that leave the windshield and the window belt clear, cabin windows and a faceted windshield. Reuses the FuselageConfigurator frame and window templates. direction -1 builds it along -x from startX; with details false only the skins, the tip and the windshield are made."; }
  methodSignature {
    value Length startX source configuration.startX;
    value Length radius source configuration.radius;
    value Length noseLength source configuration.noseLength;
    value Real bluntness source configuration.bluntness;
    value Length droop source configuration.droop;
    value Length cabinLength source configuration.cabinLength;
    value Integer noseSections source configuration.noseSections;
    value Real bulkheadFraction source configuration.bulkheadFraction;
    value Length maxFramePitch source configuration.maxFramePitch;
    value Length frameDepth source configuration.frameDepth;
    value Length frameThickness source configuration.frameThickness;
    value Length floorZ source configuration.floorZ;
    value Integer stanchionCount source configuration.stanchionCount;
    value Integer stringerCount source configuration.stringerCount;
    value Length stringerRadius source configuration.stringerRadius;
    value Real windshieldFore source configuration.windshieldFore;
    value Real windshieldAft source configuration.windshieldAft;
    value Angle windshieldLow source configuration.windshieldLow;
    value Angle windshieldHigh source configuration.windshieldHigh;
    value Integer panesPerSide source configuration.panesPerSide;
    value Length paneThickness source configuration.paneThickness;
    value Angle beltAngle source configuration.beltAngle;
    value Length windowWidth source configuration.windowWidth;
    value Length windowHeight source configuration.windowHeight;
    value Real direction source configuration.direction;
    value Boolean details source configuration.details;
    output Surface noseSkin source algorithm.noseSkin.surface;
    output Surface cabinSkin source algorithm.cabinSkin.surface;
    output Solid noseTip source algorithm.noseTip.solid;
    output List<Solid> frames source algorithm.framePlates;
    output List<Solid> bulkhead source algorithm.bulkheadPlates;
    output List<Solid> floorBeams source algorithm.floorBeams;
    output List<Solid> stanchions source algorithm.flatStanchions.items;
    output List<Solid> stringers source algorithm.stringers.solids;
    output List<Solid> windows source algorithm.windows;
    output List<Solid> windshield source algorithm.windshield;
    output Integer frameCount source algorithm.frameCount;
    output Integer stringerSegments source algorithm.stringerSegments;
  }
  configuration {
    parameter Length startX default 0 m;
    parameter Length radius domain [0.5 m,5 m] default 1.5 m;
    parameter Length noseLength domain [1 m,20 m] default 4 m;
    parameter Real bluntness domain [0,1] default 0.5;
    parameter Length droop domain [-2 m,3 m] default 0.3 m;
    parameter Length cabinLength domain [0.5 m,20 m] default 3 m;
    parameter Integer noseSections domain [4,40] default 16;
    parameter Real bulkheadFraction domain [0.05,0.95] default 0.35;
    parameter Length maxFramePitch domain [0.2 m,2 m] default 0.6 m;
    parameter Length frameDepth domain [0.02 m,0.5 m] default 0.1 m;
    parameter Length frameThickness domain [0.005 m,0.1 m] default 0.03 m;
    parameter Length floorZ domain [-4 m,1 m] default -0.5 m;
    parameter Integer stanchionCount domain [0,8] default 2;
    parameter Integer stringerCount domain [4,60] default 24;
    parameter Length stringerRadius domain [0.005 m,0.1 m] default 0.015 m;
    parameter Real windshieldFore domain [0.05,0.95] default 0.45;
    parameter Real windshieldAft domain [0.1,1] default 0.7;
    parameter Angle windshieldLow domain [0 deg,85 deg] default 30 deg;
    parameter Angle windshieldHigh domain [5 deg,90 deg] default 86 deg;
    parameter Integer panesPerSide domain [1,4] default 2;
    parameter Length paneThickness domain [0.005 m,0.1 m] default 0.03 m;
    parameter Angle beltAngle domain [-30 deg,45 deg] default 10 deg;
    parameter Length windowWidth domain [0.05 m,1.5 m] default 0.25 m;
    parameter Length windowHeight domain [0.05 m,1.5 m] default 0.35 m;
    parameter Real direction domain [-1,1] default 1;
    parameter Boolean details default true;
  }
  algorithm {
    // x runs from the cabin joint at startX to the nose tip at tipX: forward (direction 1) or aft (direction -1).
    check inputs.direction * inputs.direction == 1;
    let Length sectionLength = inputs.cabinLength + inputs.noseLength;
    let Length tipX = inputs.startX + inputs.direction * algorithm.sectionLength;
    // Nose skin: sections from the tip back to the end of the nose, closer together near the tip.
    let List<Profile> noseProfiles = [];
    for each k in range(1, inputs.noseSections + 1) {
      let Angle t = k * 90 deg / inputs.noseSections;
      let Length s = (1 - cos(t)) * inputs.noseLength;
      module NoseConfigurator.library.NoseShape section;
      section.s = s;
      section.noseLength = inputs.noseLength; section.radius = inputs.radius;
      section.bluntness = inputs.bluntness; section.droop = inputs.droop;
      module Geometry.Points.PointXYZ centre;
      module Geometry.Planes.PlaneThroughPointNormal sectionPlane;
      module Geometry.Profiles.CircleProfile circle;
      centre.x = algorithm.tipX - inputs.direction * s; centre.z = section.centerZ;
      sectionPlane.point = centre.point; sectionPlane.nx = 1; sectionPlane.ny = 0; sectionPlane.nz = 0;
      circle.centerPoint = centre.point; circle.plane = sectionPlane.plane; circle.radius = section.sectionRadius;
      append circle.profile to noseProfiles;
    }
    module Geometry.Operations.SmoothLoftSurface noseSkin;
    noseSkin.profiles = algorithm.noseProfiles;
    // Nose tip: a sphere through the tip point and the first section circle closes the hole.
    // Its radius c solves c^2 = (c - s1)^2 + r1^2, so c = s1 (1 + (r1 / s1)^2) / 2.
    let Length tipS = (1 - cos(90 deg / inputs.noseSections)) * inputs.noseLength;
    module NoseConfigurator.library.NoseShape tipSection;
    tipSection.s = algorithm.tipS;
    tipSection.noseLength = inputs.noseLength; tipSection.radius = inputs.radius;
    tipSection.bluntness = inputs.bluntness; tipSection.droop = inputs.droop;
    module Geometry.Points.PointXYZ tipCentre;
    module Geometry.Solids.Sphere noseTip;
    let Real tipSlope = tipSection.sectionRadius / algorithm.tipS;
    let Length capRadius = algorithm.tipS * (1 + tipSlope * tipSlope) / 2;
    tipCentre.x = algorithm.tipX - inputs.direction * algorithm.capRadius; tipCentre.z = tipSection.centerZ;
    noseTip.center = tipCentre.point; noseTip.radius = algorithm.capRadius;
    // Cabin skin: a straight barrel from the joint to the start of the nose.
    module Geometry.Points.PointXYZ jointCentre;
    module Geometry.Points.PointXYZ noseStartCentre;
    module Geometry.Planes.PlaneThroughPointNormal jointPlane;
    module Geometry.Planes.PlaneThroughPointNormal noseStartPlane;
    module Geometry.Profiles.CircleProfile jointCircle;
    module Geometry.Profiles.CircleProfile noseStartCircle;
    module Geometry.Operations.LoftSurface cabinSkin;
    jointCentre.x = inputs.startX;
    noseStartCentre.x = inputs.startX + inputs.direction * inputs.cabinLength;
    jointPlane.point = jointCentre.point; jointPlane.nx = 1; jointPlane.ny = 0; jointPlane.nz = 0;
    noseStartPlane.point = noseStartCentre.point; noseStartPlane.nx = 1; noseStartPlane.ny = 0; noseStartPlane.nz = 0;
    jointCircle.centerPoint = jointCentre.point; jointCircle.plane = jointPlane.plane; jointCircle.radius = inputs.radius;
    noseStartCircle.centerPoint = noseStartCentre.point; noseStartCircle.plane = noseStartPlane.plane; noseStartCircle.radius = inputs.radius;
    cabinSkin.profiles = [jointCircle.profile, noseStartCircle.profile];
    // Stringer angles, computed once: the cosine and sine of every stringer angle.
    let List<Real> stringerCos = [];
    let List<Real> stringerSin = [];
    for each j in range(inputs.stringerCount) {
      let Angle a = j * 360 deg / inputs.stringerCount;
      let Real c = cos(a);
      let Real sn = sin(a);
      append c to stringerCos;
      append sn to stringerSin;
    }
    // Frames: equal bays from the joint to the forward pressure bulkhead. Each frame follows the nose law.
    let Length framedLength = inputs.cabinLength + (1 - inputs.bulkheadFraction) * inputs.noseLength;
    module Collections.Math.DivisionsForMaxSpacing bays;
    bays.length = algorithm.framedLength; bays.maxSpacing = inputs.maxFramePitch; bays.maxDivisions = 60;
    let Integer frameCount = algorithm.bays.divisions + 1;
    let List<Length> frameRadii = [];
    let List<Length> frameCentres = [];
    let List<Solid> framePlates = [];
    let List<Solid> floorBeams = [];
    let List<List<Solid>> stanchionRows = [];
    let List<List<Point>> stringerRings = [];
    // Details only: frames, floor, stanchions and stringer points.
    if inputs.details {
      for each i in range(algorithm.frameCount) {
        module NoseConfigurator.library.NoseShape shape;
        shape.s = algorithm.sectionLength - i * algorithm.bays.spacing;
        shape.noseLength = inputs.noseLength; shape.radius = inputs.radius;
        shape.bluntness = inputs.bluntness; shape.droop = inputs.droop;
        module FuselageConfigurator.library.FuselageFrame frame;
        frame.station = inputs.startX + inputs.direction * i * algorithm.bays.spacing;
        frame.radius = shape.sectionRadius; frame.centerZ = shape.centerZ;
        frame.frameDepth = inputs.frameDepth; frame.frameThickness = inputs.frameThickness;
        frame.floorZ = inputs.floorZ; frame.stanchionCount = inputs.stanchionCount;
        append shape.sectionRadius to frameRadii;
        append shape.centerZ to frameCentres;
        append frame.upperPlate to framePlates;
        append frame.lowerPlate to framePlates;
        append frame.floorBeam to floorBeams;
        append frame.stanchions to stanchionRows;
        // The stringer points on this frame, just inside the skin.
        let Length ring = shape.sectionRadius - inputs.stringerRadius;
        let List<Point> ringPoints = [];
        for each j in range(inputs.stringerCount) {
          module Geometry.Points.PointXYZ stringerPoint;
          stringerPoint.x = inputs.startX + inputs.direction * i * algorithm.bays.spacing;
          stringerPoint.y = ring * algorithm.stringerCos[j];
          stringerPoint.z = shape.centerZ + ring * algorithm.stringerSin[j];
          append stringerPoint.point to ringPoints;
        }
        append ringPoints to stringerRings;
      }
    }
    module Collections.Lists.Flatten<Solid> flatStanchions;
    flatStanchions.rows = algorithm.stanchionRows;
    // Forward pressure bulkhead: a disk plate inside the last frame, in two halves.
    let List<Solid> bulkheadPlates = [];
    let Length bulkheadX = inputs.startX + inputs.direction * algorithm.framedLength;
    if inputs.details {
      let Length bulkheadRadius = algorithm.frameRadii[algorithm.bays.divisions] - inputs.frameDepth / 2;
      module Geometry.Profiles.AnnularSectorProfile upperDisk;
      module Geometry.Profiles.AnnularSectorProfile lowerDisk;
      module Geometry.Points.PointXYZ bulkheadOrigin;
      module Geometry.Planes.PlaneThroughPointNormal bulkheadPlane;
      module Geometry.Solids.ExtrudeClosedProfile upperBulkhead;
      module Geometry.Solids.ExtrudeClosedProfile lowerBulkhead;
      upperDisk.centerX = algorithm.bulkheadX - inputs.frameThickness / 2; upperDisk.centerZ = algorithm.frameCentres[algorithm.bays.divisions];
      upperDisk.innerRadius = 0.01 m; upperDisk.outerRadius = bulkheadRadius;
      upperDisk.startAngle = 0 deg; upperDisk.endAngle = 180 deg;
      lowerDisk.centerX = algorithm.bulkheadX - inputs.frameThickness / 2; lowerDisk.centerZ = algorithm.frameCentres[algorithm.bays.divisions];
      lowerDisk.innerRadius = 0.01 m; lowerDisk.outerRadius = bulkheadRadius;
      lowerDisk.startAngle = 180 deg; lowerDisk.endAngle = 360 deg;
      bulkheadOrigin.x = algorithm.bulkheadX - inputs.frameThickness / 2;
      bulkheadPlane.point = bulkheadOrigin.point; bulkheadPlane.nx = 1; bulkheadPlane.ny = 0; bulkheadPlane.nz = 0;
      upperBulkhead.profile = upperDisk.profile; upperBulkhead.plane = bulkheadPlane.plane; upperBulkhead.distance = inputs.frameThickness;
      lowerBulkhead.profile = lowerDisk.profile; lowerBulkhead.plane = bulkheadPlane.plane; lowerBulkhead.distance = inputs.frameThickness;
      append upperBulkhead.solid to bulkheadPlates;
      append lowerBulkhead.solid to bulkheadPlates;
    }
    // Windshield: panes between two nose stations, from windshieldLow up to windshieldHigh on each side.
    let Length sFore = inputs.windshieldFore * inputs.noseLength;
    let Length sAft = inputs.windshieldAft * inputs.noseLength;
    check algorithm.sFore < algorithm.sAft;
    check algorithm.sFore > inputs.bulkheadFraction * inputs.noseLength;
    check inputs.windshieldLow < inputs.windshieldHigh;
    let Angle paneSweep = (inputs.windshieldHigh - inputs.windshieldLow) / inputs.panesPerSide;
    let List<Solid> windshield = [];
    for each p in range(inputs.panesPerSide) {
      let Angle low = inputs.windshieldLow + p * algorithm.paneSweep;
      for each side in [1, -1] {
        module NoseConfigurator.library.WindshieldPanel pane;
        pane.tipX = algorithm.tipX; pane.direction = inputs.direction; pane.sFore = algorithm.sFore; pane.sAft = algorithm.sAft;
        pane.startAngle = if side == 1 then low else 180 deg - low - algorithm.paneSweep;
        pane.endAngle = if side == 1 then low + algorithm.paneSweep else 180 deg - low;
        pane.noseLength = inputs.noseLength; pane.radius = inputs.radius;
        pane.bluntness = inputs.bluntness; pane.droop = inputs.droop; pane.thickness = inputs.paneThickness;
        append pane.pane to windshield;
      }
    }
    // Cabin windows: one per side in every bay that lies wholly in the straight cabin part.
    check inputs.windowWidth < algorithm.bays.spacing - inputs.frameThickness;
    let List<Solid> windows = [];
    if inputs.details {
      for each b in range(algorithm.bays.divisions) {
        if (b + 1) * algorithm.bays.spacing <= inputs.cabinLength {
          for each side in [1, -1] {
            module FuselageConfigurator.library.FuselageWindow window;
            window.station = inputs.startX + inputs.direction * (b + 0.5) * algorithm.bays.spacing;
            window.side = side; window.radius = inputs.radius; window.beltAngle = inputs.beltAngle;
            window.width = inputs.windowWidth; window.height = inputs.windowHeight;
            append window.pane to windows;
          }
        }
      }
    }
    // Stringers: one straight segment per bay and angle, from frame to frame, following the nose.
    // A segment is left out where it would cross a cabin window or a windshield pane.
    let Angle beltHalf = (inputs.windowHeight / 2 + inputs.stringerRadius) / inputs.radius * 1 rad;
    let List<Boolean> inBelt = [];
    let List<Boolean> inShield = [];
    for each j in range(inputs.stringerCount) {
      let Angle a = j * 360 deg / inputs.stringerCount;
      let Boolean belt = (a > inputs.beltAngle - beltHalf and a < inputs.beltAngle + beltHalf) or (a > 180 deg - inputs.beltAngle - beltHalf and a < 180 deg - inputs.beltAngle + beltHalf);
      let Boolean shield = (a > inputs.windshieldLow and a < inputs.windshieldHigh) or (a > 180 deg - inputs.windshieldHigh and a < 180 deg - inputs.windshieldLow);
      append belt to inBelt;
      append shield to inShield;
    }
    let List<Line> stringerAxes = [];
    if inputs.details {
      for each i in range(algorithm.bays.divisions) {
        let Boolean windowBay = (i + 1) * algorithm.bays.spacing <= inputs.cabinLength;
        let Boolean shieldBay = algorithm.sectionLength - (i + 1) * algorithm.bays.spacing < algorithm.sAft and algorithm.sectionLength - i * algorithm.bays.spacing > algorithm.sFore;
        for each j in range(inputs.stringerCount) {
          if not ((windowBay and algorithm.inBelt[j]) or (shieldBay and algorithm.inShield[j])) {
            module Geometry.Curves.TwoPointLine segment;
            segment.startPoint = algorithm.stringerRings[i][j]; segment.endPoint = algorithm.stringerRings[i + 1][j];
            append segment.line to stringerAxes;
          }
        }
      }
    }
    let Integer stringerSegments = count(algorithm.stringerAxes);
    module Geometry.Solids.CylindersAlongLines stringers;
    stringers.axes = algorithm.stringerAxes; stringers.radius = inputs.stringerRadius;
  }
}
