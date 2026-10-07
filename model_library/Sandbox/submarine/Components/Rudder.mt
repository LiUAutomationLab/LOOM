MT Rudder {
  descriptor { version "0.4"; usage Instance; designId "submarine"; componentId "rudder"; savedRevision 28; }
  naturalLanguage { summary "Underwater vessel for maritime operations"; }
  configuration {
    parameter Length span default 2.5 m;
    parameter Length chord default 1.2 m;
    parameter Length thickness default 0.15 m;
  }
  engineering {
    product product { label "Kilo-class Submarine"; }
    function provide_buoyancy { label "Provide buoyancy"; }
    function provide_hydrodynamic_lift { label "Provide hydrodynamic lift"; }
    function provide_directional_control { label "Provide directional control"; }
    function provide_propulsion { label "Provide propulsion"; }
    function provide_structural_housing { label "Provide structural housing"; }
    component main_hull { label "Main Outer Hull"; parent product; quantity 1; role "Primary pressure hull and structural body"; functions [provide_buoyancy, provide_structural_housing]; }
    component sail { label "Sail"; parent main_hull; quantity 1; role "Conning tower and sensor housing"; functions [provide_structural_housing]; }
    component sail_planes { label "Sail Planes"; parent sail; quantity 2; role "Hydroplanes for depth control"; functions [provide_hydrodynamic_lift]; }
    component rudder { label "Rudder"; parent main_hull; quantity 1; role "Rear steering plane"; functions [provide_directional_control]; geometry geometryObjects; }
    component stern_planes { label "Stern Planes"; parent main_hull; quantity 2; role "Rear hydroplanes for depth control"; functions [provide_hydrodynamic_lift]; }
    component propeller { label "Propeller"; parent main_hull; quantity 1; role "Propulsion screw"; functions [provide_propulsion]; }
    relationship AttachedTo sail_on_hull { from sail; to main_hull; role "Sail mounted on top of hull"; }
    relationship AttachedTo sail_planes_on_sail { from sail_planes; to sail; role "Planes attached to sail structure"; }
    relationship AttachedTo rudder_at_stern { from rudder; to main_hull; role "Rudder attached to rear of hull"; }
    relationship AttachedTo stern_planes_at_stern { from stern_planes; to main_hull; role "Stern planes attached to rear of hull"; }
    relationship AttachedTo propeller_at_stern { from propeller; to main_hull; role "Propeller attached to rear of hull"; }
  }
  geometryObjects {
    conventions { lengthUnit m; angleUnit rad; handedness Right; }
    frame CoordinateFrame modelWorld { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    object Surface surface {
      owner rudder; label "Rudder Surface"; origin Derived; state Resolved; frame modelWorld;
    }
    object Profile surface_startprofile_1 {
      owner rudder; label "startProfile 1"; origin Derived; state Resolved; frame modelWorld;
    }
    object Profile surface_endprofile_1 {
      owner rudder; label "endProfile 1"; origin Derived; state Placeholder; frame modelWorld;
    }
    object Curve surface_guidea_1 {
      owner rudder; label "guideA 1"; origin Derived; state Placeholder; frame modelWorld;
    }
    object Curve surface_guideb_1 {
      owner rudder; label "guideB 1"; origin Derived; state Placeholder; frame modelWorld;
    }
    object Curve surface_startprofile_1_boundarycurves_1 {
      owner rudder; label "boundaryCurves 1"; origin Derived; state Resolved; frame modelWorld;
    }
    object Curve surface_startprofile_1_boundarycurves_2 {
      owner rudder; label "boundaryCurves 2"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point surface_startprofile_1_boundarycurves_1_points_1 {
      owner rudder; label "points 1"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point surface_startprofile_1_boundarycurves_1_points_2 {
      owner rudder; label "points 2"; origin Derived; state Resolved; frame modelWorld;
    }
    relationships {
    }
  }
  geometryMethods {
    geometryObjects.surface = module Geometry.Operations.MultiSectionSurface {
      startProfile = geometryObjects.surface_startprofile_1;
      endProfile = geometryObjects.surface_endprofile_1;
      guideA = geometryObjects.surface_guidea_1;
      guideB = geometryObjects.surface_guideb_1;
    };
    geometryObjects.surface_startprofile_1 = module Geometry.Profiles.ClosedProfile {
      boundaryCurves = [geometryObjects.surface_startprofile_1_boundarycurves_1, geometryObjects.surface_startprofile_1_boundarycurves_2];
    };
    geometryObjects.surface_startprofile_1_boundarycurves_1 = module Geometry.Curves.SplineCurve {
      splineType = configuration.splineType;
      closed = configuration.closed;
      points = [geometryObjects.surface_startprofile_1_boundarycurves_1_points_1, geometryObjects.surface_startprofile_1_boundarycurves_1_points_2];
    };
    geometryObjects.surface_startprofile_1_boundarycurves_1_points_1 = module Geometry.Points.PointXYZ {
      x = configuration.x;
      y = configuration.y;
      z = configuration.z;
    };
    geometryObjects.surface_startprofile_1_boundarycurves_1_points_2 = module Geometry.Points.PointXYZ {
      x = configuration.x;
      y = anchor(rudder_surface_startprofile_1_boundarycurves_1_points_1.y) + configuration.span;
      z = configuration.z;
    };
    geometryObjects.surface_startprofile_1_boundarycurves_2 = module Geometry.Curves.SplineCurve {
      splineType = configuration.splineType;
      closed = configuration.closed;
      points = [geometryObjects.surface_startprofile_1_boundarycurves_1_points_1, geometryObjects.surface_startprofile_1_boundarycurves_1_points_2];
    };
  }
  annotation {
    identities {
      object "surface" id "rudder_surface";
      object "surface_startprofile_1" id "rudder_surface_startprofile_1";
      object "surface_endprofile_1" id "rudder_surface_endprofile_1";
      object "surface_guidea_1" id "rudder_surface_guidea_1";
      object "surface_guideb_1" id "rudder_surface_guideb_1";
      object "surface_startprofile_1_boundarycurves_1" id "rudder_surface_startprofile_1_boundarycurves_1";
      object "surface_startprofile_1_boundarycurves_2" id "rudder_surface_startprofile_1_boundarycurves_2";
      object "surface_startprofile_1_boundarycurves_1_points_1" id "rudder_surface_startprofile_1_boundarycurves_1_points_1";
      object "surface_startprofile_1_boundarycurves_1_points_2" id "rudder_surface_startprofile_1_boundarycurves_1_points_2";
      parameter "span" id "rudder_span";
      parameter "chord" id "rudder_chord";
      parameter "thickness" id "rudder_thickness";
      method "surface" catalog "method_multisectionsurface_multisectionsurface" id "rudder_surface_multisectionsurface";
      method "surface_startprofile_1" catalog "method_closedprofile_createclosedprofile" id "rudder_surface_startprofile_1_closedprofile";
      method "surface_startprofile_1_boundarycurves_1" catalog "method_splinecurve_createspline" id "rudder_surface_startprofile_1_boundarycurves_1_splinecurve";
      method "surface_startprofile_1_boundarycurves_1_points_1" catalog "method_pointxyz_pointxyz" id "rudder_surface_startprofile_1_boundarycurves_1_points_1_pointxyz";
      method "surface_startprofile_1_boundarycurves_1_points_2" catalog "method_pointxyz_pointxyz" id "rudder_surface_startprofile_1_boundarycurves_1_points_2_pointxyz";
      method "surface_startprofile_1_boundarycurves_2" catalog "method_splinecurve_createspline" id "rudder_surface_startprofile_1_boundarycurves_2_splinecurve";
    }
    diagram {
      place rudder_chord x -98.03290552525874 y -485.93091883517144;
      place rudder_span x -1295.3266278345798 y 260.97035858372936;
      place rudder_surface x 1151.96198492113 y 261.9803793141316;
      place rudder_surface_endprofile_1 x 596.96198492113 y 169.28004542431526;
      place rudder_surface_guidea_1 x 601.5563087942519 y 489.0646864927627;
      place rudder_surface_guideb_1 x 591.2190800797277 y 672.1681923358345;
      place rudder_surface_multisectionsurface x 886.96198492113 y 261.9803793141316;
      place rudder_surface_startprofile_1 x 606.1506326673738 y -14.972041387037002;
      place rudder_surface_startprofile_1_boundarycurves_1 x 55.108751873907806 y 2.179808507943754;
      place rudder_surface_startprofile_1_boundarycurves_1_points_1 x -503.84936733262623 y -67.472041387037;
      place rudder_surface_startprofile_1_boundarycurves_1_points_1_pointxyz x -811.0693055356559 y -227.1161827172425;
      place rudder_surface_startprofile_1_boundarycurves_1_points_2 x -503.84936733262623 y 37.527958612963;
      place rudder_surface_startprofile_1_boundarycurves_1_points_2_pointxyz x -779.4043518833836 y 87.66413522906058;
      place rudder_surface_startprofile_1_boundarycurves_1_splinecurve x -225.72372495222828 y -69.06633720966863;
      place rudder_surface_startprofile_1_boundarycurves_2 x 48.72129049701434 y 316.1957379361596;
      place rudder_surface_startprofile_1_boundarycurves_2_splinecurve x -216.27870950298566 y 316.1957379361596;
      place rudder_surface_startprofile_1_closedprofile x 341.15063266737377 y -14.972041387037002;
      place rudder_thickness x -98.03290552525874 y -365.93091883517144;
    }
  }
}
