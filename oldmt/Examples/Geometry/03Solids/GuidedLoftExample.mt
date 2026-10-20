MT GuidedLoftExample {
  naturalLanguage {
    summary "Declares two positioned profile sections lofted along a guide curve; solid realization requires a CAD backend.";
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
      tipProfile.anchor.contract.plane = planeAt(YZ, 8 m);
      tipProfile.width = 1.5 m;
      tipProfile.height = 0.5 m;
      guide.guideInput.contract.points = points(
        point3D(0 m, 0 m, 0 m),
        point3D(4 m, 1.2 m, 0.7 m),
        point3D(8 m, 2 m, 1 m)
      );
      loft.sections.contract.profiles = profilePlanes(
        profilePlane(rootProfile.profile, standardPlane(YZ)),
        profilePlane(tipProfile.profile, planeAt(YZ, 8 m))
      );
      loft.guides.contract.curves = curves(guide.guide);
      solid = loft.solid;
    }

  }


}
