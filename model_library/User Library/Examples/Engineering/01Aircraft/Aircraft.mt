MT Aircraft {
  naturalLanguage {
    summary "Composes a conventional twin-engine aircraft from first-level physical assemblies.";
    aliases {
      "airplane";
      "twin-engine aircraft";
    }
    concepts {
      PhysicalArchitecture.Product;
    }
  }

  engineering {
    module Engineering.Aircraft.Fuselage fuselage;
    module Engineering.Aircraft.Wing leftWing;
    module Engineering.Aircraft.Wing rightWing;
    module Engineering.Aircraft.Engine leftEngine;
    module Engineering.Aircraft.Engine rightEngine;
    module Engineering.Aircraft.HorizontalStabilizer leftHorizontalTail;
    module Engineering.Aircraft.HorizontalStabilizer rightHorizontalTail;
    module Engineering.Aircraft.VerticalStabilizer verticalTail;
    module Engineering.Aircraft.LandingGear landingGear;
    relationships {
      leftWing AttachedTo fuselage role "Left wing root attaches to the fuselage wing box";
      rightWing AttachedTo fuselage role "Right wing root attaches to the fuselage wing box";
      leftEngine AttachedTo leftWing role "Left engine mount attaches below the left wing";
      rightEngine AttachedTo rightWing role "Right engine mount attaches below the right wing";
      leftHorizontalTail AttachedTo fuselage role "Left horizontal tail attaches at the aft fuselage";
      rightHorizontalTail AttachedTo fuselage role "Right horizontal tail attaches at the aft fuselage";
      verticalTail AttachedTo fuselage role "Vertical tail attaches at the aft upper fuselage";
      landingGear AttachedTo fuselage role "Landing gear assembly attaches to primary structure";
    }
    connections {
      connect fuselage.leftWingPort to leftWing.rootPort;
      connect fuselage.rightWingPort to rightWing.rootPort;
      connect leftWing.enginePort to leftEngine.mountPort;
      connect rightWing.enginePort to rightEngine.mountPort;
      connect fuselage.leftTailPort to leftHorizontalTail.rootPort;
      connect fuselage.rightTailPort to rightHorizontalTail.rootPort;
      connect fuselage.verticalTailPort to verticalTail.rootPort;
      connect fuselage.landingGearPort to landingGear.bodyPort;
    }
  }

  annotation {
    diagram {
      canvas width 1200 height 760;
      place fuselage x 480 y 300;
      place leftWing x 190 y 180;
      place rightWing x 770 y 180;
      place leftEngine x 190 y 430;
      place rightEngine x 770 y 430;
      place leftHorizontalTail x 270 y 600;
      place rightHorizontalTail x 690 y 600;
      place verticalTail x 520 y 610;
      place landingGear x 510 y 450;
    }
    preferredView diagram;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}
