MT GuidedLoftExample {
  naturalLanguage {
    summary "Demonstrates a visible pair of profile sections lofted along a guide curve.";
    concepts {
      Geometry.Example;
      Geometry.Solid;
    }
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    output Solid solid {
      realization auto;
    }


    module Geometry.Profiles.RectangleProfile rootProfile;
    module Geometry.Profiles.RectangleProfile tipProfile;
    module Geometry.Curves.GuideCurve guide;
    module Geometry.Solids.GuidedLoft loft;
    bindings {
      rootProfile.anchor.contract.point = point3D(0 m, 0 m, 0 m);
      rootProfile.anchor.contract.plane = standardPlane(YZ);
      rootProfile.width = 3 m;
      rootProfile.height = 1 m;
      tipProfile.anchor.contract.point = point3D(8 m, 2 m, 1 m);
      tipProfile.anchor.contract.plane = standardPlane(YZ);
      tipProfile.width = 1.5 m;
      tipProfile.height = 0.5 m;
      guide.guideInput.contract.points = points(
        point3D(0 m, 0 m, 0 m),
        point3D(4 m, 1.2 m, 0.7 m),
        point3D(8 m, 2 m, 1 m)
      );
      loft.sections.contract.profiles = profiles(
        profilePlane(rootProfile.profile, standardPlane(YZ)),
        profilePlane(tipProfile.profile, standardPlane(YZ))
      );
      loft.guides.contract.curves = curves(guide.guide);
    }

  }


}
