// Native MT descriptor. Methods generate the point/line preview; other geometry is descriptive.
MT ThreeSectionWing {
  descriptor {
    version "0.3";
    kind GeometryDescriptor;
    usage Instance;
    id wingReview;
    source "CPACS";
    sourceFile "simpleAircraft.xml";
  }

  naturalLanguage {
    summary "Three anchored cross-sections with a shared sampled profile and a derived straight-line skeleton.";
    concepts { Geometry.Example; Geometry.CrossSection; Geometry.Profile; }
  }

  configuration {
    parameter Length offsetX default 2.8 m;
    parameter Length offsetZ default 0.5 m;
    parameter Length innerDistance default 0.5 m;
    parameter Length outerDistance default 3 m;
    parameter Angle innerSweep default 2 deg;
    parameter Angle outerSweep default 5 deg;
    parameter Angle innerElevation default 0 deg;
    parameter Angle outerElevation default 0 deg;
    parameter Real tipScale default 0.5;
  }

  engineering {
    product aircraft {
      label "Aircraft model";
      origin Provided;
      geometryState Placeholder;
    }
    component fuselage {
      parent aircraft;
      quantity 1;
      label "Fuselage";
      origin Provided;
      geometryState Placeholder;
    }
    component wing {
      sourceId "Wing";
      parent fuselage;
      quantity 1;
      label "Wing";
      geometry wingAssembly;
      origin Provided;
    }
  }

  geometry {
    conventions {
      dimension 3;
      handedness Right;
      lengthUnit m;
      angleUnit deg;
      vectorConvention Column;
      transformOrder [Translation, Rotation, Scale];
      rotationFormat QuaternionXYZW;
    }

    module old.DescriptorReview.Profiles.SourceAirfoil sectionProfile;

    frame CoordinateFrame world {
      parent none;
      translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1];
    }

    object CrossSection rootSection {
      sourceId "Wing_Sec1";
      owner wing; frame world;
      profile sectionProfile.airfoil; anchorPoint rootLeading; profileScale 1;
      origin Provided; state Resolved;
    }
    object CrossSection middleSection {
      sourceId "Wing_Sec2";
      owner wing; frame world;
      profile sectionProfile.airfoil; anchorPoint middleLeading; profileScale 1;
      origin Provided; state Resolved;
    }
    object CrossSection tipSection {
      sourceId "Wing_Sec3";
      owner wing; frame world;
      profile sectionProfile.airfoil; anchorPoint tipLeading; profileScale configuration.tipScale;
      origin Provided; state Resolved;
    }

    // The airfoil is imported once; its leading and trailing landmarks drive the skeleton.
    module Geometry.Points.PointXYZ rootLeading {
        x = configuration.offsetX + geometry.sectionProfile.airfoil.samples[80][0];
        y = geometry.sectionProfile.airfoil.samples[80][1];
        z = configuration.offsetZ + geometry.sectionProfile.airfoil.samples[80][2];
    };
    module Geometry.Points.PointXYZ rootTrailing {
        x = configuration.offsetX + midpoint(geometry.sectionProfile.airfoil.samples[0], geometry.sectionProfile.airfoil.samples[160])[0];
        y = midpoint(geometry.sectionProfile.airfoil.samples[0], geometry.sectionProfile.airfoil.samples[160])[1];
        z = configuration.offsetZ + midpoint(geometry.sectionProfile.airfoil.samples[0], geometry.sectionProfile.airfoil.samples[160])[2];
    };
    module Geometry.Points.PointOffset spanReferenceEnd {
        referencePoint = geometry.rootLeading;
        dx = 0 m; dy = 1 m; dz = 0 m;
    };
    module Geometry.Curves.TwoPointLine spanReference {
        startPoint = geometry.rootLeading;
        endPoint = geometry.spanReferenceEnd;
    };
    module Geometry.Planes.PlaneThroughPointNormal innerSupport {
        point = geometry.rootLeading;
        nx = 0; ny = sin(configuration.innerElevation); nz = -cos(configuration.innerElevation);
    };
    module Geometry.Curves.AngleNormalLine innerLeading {
        startPoint = geometry.rootLeading;
        referencePlane = geometry.innerSupport;
        referenceLine = geometry.spanReference;
        angle = configuration.innerSweep;
        length = configuration.innerDistance;
    };
    module Geometry.Points.LineEndpoint middleLeading { line = geometry.innerLeading; };
    module Geometry.Planes.PlaneThroughPointNormal outerSupport {
        point = geometry.middleLeading;
        nx = 0; ny = sin(configuration.outerElevation); nz = -cos(configuration.outerElevation);
    };
    module Geometry.Curves.AngleNormalLine outerLeading {
        startPoint = geometry.middleLeading;
        referencePlane = geometry.outerSupport;
        referenceLine = geometry.spanReference;
        angle = configuration.outerSweep;
        length = configuration.outerDistance;
    };
    module Geometry.Points.LineEndpoint tipLeading { line = geometry.outerLeading; };
    module Geometry.Points.PointOffset middleTrailing {
        referencePoint = geometry.middleLeading;
        dx = midpoint(geometry.sectionProfile.airfoil.samples[0], geometry.sectionProfile.airfoil.samples[160])[0] - geometry.sectionProfile.airfoil.samples[80][0];
        dy = midpoint(geometry.sectionProfile.airfoil.samples[0], geometry.sectionProfile.airfoil.samples[160])[1] - geometry.sectionProfile.airfoil.samples[80][1];
        dz = midpoint(geometry.sectionProfile.airfoil.samples[0], geometry.sectionProfile.airfoil.samples[160])[2] - geometry.sectionProfile.airfoil.samples[80][2];
    };
    module Geometry.Points.PointOffset tipTrailing {
        referencePoint = geometry.tipLeading;
        dx = configuration.tipScale * (midpoint(geometry.sectionProfile.airfoil.samples[0], geometry.sectionProfile.airfoil.samples[160])[0] - geometry.sectionProfile.airfoil.samples[80][0]);
        dy = configuration.tipScale * (midpoint(geometry.sectionProfile.airfoil.samples[0], geometry.sectionProfile.airfoil.samples[160])[1] - geometry.sectionProfile.airfoil.samples[80][1]);
        dz = configuration.tipScale * (midpoint(geometry.sectionProfile.airfoil.samples[0], geometry.sectionProfile.airfoil.samples[160])[2] - geometry.sectionProfile.airfoil.samples[80][2]);
    };
    module Geometry.Curves.TwoPointLine rootChord { startPoint = geometry.rootLeading; endPoint = geometry.rootTrailing; };
    module Geometry.Curves.TwoPointLine middleChord { startPoint = geometry.middleLeading; endPoint = geometry.middleTrailing; };
    module Geometry.Curves.TwoPointLine tipChord { startPoint = geometry.tipLeading; endPoint = geometry.tipTrailing; };
    module Geometry.Curves.TwoPointLine innerTrailing { startPoint = geometry.rootTrailing; endPoint = geometry.middleTrailing; };
    module Geometry.Curves.TwoPointLine outerTrailing { startPoint = geometry.middleTrailing; endPoint = geometry.tipTrailing; };
    module Geometry.Assembly.GeometryGroup wingSkeleton {
      members = [geometry.rootChord, geometry.middleChord, geometry.tipChord,
                 geometry.innerLeading, geometry.outerLeading,
                 geometry.innerTrailing, geometry.outerTrailing];
    };
    module Geometry.Assembly.GeometryGroup wingAssembly {
      members = [geometry.rootSection, geometry.middleSection,
                 geometry.tipSection, geometry.wingSkeleton];
    };
    relationships {
      relation SectionConnectivity inner { from rootSection; to middleSection; origin Provided; }
      relation SectionConnectivity outer { from middleSection; to tipSection; origin Provided; }
      relation MirrorSymmetry bilateral {
        target wingAssembly; frame world;
        planeOrigin [0 m, 0 m, 0 m]; planeNormal [0, 1, 0];
        origin Provided;
      }
    }
  }




  annotation {
    diagram {
      canvas width 1100 height 640;
      place sectionProfile x 80 y 260;
      place rootSection x 380 y 100;
      place middleSection x 380 y 280;
      place tipSection x 380 y 460;
      place wingSkeleton x 760 y 280;
    }
    preferredView diagram;
  }
}
