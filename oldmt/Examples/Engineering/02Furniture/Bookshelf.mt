MT Bookshelf {
  naturalLanguage {
    summary "Composes four shelves and four continuous legs with three equal vertical shelf intervals.";
    concepts {
      PhysicalArchitecture.Product;
      PhysicalArchitecture.Enclosure;
    }
  }

  configuration {
    parameter Length shelfSpacing domain [0.05 m, 1 m] default 0.35 m;
    derived Length legHeight domain [0.15 m, 3 m];
    relations {
      legHeight = 3 * shelfSpacing;
      frontLeftLeg.height = legHeight;
      frontRightLeg.height = legHeight;
      rearLeftLeg.height = legHeight;
      rearRightLeg.height = legHeight;
    }
  }

  engineering {
    module Engineering.Furniture.Shelf bottomShelf;
    module Engineering.Furniture.Shelf lowerShelf;
    module Engineering.Furniture.Shelf upperShelf;
    module Engineering.Furniture.Shelf topShelf;
    module Engineering.Furniture.Leg frontLeftLeg;
    module Engineering.Furniture.Leg frontRightLeg;
    module Engineering.Furniture.Leg rearLeftLeg;
    module Engineering.Furniture.Leg rearRightLeg;
    relationships {
      bottomShelf AttachedTo frontLeftLeg;
      bottomShelf AttachedTo frontRightLeg;
      bottomShelf AttachedTo rearLeftLeg;
      bottomShelf AttachedTo rearRightLeg;
      lowerShelf AttachedTo frontLeftLeg;
      lowerShelf AttachedTo frontRightLeg;
      lowerShelf AttachedTo rearLeftLeg;
      lowerShelf AttachedTo rearRightLeg;
      upperShelf AttachedTo frontLeftLeg;
      upperShelf AttachedTo frontRightLeg;
      upperShelf AttachedTo rearLeftLeg;
      upperShelf AttachedTo rearRightLeg;
      topShelf AttachedTo frontLeftLeg;
      topShelf AttachedTo frontRightLeg;
      topShelf AttachedTo rearLeftLeg;
      topShelf AttachedTo rearRightLeg;
    }
  }

  annotation {
    diagram {
      canvas width 1100 height 720;
      place bottomShelf x 160 y 560;
      place lowerShelf x 160 y 410;
      place upperShelf x 160 y 260;
      place topShelf x 160 y 110;
      place frontLeftLeg x 640 y 170;
      place frontRightLeg x 820 y 170;
      place rearLeftLeg x 640 y 430;
      place rearRightLeg x 820 y 430;
    }
    preferredView diagram;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}
