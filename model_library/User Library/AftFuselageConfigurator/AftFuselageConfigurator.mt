MT AftFuselageConfigurator {
  descriptor { version "0.2"; usage Instance; }
  naturalLanguage { summary "Aft fuselage behind a barrel (x forward, joint at startX, the section extends to negative x): a straight cabin part and an upswept tail cone from the AftShape law with an open tail end, frames with floor beams and stanchions ahead of a flat rear pressure bulkhead and plain ring frames behind it, cabin windows in the straight part, and stringer segments that skip the window belt. Reuses the fuselage frame, ring and window templates and the nose law. direction -1 builds it along +x from startX; with details false only the two skins are made."; }
  methodSignature {
    value Length startX source configuration.startX;
    value Length radius source configuration.radius;
    value Length cabinLength source configuration.cabinLength;
    value Length coneLength source configuration.coneLength;
    value Length endRadius source configuration.endRadius;
    value Real bluntness source configuration.bluntness;
    value Length upsweep source configuration.upsweep;
    value Integer coneSections source configuration.coneSections;
    value Length bulkheadDistance source configuration.bulkheadDistance;
    value Length lastFrame source configuration.lastFrame;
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
    value Real direction source configuration.direction;
    value Boolean details source configuration.details;
    output Surface cabinSkin source algorithm.cabinSkin.surface;
    output Surface coneSkin source algorithm.coneSkin.surface;
    output List<Solid> frames source algorithm.framePlates;
    output List<Solid> floorBeams source algorithm.floorBeams;
    output List<Solid> stanchions source algorithm.flatStanchions.items;
    output List<Solid> bulkhead source algorithm.bulkheadPlates;
    output List<Solid> windows source algorithm.windows;
    output List<Solid> stringers source algorithm.stringers.solids;
    output Integer frameCount source algorithm.frameCount;
    output Integer floorFrames source algorithm.floorFrames;
  }
  configuration {
    parameter Length startX default 0 m;
    parameter Length radius domain [0.5 m,5 m] default 1.5 m;
    parameter Length cabinLength domain [0.5 m,20 m] default 3 m;
    parameter Length coneLength domain [1 m,30 m] default 6 m;
    parameter Length endRadius domain [0.05 m,2 m] default 0.25 m;
    parameter Real bluntness domain [0,1] default 0.2;
    parameter Length upsweep domain [-1 m,4 m] default 0.9 m;
    parameter Integer coneSections domain [4,40] default 14;
    parameter Length bulkheadDistance domain [0.2 m,40 m] default 5 m;
    parameter Length lastFrame domain [0.2 m,50 m] default 8.4 m;
    parameter Length maxFramePitch domain [0.2 m,2 m] default 0.6 m;
    parameter Length frameDepth domain [0.02 m,0.5 m] default 0.1 m;
    parameter Length frameThickness domain [0.005 m,0.1 m] default 0.03 m;
    parameter Length floorZ domain [-4 m,1 m] default -0.5 m;
    parameter Integer stanchionCount domain [0,8] default 2;
    parameter Integer stringerCount domain [4,60] default 24;
    parameter Length stringerRadius domain [0.005 m,0.1 m] default 0.015 m;
    parameter Angle beltAngle domain [-30 deg,45 deg] default 10 deg;
    parameter Length windowWidth domain [0.05 m,1.5 m] default 0.25 m;
    parameter Length windowHeight domain [0.05 m,1.5 m] default 0.35 m;
    parameter Real direction domain [-1,1] default 1;
    parameter Boolean details default true;
  }
  algorithm {
    // The joint is at startX; the section runs aft along -x (direction 1) or along +x (direction -1).
    check inputs.direction * inputs.direction == 1;
    let Length sectionLength = inputs.cabinLength + inputs.coneLength;
    check inputs.bulkheadDistance < inputs.lastFrame;
    check inputs.lastFrame < algorithm.sectionLength;
    // Cabin skin: a straight barrel from the joint to the start of the cone.
    module Geometry.Points.PointXYZ jointCentre;
    module Geometry.Points.PointXYZ coneStartCentre;
    module Geometry.Planes.PlaneThroughPointNormal jointPlane;
    module Geometry.Planes.PlaneThroughPointNormal coneStartPlane;
    module Geometry.Profiles.CircleProfile jointCircle;
    module Geometry.Profiles.CircleProfile coneStartCircle;
    module Geometry.Operations.LoftSurface cabinSkin;
    jointCentre.x = inputs.startX;
    coneStartCentre.x = inputs.startX - inputs.direction * inputs.cabinLength;
    jointPlane.point = jointCentre.point; jointPlane.nx = 1; jointPlane.ny = 0; jointPlane.nz = 0;
    coneStartPlane.point = coneStartCentre.point; coneStartPlane.nx = 1; coneStartPlane.ny = 0; coneStartPlane.nz = 0;
    jointCircle.centerPoint = jointCentre.point; jointCircle.plane = jointPlane.plane; jointCircle.radius = inputs.radius;
    coneStartCircle.centerPoint = coneStartCentre.point; coneStartCircle.plane = coneStartPlane.plane; coneStartCircle.radius = inputs.radius;
    cabinSkin.profiles = [jointCircle.profile, coneStartCircle.profile];
    // Cone skin: sections from the open tail end forward to the start of the cone, closer together near the tail end, where the cone narrows fastest.
    let List<Profile> coneProfiles = [];
    for each k in range(inputs.coneSections + 1) {
      let Length d = inputs.cabinLength + cos(k * 90 deg / inputs.coneSections) * inputs.coneLength;
      module AftFuselageConfigurator.library.AftShape section;
      section.d = d; section.cabinLength = inputs.cabinLength; section.coneLength = inputs.coneLength;
      section.radius = inputs.radius; section.endRadius = inputs.endRadius;
      section.bluntness = inputs.bluntness; section.upsweep = inputs.upsweep;
      module Geometry.Points.PointXYZ centre;
      module Geometry.Planes.PlaneThroughPointNormal sectionPlane;
      module Geometry.Profiles.CircleProfile circle;
      centre.x = inputs.startX - inputs.direction * d; centre.z = section.centerZ;
      sectionPlane.point = centre.point; sectionPlane.nx = 1; sectionPlane.ny = 0; sectionPlane.nz = 0;
      circle.centerPoint = centre.point; circle.plane = sectionPlane.plane; circle.radius = section.sectionRadius;
      append circle.profile to coneProfiles;
    }
    module Geometry.Operations.SmoothLoftSurface coneSkin;
    coneSkin.profiles = algorithm.coneProfiles;
    // Stringer angles, computed once.
    let List<Real> stringerCos = [];
    let List<Real> stringerSin = [];
    for each j in range(inputs.stringerCount) {
      let Angle a = j * 360 deg / inputs.stringerCount;
      let Real c = cos(a);
      let Real sn = sin(a);
      append c to stringerCos;
      append sn to stringerSin;
    }
    // Frames: equal bays from the joint aft to lastFrame. Ahead of the rear pressure bulkhead a frame
    // carries the cabin floor (FuselageFrame); behind it, in the unpressurised tail, it is a plain ring (FuselageRing).
    module Collections.Math.DivisionsForMaxSpacing bays;
    bays.length = inputs.lastFrame; bays.maxSpacing = inputs.maxFramePitch; bays.maxDivisions = 60;
    let Integer frameCount = algorithm.bays.divisions + 1;
    let List<Solid> framePlates = [];
    let List<Solid> floorBeams = [];
    let List<List<Solid>> stanchionRows = [];
    let List<List<Point>> stringerRings = [];
    let List<Integer> floorFrameList = [];
    // Details only: frames, floor and stringer points.
    if inputs.details {
      for each i in range(algorithm.frameCount) {
        let Length d = i * algorithm.bays.spacing;
        module AftFuselageConfigurator.library.AftShape shape;
        shape.d = d; shape.cabinLength = inputs.cabinLength; shape.coneLength = inputs.coneLength;
        shape.radius = inputs.radius; shape.endRadius = inputs.endRadius;
        shape.bluntness = inputs.bluntness; shape.upsweep = inputs.upsweep;
        if d <= inputs.bulkheadDistance {
          module FuselageConfigurator.library.FuselageFrame frame;
          frame.station = inputs.startX - inputs.direction * d;
          frame.radius = shape.sectionRadius; frame.centerZ = shape.centerZ;
          frame.frameDepth = inputs.frameDepth; frame.frameThickness = inputs.frameThickness;
          frame.floorZ = inputs.floorZ; frame.stanchionCount = inputs.stanchionCount;
          append frame.upperPlate to framePlates;
          append frame.lowerPlate to framePlates;
          append frame.floorBeam to floorBeams;
          append frame.stanchions to stanchionRows;
          append i to floorFrameList;
        } else {
          module FuselageConfigurator.library.FuselageRing ring;
          ring.station = inputs.startX - inputs.direction * d; ring.centerZ = shape.centerZ;
          ring.radius = shape.sectionRadius; ring.frameDepth = inputs.frameDepth; ring.frameThickness = inputs.frameThickness;
          append ring.upperPlate to framePlates;
          append ring.lowerPlate to framePlates;
        }
        // Stringer points on this frame, just inside the skin.
        let Length r = shape.sectionRadius - inputs.stringerRadius;
        let List<Point> ringPoints = [];
        for each j in range(inputs.stringerCount) {
          module Geometry.Points.PointXYZ stringerPoint;
          stringerPoint.x = inputs.startX - inputs.direction * d;
          stringerPoint.y = r * algorithm.stringerCos[j];
          stringerPoint.z = shape.centerZ + r * algorithm.stringerSin[j];
          append stringerPoint.point to ringPoints;
        }
        append ringPoints to stringerRings;
      }
    }
    let Integer floorFrames = count(algorithm.floorFrameList);
    module Collections.Lists.Flatten<Solid> flatStanchions;
    flatStanchions.rows = algorithm.stanchionRows;
    // Rear pressure bulkhead: a flat disk, the fuselage ring almost as deep as its radius.
    let List<Solid> bulkheadPlates = [];
    if inputs.details {
      module AftFuselageConfigurator.library.AftShape bulkheadShape;
      bulkheadShape.d = inputs.bulkheadDistance; bulkheadShape.cabinLength = inputs.cabinLength; bulkheadShape.coneLength = inputs.coneLength;
      bulkheadShape.radius = inputs.radius; bulkheadShape.endRadius = inputs.endRadius;
      bulkheadShape.bluntness = inputs.bluntness; bulkheadShape.upsweep = inputs.upsweep;
      module FuselageConfigurator.library.FuselageRing bulkheadDisk;
      bulkheadDisk.station = inputs.startX - inputs.direction * inputs.bulkheadDistance; bulkheadDisk.centerZ = bulkheadShape.centerZ;
      bulkheadDisk.radius = bulkheadShape.sectionRadius - inputs.frameDepth / 2;
      bulkheadDisk.frameDepth = bulkheadShape.sectionRadius - inputs.frameDepth / 2 - 0.01 m;
      bulkheadDisk.frameThickness = inputs.frameThickness;
      append bulkheadDisk.upperPlate to bulkheadPlates;
      append bulkheadDisk.lowerPlate to bulkheadPlates;
    }
    // Cabin windows: one per side in every bay that lies wholly in the straight cabin part.
    check inputs.windowWidth < algorithm.bays.spacing - inputs.frameThickness;
    let List<Solid> windows = [];
    if inputs.details {
      for each b in range(algorithm.bays.divisions) {
        if (b + 1) * algorithm.bays.spacing <= inputs.cabinLength {
          for each side in [1, -1] {
            module FuselageConfigurator.library.FuselageWindow window;
            window.station = inputs.startX - inputs.direction * (b + 0.5) * algorithm.bays.spacing;
            window.side = side; window.radius = inputs.radius; window.beltAngle = inputs.beltAngle;
            window.width = inputs.windowWidth; window.height = inputs.windowHeight;
            append window.pane to windows;
          }
        }
      }
    }
    // Stringers: one straight segment per bay and angle, frame to frame; window bays skip the belt.
    let Angle beltHalf = (inputs.windowHeight / 2 + inputs.stringerRadius) / inputs.radius * 1 rad;
    let List<Boolean> inBelt = [];
    for each j in range(inputs.stringerCount) {
      let Angle a = j * 360 deg / inputs.stringerCount;
      let Boolean belt = (a > inputs.beltAngle - beltHalf and a < inputs.beltAngle + beltHalf) or (a > 180 deg - inputs.beltAngle - beltHalf and a < 180 deg - inputs.beltAngle + beltHalf);
      append belt to inBelt;
    }
    let List<Line> stringerAxes = [];
    if inputs.details {
      for each i in range(algorithm.bays.divisions) {
        let Boolean windowBay = (i + 1) * algorithm.bays.spacing <= inputs.cabinLength;
        for each j in range(inputs.stringerCount) {
          if not (windowBay and algorithm.inBelt[j]) {
            module Geometry.Curves.TwoPointLine segment;
            segment.startPoint = algorithm.stringerRings[i][j]; segment.endPoint = algorithm.stringerRings[i + 1][j];
            append segment.line to stringerAxes;
          }
        }
      }
    }
    module Geometry.Solids.CylindersAlongLines stringers;
    stringers.axes = algorithm.stringerAxes; stringers.radius = inputs.stringerRadius;
  }
}
