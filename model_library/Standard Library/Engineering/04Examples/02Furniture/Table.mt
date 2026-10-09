MT Table {
  naturalLanguage {
    summary "Composes a table from one top and four separately identifiable legs.";
    concepts {
      PhysicalArchitecture.Product;
    }
  }

  engineering {
    module Engineering.Furniture.TableTop top;
    module Engineering.Furniture.Leg frontLeftLeg;
    module Engineering.Furniture.Leg frontRightLeg;
    module Engineering.Furniture.Leg rearLeftLeg;
    module Engineering.Furniture.Leg rearRightLeg;
    relationships {
      frontLeftLeg AttachedTo top;
      frontRightLeg AttachedTo top;
      rearLeftLeg AttachedTo top;
      rearRightLeg AttachedTo top;
    }
    connections {
      connect top.frontLeftLegPort to frontLeftLeg.rootPort;
      connect top.frontRightLegPort to frontRightLeg.rootPort;
      connect top.rearLeftLegPort to rearLeftLeg.rootPort;
      connect top.rearRightLegPort to rearRightLeg.rootPort;
    }
  }

  annotation {
    diagram {
      canvas width 1000 height 650;
      place top x 400 y 100;
      place frontLeftLeg x 120 y 390;
      place frontRightLeg x 350 y 390;
      place rearLeftLeg x 580 y 390;
      place rearRightLeg x 810 y 390;
    }
    preferredView diagram;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}
