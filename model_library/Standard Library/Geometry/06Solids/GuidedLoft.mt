MT GuidedLoft {
  naturalLanguage {
    summary "Creates a lofted solid through an ordered set of profile planes and along optional guide curves.";
    concepts {
      Geometry.Solid;
    }
  }

  methodSignature {
    input Profile profiles cardinality [2, *];
    input Curve guideCurves cardinality [0, *];
    output Solid solid;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.ProfileSetInterface sections;
    module Geometry.Interfaces.CurveSetInterface guides;
    module Geometry.Interfaces.SolidInterface resultInterface;
    require interface sections.contract as sectionsPort cardinality [1, 1];
    require interface guides.contract as guidesPort cardinality [0, 1];
    expose interface resultInterface.contract as solidPort cardinality [0, 64];
    output Solid solid {
      requires {
        sectionsPort;
      }
      realization auto;
    }


    operation guidedLoft;
    arguments {
      profiles = collect(
        sections.contract.profiles[i].profile,
        i = 1..count(sections.contract.profiles)
      );
      planes = collect(
        sections.contract.profiles[i].plane,
        i = 1..count(sections.contract.profiles)
      );
      guides = collect(
        guides.contract.curves[i],
        i = 1..count(guides.contract.curves)
      );
    }
    bindings {
      resultInterface.contract.solid = solid;
    }

  }

}
