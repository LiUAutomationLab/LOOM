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
    summary "Three placed cross-sections with a shared sampled profile and a derived straight-line skeleton.";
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

  geometryObjects {
    conventions {
      dimension 3;
      handedness Right;
      lengthUnit m;
      angleUnit deg;
      vectorConvention Column;
      transformOrder [Translation, Rotation, Scale];
      rotationFormat QuaternionXYZW;
    }

    module Sandbox.DescriptorReview.Profiles.SourceAirfoil sectionProfile;

    frame CoordinateFrame world {
      parent none;
      translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1];
    }
    frame CoordinateFrame fuselageFrame {
      parent world;
      translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1];
    }
    frame CoordinateFrame wingFrame {
      parent fuselageFrame;
      translation [configuration.offsetX, 0 m, configuration.offsetZ];
      rotation [0, 0, 0, 1]; scale [1, 1, 1];
    }
    frame CoordinateFrame rootSectionFrame {
      parent wingFrame;
      translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1];
    }
    frame CoordinateFrame middleSectionFrame {
      parent wingFrame;
      // Positioning angles determine translation, not section orientation.
      translation [
        configuration.innerDistance * sin(configuration.innerSweep),
        configuration.innerDistance * cos(configuration.innerSweep) * cos(configuration.innerElevation),
        configuration.innerDistance * cos(configuration.innerSweep) * sin(configuration.innerElevation)
      ];
      rotation [0, 0, 0, 1]; scale [1, 1, 1];
    }
    frame CoordinateFrame tipSectionFrame {
      parent wingFrame;
      translation middleSectionFrame.translation + [
        configuration.outerDistance * sin(configuration.outerSweep),
        configuration.outerDistance * cos(configuration.outerSweep) * cos(configuration.outerElevation),
        configuration.outerDistance * cos(configuration.outerSweep) * sin(configuration.outerElevation)
      ];
      rotation [0, 0, 0, 1]; scale [1, 1, 1];
    }
    frame CoordinateFrame rootProfileFrame {
      parent rootSectionFrame;
      translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1];
    }
    frame CoordinateFrame middleProfileFrame {
      parent middleSectionFrame;
      translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1];
    }
    frame CoordinateFrame tipProfileFrame {
      parent tipSectionFrame;
      scale [configuration.tipScale, configuration.tipScale, configuration.tipScale];
      translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1];
    }

    object CrossSection rootSection {
      sourceId "Wing_Sec1";
      owner wing; frame rootSectionFrame;
      profile sectionProfile.airfoil; profileFrame rootProfileFrame;
      origin Provided; state Resolved;
    }
    object CrossSection middleSection {
      sourceId "Wing_Sec2";
      owner wing; frame middleSectionFrame;
      profile sectionProfile.airfoil; profileFrame middleProfileFrame;
      origin Provided; state Resolved;
    }
    object CrossSection tipSection {
      sourceId "Wing_Sec3";
      owner wing; frame tipSectionFrame;
      profile sectionProfile.airfoil; profileFrame tipProfileFrame;
      origin Provided; state Resolved;
    }

    // These are skeleton landmarks, not imported continuous boundary curves.
    object Point rootLeading { frame rootProfileFrame; origin Derived; state Resolved; }
    object Point rootTrailing { frame rootProfileFrame; origin Derived; state Resolved; }
    object Point middleLeading { frame middleProfileFrame; origin Derived; state Resolved; }
    object Point middleTrailing { frame middleProfileFrame; origin Derived; state Resolved; }
    object Point tipLeading { frame tipProfileFrame; origin Derived; state Resolved; }
    object Point tipTrailing { frame tipProfileFrame; origin Derived; state Resolved; }

    object Line rootChord { origin Derived; state Resolved; }
    object Line middleChord { origin Derived; state Resolved; }
    object Line tipChord { origin Derived; state Resolved; }
    object Line innerLeading { origin Derived; state Resolved; }
    object Line outerLeading { origin Derived; state Resolved; }
    object Line innerTrailing { origin Derived; state Resolved; }
    object Line outerTrailing { origin Derived; state Resolved; }

    object GeometricAssembly wingSkeleton {
      owner wing; frame wingFrame; origin Derived; state Resolved;
      members [rootChord, middleChord, tipChord, innerLeading, outerLeading, innerTrailing, outerTrailing];
    }
    object GeometricAssembly wingAssembly {
      owner wing; frame wingFrame; origin Provided; state Resolved;
      members [rootSection, middleSection, tipSection, wingSkeleton];
    }


    relationships {
      relation SectionConnectivity inner {
        from rootSection; to middleSection; origin Provided;
      }
      relation SectionConnectivity outer {
        from middleSection; to tipSection; origin Provided;
      }
      relation MirrorSymmetry bilateral {
        target wingAssembly; frame world;
        planeOrigin [0 m, 0 m, 0 m]; planeNormal [0, 1, 0];
        origin Provided;
      }
    }
  }


  geometryMethods {
    module Geometry.Points.PointXYZ rootLeadingM = geometryObjects.rootLeading;
    rootLeadingM.x = geometryObjects.sectionProfile.airfoil.samples[80][0];
    rootLeadingM.y = geometryObjects.sectionProfile.airfoil.samples[80][1];
    rootLeadingM.z = geometryObjects.sectionProfile.airfoil.samples[80][2];

    module Geometry.Points.PointXYZ rootTrailingM = geometryObjects.rootTrailing;
    rootTrailingM.x = midpoint(geometryObjects.sectionProfile.airfoil.samples[0], geometryObjects.sectionProfile.airfoil.samples[160])[0];
    rootTrailingM.y = midpoint(geometryObjects.sectionProfile.airfoil.samples[0], geometryObjects.sectionProfile.airfoil.samples[160])[1];
    rootTrailingM.z = midpoint(geometryObjects.sectionProfile.airfoil.samples[0], geometryObjects.sectionProfile.airfoil.samples[160])[2];

    module Geometry.Points.PointXYZ middleLeadingM = geometryObjects.middleLeading;
    middleLeadingM.x = geometryObjects.sectionProfile.airfoil.samples[80][0];
    middleLeadingM.y = geometryObjects.sectionProfile.airfoil.samples[80][1];
    middleLeadingM.z = geometryObjects.sectionProfile.airfoil.samples[80][2];

    module Geometry.Points.PointXYZ middleTrailingM = geometryObjects.middleTrailing;
    middleTrailingM.x = midpoint(geometryObjects.sectionProfile.airfoil.samples[0], geometryObjects.sectionProfile.airfoil.samples[160])[0];
    middleTrailingM.y = midpoint(geometryObjects.sectionProfile.airfoil.samples[0], geometryObjects.sectionProfile.airfoil.samples[160])[1];
    middleTrailingM.z = midpoint(geometryObjects.sectionProfile.airfoil.samples[0], geometryObjects.sectionProfile.airfoil.samples[160])[2];

    module Geometry.Points.PointXYZ tipLeadingM = geometryObjects.tipLeading;
    tipLeadingM.x = geometryObjects.sectionProfile.airfoil.samples[80][0];
    tipLeadingM.y = geometryObjects.sectionProfile.airfoil.samples[80][1];
    tipLeadingM.z = geometryObjects.sectionProfile.airfoil.samples[80][2];

    module Geometry.Points.PointXYZ tipTrailingM = geometryObjects.tipTrailing;
    tipTrailingM.x = midpoint(geometryObjects.sectionProfile.airfoil.samples[0], geometryObjects.sectionProfile.airfoil.samples[160])[0];
    tipTrailingM.y = midpoint(geometryObjects.sectionProfile.airfoil.samples[0], geometryObjects.sectionProfile.airfoil.samples[160])[1];
    tipTrailingM.z = midpoint(geometryObjects.sectionProfile.airfoil.samples[0], geometryObjects.sectionProfile.airfoil.samples[160])[2];

    module Geometry.Curves.TwoPointLine rootChordM = geometryObjects.rootChord;
    rootChordM.startPoint = geometryObjects.rootLeading;
    rootChordM.endPoint = geometryObjects.rootTrailing;

    module Geometry.Curves.TwoPointLine middleChordM = geometryObjects.middleChord;
    middleChordM.startPoint = geometryObjects.middleLeading;
    middleChordM.endPoint = geometryObjects.middleTrailing;

    module Geometry.Curves.TwoPointLine tipChordM = geometryObjects.tipChord;
    tipChordM.startPoint = geometryObjects.tipLeading;
    tipChordM.endPoint = geometryObjects.tipTrailing;

    module Geometry.Curves.TwoPointLine innerLeadingM = geometryObjects.innerLeading;
    innerLeadingM.startPoint = geometryObjects.rootLeading;
    innerLeadingM.endPoint = geometryObjects.middleLeading;

    module Geometry.Curves.TwoPointLine outerLeadingM = geometryObjects.outerLeading;
    outerLeadingM.startPoint = geometryObjects.middleLeading;
    outerLeadingM.endPoint = geometryObjects.tipLeading;

    module Geometry.Curves.TwoPointLine innerTrailingM = geometryObjects.innerTrailing;
    innerTrailingM.startPoint = geometryObjects.rootTrailing;
    innerTrailingM.endPoint = geometryObjects.middleTrailing;

    module Geometry.Curves.TwoPointLine outerTrailingM = geometryObjects.outerTrailing;
    outerTrailingM.startPoint = geometryObjects.middleTrailing;
    outerTrailingM.endPoint = geometryObjects.tipTrailing;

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
