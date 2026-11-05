MT NacelleConfigurator {
  descriptor { version "0.2"; usage Instance; }
  naturalLanguage { summary "Conceptual turbofan nacelle on its own axes (x downstream from the inlet lip, axis through (originX, centerY, centerZ)): an inlet lip, a cowl and an inlet duct from the NacelleShape law, an inlet cone and a core cowl starting at the engine face, an annular nozzle exit and an exhaust plug. No fan is modelled. The structure reuses the fuselage: ring frames between duct and cowl from FuselageRing, and stringer segments from frame to frame as in the nose section. With details false only the skins, cones and tips are made."; }
  methodSignature {
    input Length originX source configuration.originX;
    input Length centerY source configuration.centerY;
    input Length centerZ source configuration.centerZ;
    input Length length source configuration.length;
    input Length maxRadius source configuration.maxRadius;
    input Length highlightRadius source configuration.highlightRadius;
    input Length faceRadius source configuration.faceRadius;
    input Length exitRadius source configuration.exitRadius;
    input Length lipLength source configuration.lipLength;
    input Length faceStation source configuration.faceStation;
    input Real bluntness source configuration.bluntness;
    input Integer sections source configuration.sections;
    input Length coreFrontRadius source configuration.coreFrontRadius;
    input Length inletConeLength source configuration.inletConeLength;
    input Length coreRadius source configuration.coreRadius;
    input Length plugLength source configuration.plugLength;
    input Length firstFrame source configuration.firstFrame;
    input Length lastFrame source configuration.lastFrame;
    input Length maxFramePitch source configuration.maxFramePitch;
    input Length frameThickness source configuration.frameThickness;
    input Integer stringerCount source configuration.stringerCount;
    input Length stringerRadius source configuration.stringerRadius;
    input Boolean details source configuration.details;
    output Surface cowl source algorithm.cowl.surface;
    output Surface duct source algorithm.duct.surface;
    output Surface coreCowl source algorithm.coreCowl.surface;
    output Surface inletCone source algorithm.inletCone.surface;
    output Surface plug source algorithm.plug.surface;
    output List<Solid> tips source algorithm.tips;
    output List<Solid> frames source algorithm.framePlates;
    output List<Solid> stringers source algorithm.stringers.solids;
    output Integer frameCount source algorithm.frameCount;
  }
  configuration {
    parameter Length originX default 0 m;
    parameter Length centerY default 0 m;
    parameter Length centerZ default 0 m;
    parameter Length length domain [0.5 m,20 m] default 4 m;
    parameter Length maxRadius domain [0.1 m,5 m] default 1.2 m;
    parameter Length highlightRadius domain [0.1 m,5 m] default 1 m;
    parameter Length faceRadius domain [0.1 m,5 m] default 1.05 m;
    parameter Length exitRadius domain [0.1 m,5 m] default 0.85 m;
    parameter Length lipLength domain [0.05 m,10 m] default 1.2 m;
    parameter Length faceStation domain [0.05 m,10 m] default 1 m;
    parameter Real bluntness domain [0,1] default 0.6;
    parameter Integer sections domain [4,40] default 16;
    parameter Length coreFrontRadius domain [0.02 m,3 m] default 0.35 m;
    parameter Length inletConeLength domain [0.02 m,3 m] default 0.6 m;
    parameter Length coreRadius domain [0.02 m,3 m] default 0.45 m;
    parameter Length plugLength domain [0.02 m,5 m] default 0.9 m;
    parameter Length firstFrame domain [0.01 m,20 m] default 0.3 m;
    parameter Length lastFrame domain [0.02 m,20 m] default 3.6 m;
    parameter Length maxFramePitch domain [0.1 m,3 m] default 0.5 m;
    parameter Length frameThickness domain [0.005 m,0.1 m] default 0.025 m;
    parameter Integer stringerCount domain [4,48] default 16;
    parameter Length stringerRadius domain [0.003 m,0.05 m] default 0.012 m;
    parameter Boolean details default true;
  }
  algorithm {
    check inputs.coreFrontRadius < inputs.faceRadius;
    check inputs.coreRadius < inputs.exitRadius;
    check inputs.firstFrame < inputs.lastFrame;
    check inputs.lastFrame < inputs.length;
    // Cowl and duct: one NacelleShape call per section gives both radii. Sections are closer near the inlet.
    let List<Profile> cowlProfiles = [];
    let List<Profile> ductProfiles = [];
    for each k in range(inputs.sections + 1) {
      let Length x = (1 - cos(k * 90 deg / inputs.sections)) * inputs.length;
      module NacelleConfigurator.library.NacelleShape shape;
      shape.x = x; shape.length = inputs.length; shape.maxRadius = inputs.maxRadius;
      shape.highlightRadius = inputs.highlightRadius; shape.faceRadius = inputs.faceRadius; shape.exitRadius = inputs.exitRadius;
      shape.lipLength = inputs.lipLength; shape.faceStation = inputs.faceStation; shape.bluntness = inputs.bluntness;
      module Geometry.Points.PointXYZ centre;
      module Geometry.Planes.PlaneThroughPointNormal plane;
      module Geometry.Profiles.CircleProfile outer;
      module Geometry.Profiles.CircleProfile inner;
      centre.x = inputs.originX + x; centre.y = inputs.centerY; centre.z = inputs.centerZ;
      plane.point = centre.point; plane.nx = 1; plane.ny = 0; plane.nz = 0;
      outer.centerPoint = centre.point; outer.plane = plane.plane; outer.radius = shape.outerRadius;
      inner.centerPoint = centre.point; inner.plane = plane.plane; inner.radius = shape.innerRadius;
      append outer.profile to cowlProfiles;
      append inner.profile to ductProfiles;
    }
    module Geometry.Operations.SmoothLoftSurface cowl;
    module Geometry.Operations.SmoothLoftSurface duct;
    cowl.profiles = algorithm.cowlProfiles;
    duct.profiles = algorithm.ductProfiles;
    // Core cowl: the inner wall of the bypass duct, from the engine face to the core exit.
    module Geometry.Points.PointXYZ coreFrontCentre;
    module Geometry.Points.PointXYZ exitCentre;
    module Geometry.Planes.PlaneThroughPointNormal coreFrontPlane;
    module Geometry.Planes.PlaneThroughPointNormal exitPlane;
    module Geometry.Profiles.CircleProfile coreFront;
    module Geometry.Profiles.CircleProfile coreExit;
    module Geometry.Operations.LoftSurface coreCowl;
    coreFrontCentre.x = inputs.originX + inputs.faceStation; coreFrontCentre.y = inputs.centerY; coreFrontCentre.z = inputs.centerZ;
    exitCentre.x = inputs.originX + inputs.length; exitCentre.y = inputs.centerY; exitCentre.z = inputs.centerZ;
    coreFrontPlane.point = coreFrontCentre.point; coreFrontPlane.nx = 1; coreFrontPlane.ny = 0; coreFrontPlane.nz = 0;
    exitPlane.point = exitCentre.point; exitPlane.nx = 1; exitPlane.ny = 0; exitPlane.nz = 0;
    coreFront.centerPoint = coreFrontCentre.point; coreFront.plane = coreFrontPlane.plane; coreFront.radius = inputs.coreFrontRadius;
    coreExit.centerPoint = exitCentre.point; coreExit.plane = exitPlane.plane; coreExit.radius = inputs.coreRadius;
    coreCowl.profiles = [coreFront.profile, coreExit.profile];
    // Inlet cone (pointing upstream from the engine face) and exhaust plug (pointing downstream from the exit).
    module NacelleConfigurator.library.NacelleTipCone inletCone;
    inletCone.baseX = inputs.originX + inputs.faceStation; inletCone.direction = -1; inletCone.baseRadius = inputs.coreFrontRadius;
    inletCone.length = inputs.inletConeLength; inletCone.bluntness = 0.7; inletCone.centerY = inputs.centerY; inletCone.centerZ = inputs.centerZ;
    module NacelleConfigurator.library.NacelleTipCone plug;
    plug.baseX = inputs.originX + inputs.length; plug.direction = 1; plug.baseRadius = inputs.coreRadius;
    plug.length = inputs.plugLength; plug.bluntness = 0.3; plug.centerY = inputs.centerY; plug.centerZ = inputs.centerZ;
    let List<Solid> tips = [inletCone.tip, plug.tip];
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
    // Frames: fuselage rings between the duct and the cowl, at the fewest equal bays under maxFramePitch.
    module Collections.Math.DivisionsForMaxSpacing bays;
    bays.length = inputs.lastFrame - inputs.firstFrame; bays.maxSpacing = inputs.maxFramePitch; bays.maxDivisions = 40;
    let Integer frameCount = algorithm.bays.divisions + 1;
    let List<Solid> framePlates = [];
    let List<List<Point>> stringerRings = [];
    // Details only: frames and stringers.
    if inputs.details {
      for each i in range(algorithm.frameCount) {
        let Length x = inputs.firstFrame + i * algorithm.bays.spacing;
        module NacelleConfigurator.library.NacelleShape shape;
        shape.x = x; shape.length = inputs.length; shape.maxRadius = inputs.maxRadius;
        shape.highlightRadius = inputs.highlightRadius; shape.faceRadius = inputs.faceRadius; shape.exitRadius = inputs.exitRadius;
        shape.lipLength = inputs.lipLength; shape.faceStation = inputs.faceStation; shape.bluntness = inputs.bluntness;
        module FuselageConfigurator.library.FuselageRing frame;
        frame.station = inputs.originX + x; frame.centerY = inputs.centerY; frame.centerZ = inputs.centerZ;
        frame.radius = shape.outerRadius; frame.frameDepth = shape.outerRadius - shape.innerRadius;
        frame.frameThickness = inputs.frameThickness;
        append frame.upperPlate to framePlates;
        append frame.lowerPlate to framePlates;
        // Stringer points on this frame, just inside the cowl.
        let Length ring = shape.outerRadius - inputs.stringerRadius;
        let List<Point> ringPoints = [];
        for each j in range(inputs.stringerCount) {
          module Geometry.Points.PointXYZ stringerPoint;
          stringerPoint.x = inputs.originX + x;
          stringerPoint.y = inputs.centerY + ring * algorithm.stringerCos[j];
          stringerPoint.z = inputs.centerZ + ring * algorithm.stringerSin[j];
          append stringerPoint.point to ringPoints;
        }
        append ringPoints to stringerRings;
      }
    }
    // Stringers: one straight segment per bay and angle, from frame to frame.
    let List<Line> stringerAxes = [];
    if inputs.details {
      for each i in range(algorithm.bays.divisions) {
        for each j in range(inputs.stringerCount) {
          module Geometry.Curves.TwoPointLine segment;
          segment.startPoint = algorithm.stringerRings[i][j]; segment.endPoint = algorithm.stringerRings[i + 1][j];
          append segment.line to stringerAxes;
        }
      }
    }
    module Geometry.Solids.CylindersAlongLines stringers;
    stringers.axes = algorithm.stringerAxes; stringers.radius = inputs.stringerRadius;
  }
}
