MT Wing {
  descriptor { version "0.4"; usage Template; }
  naturalLanguage {
    summary "A two-section wing with independently controlled upper and lower tangent splines.";
    concepts { Geometry.SplineCurve; Geometry.Profile; Geometry.GeometryCollection; }
  }
  methodSignature {
    input Point rootLeading cardinality [1, 1];
    value Length wingSpan source configuration.wingSpan;
    value Length rootChord source configuration.rootChord;
    value Length tipChord source configuration.tipChord;
    value Angle wingSweep source configuration.wingSweep;
    value Angle wingDihedral source configuration.wingDihedral;
    value Angle rootUpperStartAngle source configuration.rootUpperStartAngle;
    value Angle rootUpperEndAngle source configuration.rootUpperEndAngle;
    value Real rootUpperStartStrength source configuration.rootUpperStartStrength;
    value Real rootUpperEndStrength source configuration.rootUpperEndStrength;
    value Angle rootLowerStartAngle source configuration.rootLowerStartAngle;
    value Angle rootLowerEndAngle source configuration.rootLowerEndAngle;
    value Real rootLowerStartStrength source configuration.rootLowerStartStrength;
    value Real rootLowerEndStrength source configuration.rootLowerEndStrength;
    value Angle tipUpperStartAngle source configuration.tipUpperStartAngle;
    value Angle tipUpperEndAngle source configuration.tipUpperEndAngle;
    value Real tipUpperStartStrength source configuration.tipUpperStartStrength;
    value Real tipUpperEndStrength source configuration.tipUpperEndStrength;
    value Angle tipLowerStartAngle source configuration.tipLowerStartAngle;
    value Angle tipLowerEndAngle source configuration.tipLowerEndAngle;
    value Real tipLowerStartStrength source configuration.tipLowerStartStrength;
    value Real tipLowerEndStrength source configuration.tipLowerEndStrength;
    output GeometryCollection classGeometry;
  }
  configuration {
    parameter Length previewRootX default 5.5 m;
    parameter Length previewRootY default 1.0625 m;
    parameter Length previewRootZ default 0 m;
    parameter Length wingSpan domain [1 m, 40 m] default 8 m;
    parameter Length rootChord domain [0.5 m, 20 m] default 4 m;
    parameter Length tipChord domain [0.2 m, 15 m] default 1.6 m;
    parameter Angle wingSweep default 16 deg;
    parameter Angle wingDihedral default 5 deg;
    parameter Angle rootUpperStartAngle default 50 deg;
    parameter Angle rootUpperEndAngle default -8 deg;
    parameter Real rootUpperStartStrength domain [0, 3] default 0.85;
    parameter Real rootUpperEndStrength domain [0, 3] default 0.8;
    parameter Angle rootLowerStartAngle default 200 deg;
    parameter Angle rootLowerEndAngle default 145 deg;
    parameter Real rootLowerStartStrength domain [0, 3] default 0.7;
    parameter Real rootLowerEndStrength domain [0, 3] default 0.8;
    parameter Angle tipUpperStartAngle default 50 deg;
    parameter Angle tipUpperEndAngle default -8 deg;
    parameter Real tipUpperStartStrength domain [0, 3] default 0.85;
    parameter Real tipUpperEndStrength domain [0, 3] default 0.8;
    parameter Angle tipLowerStartAngle default 200 deg;
    parameter Angle tipLowerEndAngle default 145 deg;
    parameter Real tipLowerStartStrength domain [0, 3] default 0.7;
    parameter Real tipLowerEndStrength domain [0, 3] default 0.8;
  }
  geometry {
    frame CoordinateFrame localFrame {
      translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1];
    }
    object GeometricAssembly classGeometry {
      origin Derived; state Resolved;
      members [rootAirfoil, tipAirfoil, leadingEdge, trailingEdge];
    }
    // A standalone preview anchor; the aircraft supplies fuselage.wingMount instead.
    module Geometry.Points.PointXYZ rootLeading {
      x = configuration.previewRootX;
      y = configuration.previewRootY;
      z = configuration.previewRootZ;
    };
    module Geometry.Points.PointOffset rootTrailing {
      referencePoint = geometry.rootLeading; dx = configuration.rootChord; dy = 0 m; dz = 0 m;
    };
    module Geometry.Points.PointOffset tipLeading {
      referencePoint = geometry.rootLeading;
      dx = configuration.wingSpan * tan(configuration.wingSweep);
      dy = configuration.wingSpan;
      dz = configuration.wingSpan * tan(configuration.wingDihedral);
    };
    module Geometry.Points.PointOffset tipTrailing {
      referencePoint = geometry.tipLeading; dx = configuration.tipChord; dy = 0 m; dz = 0 m;
    };

    // The upper curve runs leading to trailing; the lower curve returns to leading.
    module Geometry.Curves.SplineCurve rootUpper {
      points = [geometry.rootLeading, geometry.rootTrailing];
      startTangentX = cos(configuration.rootUpperStartAngle); startTangentY = 0; startTangentZ = sin(configuration.rootUpperStartAngle);
      endTangentX = cos(configuration.rootUpperEndAngle); endTangentY = 0; endTangentZ = sin(configuration.rootUpperEndAngle);
      startTangencyStrength = configuration.rootUpperStartStrength; endTangencyStrength = configuration.rootUpperEndStrength;
    };
    module Geometry.Curves.SplineCurve rootLower {
      points = [geometry.rootTrailing, geometry.rootLeading];
      startTangentX = cos(configuration.rootLowerStartAngle); startTangentY = 0; startTangentZ = sin(configuration.rootLowerStartAngle);
      endTangentX = cos(configuration.rootLowerEndAngle); endTangentY = 0; endTangentZ = sin(configuration.rootLowerEndAngle);
      startTangencyStrength = configuration.rootLowerStartStrength; endTangencyStrength = configuration.rootLowerEndStrength;
    };
    module Geometry.Curves.SplineCurve tipUpper {
      points = [geometry.tipLeading, geometry.tipTrailing];
      startTangentX = cos(configuration.tipUpperStartAngle); startTangentY = 0; startTangentZ = sin(configuration.tipUpperStartAngle);
      endTangentX = cos(configuration.tipUpperEndAngle); endTangentY = 0; endTangentZ = sin(configuration.tipUpperEndAngle);
      startTangencyStrength = configuration.tipUpperStartStrength; endTangencyStrength = configuration.tipUpperEndStrength;
    };
    module Geometry.Curves.SplineCurve tipLower {
      points = [geometry.tipTrailing, geometry.tipLeading];
      startTangentX = cos(configuration.tipLowerStartAngle); startTangentY = 0; startTangentZ = sin(configuration.tipLowerStartAngle);
      endTangentX = cos(configuration.tipLowerEndAngle); endTangentY = 0; endTangentZ = sin(configuration.tipLowerEndAngle);
      startTangencyStrength = configuration.tipLowerStartStrength; endTangencyStrength = configuration.tipLowerEndStrength;
    };
    module Geometry.Profiles.ClosedProfile rootAirfoil { boundaryCurves = [geometry.rootUpper, geometry.rootLower]; };
    module Geometry.Profiles.ClosedProfile tipAirfoil { boundaryCurves = [geometry.tipUpper, geometry.tipLower]; };
    module Geometry.Curves.TwoPointLine leadingEdge { startPoint = geometry.rootLeading; endPoint = geometry.tipLeading; };
    module Geometry.Curves.TwoPointLine trailingEdge { startPoint = geometry.rootTrailing; endPoint = geometry.tipTrailing; };

    output GeometryCollection classGeometry { realization auto; }
    operation compositePointLine;
  }
}
