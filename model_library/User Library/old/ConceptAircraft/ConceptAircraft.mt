MT ConceptAircraft {
  descriptor { version "0.4"; usage Instance; source "User"; }
  naturalLanguage {
    summary "A parametric aircraft assembled from reusable fuselage and wing methods.";
    concepts { Geometry.Example; Geometry.Profile; Geometry.SplineCurve; }
  }
  configuration {
    parameter Length noseLength domain [0.5 m, 20 m] default 3 m;
    parameter Length bodyLength domain [1 m, 40 m] default 10 m;
    parameter Length tailLength domain [0.5 m, 20 m] default 4 m;
    parameter Length bodyRadius domain [0.2 m, 8 m] default 1.25 m;
    parameter Ratio frontRadiusRatio domain [0.1, 1] default 0.85;
    parameter Ratio rearRadiusRatio domain [0.1, 1] default 0.65;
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
  engineering {
    product aircraft { label "Concept aircraft"; origin Provided; }
    component airframe { parent aircraft; label "Airframe"; geometry aircraftFrame; origin Provided; }
  }
  geometry {
    frame CoordinateFrame world {
      translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1];
    }
    module old.ConceptAircraft.library.Fuselage fuselage {
      noseLength = configuration.noseLength;
      bodyLength = configuration.bodyLength;
      tailLength = configuration.tailLength;
      bodyRadius = configuration.bodyRadius;
      frontRadiusRatio = configuration.frontRadiusRatio;
      rearRadiusRatio = configuration.rearRadiusRatio;
    };
    module old.ConceptAircraft.library.Wing wing {
      rootLeading = geometry.fuselage.wingMount;
      wingSpan = configuration.wingSpan;
      rootChord = configuration.rootChord;
      tipChord = configuration.tipChord;
      wingSweep = configuration.wingSweep;
      wingDihedral = configuration.wingDihedral;
      rootUpperStartAngle = configuration.rootUpperStartAngle;
      rootUpperEndAngle = configuration.rootUpperEndAngle;
      rootUpperStartStrength = configuration.rootUpperStartStrength;
      rootUpperEndStrength = configuration.rootUpperEndStrength;
      rootLowerStartAngle = configuration.rootLowerStartAngle;
      rootLowerEndAngle = configuration.rootLowerEndAngle;
      rootLowerStartStrength = configuration.rootLowerStartStrength;
      rootLowerEndStrength = configuration.rootLowerEndStrength;
      tipUpperStartAngle = configuration.tipUpperStartAngle;
      tipUpperEndAngle = configuration.tipUpperEndAngle;
      tipUpperStartStrength = configuration.tipUpperStartStrength;
      tipUpperEndStrength = configuration.tipUpperEndStrength;
      tipLowerStartAngle = configuration.tipLowerStartAngle;
      tipLowerEndAngle = configuration.tipLowerEndAngle;
      tipLowerStartStrength = configuration.tipLowerStartStrength;
      tipLowerEndStrength = configuration.tipLowerEndStrength;
    };
    module Geometry.Assembly.GeometryGroup aircraftFrame {
      members = [geometry.fuselage, geometry.wing];
    };
    relationships {
      relation MirrorSymmetry bilateral {
        target wing; frame world;
        planeOrigin [0 m, 0 m, 0 m]; planeNormal [0, 1, 0]; origin Provided;
      }
    }
  }
  annotation {
    diagram {
      canvas width 1200 height 720;
      place fuselage x 350 y 320;
      place wing x 770 y 320;
      place aircraftFrame x 1030 y 320;
    }
    preferredView diagram;
  }
}
