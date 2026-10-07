MT Sail {
  descriptor { version "0.4"; usage Instance; designId "submarine"; componentId "sail"; savedRevision 26; }
  naturalLanguage { summary "Underwater vessel for maritime operations"; }
  configuration {
    parameter Length height default 4.5 m;
    parameter Length width default 3.2 m;
    parameter Length base_thickness default 0.4 m;
  }
  engineering {
    product product { label "Kilo-class Submarine"; }
    function provide_buoyancy { label "Provide buoyancy"; }
    function provide_hydrodynamic_lift { label "Provide hydrodynamic lift"; }
    function provide_directional_control { label "Provide directional control"; }
    function provide_propulsion { label "Provide propulsion"; }
    function provide_structural_housing { label "Provide structural housing"; }
    component main_hull { label "Main Outer Hull"; parent product; quantity 1; role "Primary pressure hull and structural body"; functions [provide_buoyancy, provide_structural_housing]; }
    component sail { label "Sail"; parent main_hull; quantity 1; role "Conning tower and sensor housing"; functions [provide_structural_housing]; geometry geometryObjects; }
    component sail_planes { label "Sail Planes"; parent sail; quantity 2; role "Hydroplanes for depth control"; functions [provide_hydrodynamic_lift]; }
    component rudder { label "Rudder"; parent main_hull; quantity 1; role "Rear steering plane"; functions [provide_directional_control]; }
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
    object Surface outer_surface {
      owner sail; label "Sail Outer Surface"; origin Derived; state Resolved; frame modelWorld;
    }
    object Profile outer_surface_profile1_1 {
      owner sail; label "profile1 1"; origin Derived; state Resolved; frame modelWorld;
    }
    object Profile outer_surface_profile2_1 {
      owner sail; label "profile2 1"; origin Derived; state Resolved; frame modelWorld;
    }
    object Curve outer_surface_guidecurve1_1 {
      owner sail; label "guideCurve1 1"; origin Derived; state Resolved; frame modelWorld;
    }
    object Curve outer_surface_guidecurve2_1 {
      owner sail; label "guideCurve2 1"; origin Derived; state Resolved; frame modelWorld;
    }
    object Curve outer_surface_profile1_1_boundarycurves_1 {
      owner sail; label "boundaryCurves 1"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point outer_surface_profile1_1_boundarycurves_1_points_1 {
      owner sail; label "points 1"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point outer_surface_profile1_1_boundarycurves_1_points_2 {
      owner sail; label "points 2"; origin Derived; state Resolved; frame modelWorld;
    }
    object Curve outer_surface_profile1_1_boundarycurves_1_copy {
      owner sail; label "boundaryCurves 1 copy"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point outer_surface_profile1_1_boundarycurves_1_points_1_copy {
      owner sail; label "points 1 copy"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point outer_surface_profile1_1_boundarycurves_1_points_2_copy {
      owner sail; label "points 2 copy"; origin Derived; state Resolved; frame modelWorld;
    }
    object Curve outer_surface_profile1_1_boundarycurves_1_copy_2 {
      owner sail; label "boundaryCurves 1 copy"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point outer_surface_profile1_1_boundarycurves_1_points_1_copy_2 {
      owner sail; label "points 1 copy"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point outer_surface_profile1_1_boundarycurves_1_points_2_copy_2 {
      owner sail; label "points 2 copy"; origin Derived; state Resolved; frame modelWorld;
    }
    object Curve outer_surface_profile1_1_boundarycurves_1_copy_copy {
      owner sail; label "boundaryCurves 1 copy copy"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point outer_surface_profile1_1_boundarycurves_1_points_1_copy_copy {
      owner sail; label "points 1 copy copy"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point outer_surface_profile1_1_boundarycurves_1_points_2_copy_copy {
      owner sail; label "points 2 copy copy"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point outer_surface_guidecurve1_1_startpoint_1 {
      owner sail; label "startPoint 1"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point outer_surface_guidecurve1_1_endpoint_1 {
      owner sail; label "endPoint 1"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point outer_surface_guidecurve2_1_startpoint_1 {
      owner sail; label "startPoint 1"; origin Derived; state Resolved; frame modelWorld;
    }
    object Point outer_surface_guidecurve2_1_endpoint_1 {
      owner sail; label "endPoint 1"; origin Derived; state Resolved; frame modelWorld;
    }
    relationships {
    }
  }
  geometryMethods {
    geometryObjects.outer_surface = module Geometry.Operations.MultiSectionSurface {
      profile1 = geometryObjects.outer_surface_profile1_1;
      profile2 = geometryObjects.outer_surface_profile2_1;
      guideCurve1 = geometryObjects.outer_surface_guidecurve1_1;
      guideCurve2 = geometryObjects.outer_surface_guidecurve2_1;
    };
    geometryObjects.outer_surface_profile1_1 = module Geometry.Profiles.ClosedProfile {
      boundaryCurves = [geometryObjects.outer_surface_profile1_1_boundarycurves_1, geometryObjects.outer_surface_profile1_1_boundarycurves_1_copy];
    };
    geometryObjects.outer_surface_profile1_1_boundarycurves_1 = module Geometry.Curves.SplineCurve {
      splineType = configuration.splineType;
      closed = configuration.closed;
      points = [geometryObjects.outer_surface_profile1_1_boundarycurves_1_points_1, geometryObjects.outer_surface_profile1_1_boundarycurves_1_points_2];
    };
    geometryObjects.outer_surface_profile1_1_boundarycurves_1_copy = module Geometry.Curves.SplineCurve {
      splineType = configuration.splineType;
      closed = configuration.closed;
      points = [geometryObjects.outer_surface_profile1_1_boundarycurves_1_points_1_copy, geometryObjects.outer_surface_profile1_1_boundarycurves_1_points_2_copy];
    };
    geometryObjects.outer_surface_profile1_1_boundarycurves_1_copy_2 = module Geometry.Curves.SplineCurve {
      splineType = configuration.splineType;
      closed = configuration.closed;
      points = [geometryObjects.outer_surface_profile1_1_boundarycurves_1_points_1_copy_2, geometryObjects.outer_surface_profile1_1_boundarycurves_1_points_2_copy_2];
    };
    geometryObjects.outer_surface_profile1_1_boundarycurves_1_copy_copy = module Geometry.Curves.SplineCurve {
      splineType = configuration.splineType;
      closed = configuration.closed;
      points = [geometryObjects.outer_surface_profile1_1_boundarycurves_1_points_1_copy_copy, geometryObjects.outer_surface_profile1_1_boundarycurves_1_points_2_copy_copy];
    };
    geometryObjects.outer_surface_profile2_1 = module Geometry.Profiles.ClosedProfile {
      boundaryCurves = [geometryObjects.outer_surface_profile1_1_boundarycurves_1_copy_2, geometryObjects.outer_surface_profile1_1_boundarycurves_1_copy_copy];
    };
    geometryObjects.outer_surface_guidecurve1_1 = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.outer_surface_guidecurve1_1_startpoint_1;
      endPoint = geometryObjects.outer_surface_guidecurve1_1_endpoint_1;
    };
    geometryObjects.outer_surface_guidecurve2_1 = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.outer_surface_guidecurve2_1_startpoint_1;
      endPoint = geometryObjects.outer_surface_guidecurve2_1_endpoint_1;
    };
    geometryObjects.outer_surface_profile1_1_boundarycurves_1_points_1_copy_2 = module Geometry.Points.PointXYZ {
      x = configuration.x;
      y = configuration.y;
      z = configuration.z;
    };
    geometryObjects.outer_surface_profile1_1_boundarycurves_1_points_2_copy_2 = module Geometry.Points.PointXYZ {
      x = configuration.x;
      y = configuration.y;
      z = configuration.z;
    };
    geometryObjects.outer_surface_profile1_1_boundarycurves_1_points_1_copy_copy = module Geometry.Points.PointXYZ {
      x = configuration.x;
      y = configuration.y;
      z = configuration.z;
    };
    geometryObjects.outer_surface_profile1_1_boundarycurves_1_points_2_copy_copy = module Geometry.Points.PointXYZ {
      x = configuration.x;
      y = configuration.y;
      z = configuration.z;
    };
    geometryObjects.outer_surface_profile1_1_boundarycurves_1_points_2_copy = module Geometry.Points.PointXYZ {
      x = configuration.x;
      y = configuration.y;
      z = configuration.z;
    };
    geometryObjects.outer_surface_profile1_1_boundarycurves_1_points_1_copy = module Geometry.Points.PointXYZ {
      x = configuration.x;
      y = configuration.y;
      z = configuration.z;
    };
    geometryObjects.outer_surface_profile1_1_boundarycurves_1_points_2 = module Geometry.Points.PointXYZ {
      x = configuration.x;
      y = configuration.y;
      z = configuration.z;
    };
    geometryObjects.outer_surface_profile1_1_boundarycurves_1_points_1 = module Geometry.Points.PointXYZ {
      x = configuration.x;
      y = configuration.y;
      z = configuration.z;
    };
    geometryObjects.outer_surface_guidecurve1_1_startpoint_1 = module Geometry.Points.PointXYZ {
      x = configuration.x;
      y = configuration.y;
      z = configuration.z;
    };
    geometryObjects.outer_surface_guidecurve1_1_endpoint_1 = module Geometry.Points.PointXYZ {
      x = configuration.x;
      y = configuration.y;
      z = configuration.z;
    };
    geometryObjects.outer_surface_guidecurve2_1_startpoint_1 = module Geometry.Points.PointXYZ {
      x = configuration.x;
      y = configuration.y;
      z = configuration.z;
    };
    geometryObjects.outer_surface_guidecurve2_1_endpoint_1 = module Geometry.Points.PointXYZ {
      x = configuration.x;
      y = configuration.y;
      z = configuration.z;
    };
  }
  annotation {
    identities {
      object "outer_surface" id "sail_outer_surface";
      object "outer_surface_profile1_1" id "sail_outer_surface_profile1_1";
      object "outer_surface_profile2_1" id "sail_outer_surface_profile2_1";
      object "outer_surface_guidecurve1_1" id "sail_outer_surface_guidecurve1_1";
      object "outer_surface_guidecurve2_1" id "sail_outer_surface_guidecurve2_1";
      object "outer_surface_profile1_1_boundarycurves_1" id "sail_outer_surface_profile1_1_boundarycurves_1";
      object "outer_surface_profile1_1_boundarycurves_1_points_1" id "sail_outer_surface_profile1_1_boundarycurves_1_points_1";
      object "outer_surface_profile1_1_boundarycurves_1_points_2" id "sail_outer_surface_profile1_1_boundarycurves_1_points_2";
      object "outer_surface_profile1_1_boundarycurves_1_copy" id "sail_outer_surface_profile1_1_boundarycurves_1_copy";
      object "outer_surface_profile1_1_boundarycurves_1_points_1_copy" id "sail_outer_surface_profile1_1_boundarycurves_1_points_1_copy";
      object "outer_surface_profile1_1_boundarycurves_1_points_2_copy" id "sail_outer_surface_profile1_1_boundarycurves_1_points_2_copy";
      object "outer_surface_profile1_1_boundarycurves_1_copy_2" id "sail_outer_surface_profile1_1_boundarycurves_1_copy_2";
      object "outer_surface_profile1_1_boundarycurves_1_points_1_copy_2" id "sail_outer_surface_profile1_1_boundarycurves_1_points_1_copy_2";
      object "outer_surface_profile1_1_boundarycurves_1_points_2_copy_2" id "sail_outer_surface_profile1_1_boundarycurves_1_points_2_copy_2";
      object "outer_surface_profile1_1_boundarycurves_1_copy_copy" id "sail_outer_surface_profile1_1_boundarycurves_1_copy_copy";
      object "outer_surface_profile1_1_boundarycurves_1_points_1_copy_copy" id "sail_outer_surface_profile1_1_boundarycurves_1_points_1_copy_copy";
      object "outer_surface_profile1_1_boundarycurves_1_points_2_copy_copy" id "sail_outer_surface_profile1_1_boundarycurves_1_points_2_copy_copy";
      object "outer_surface_guidecurve1_1_startpoint_1" id "sail_outer_surface_guidecurve1_1_startpoint_1";
      object "outer_surface_guidecurve1_1_endpoint_1" id "sail_outer_surface_guidecurve1_1_endpoint_1";
      object "outer_surface_guidecurve2_1_startpoint_1" id "sail_outer_surface_guidecurve2_1_startpoint_1";
      object "outer_surface_guidecurve2_1_endpoint_1" id "sail_outer_surface_guidecurve2_1_endpoint_1";
      parameter "height" id "sail_height";
      parameter "width" id "sail_width";
      parameter "base_thickness" id "sail_base_thickness";
      method "outer_surface" catalog "method_multisectionsurface_multisectionsurface" id "sail_outer_surface_multisectionsurface";
      method "outer_surface_profile1_1" catalog "method_closedprofile_createclosedprofile" id "sail_outer_surface_profile1_1_closedprofile";
      method "outer_surface_profile1_1_boundarycurves_1" catalog "method_splinecurve_createspline" id "sail_outer_surface_profile1_1_boundarycurves_1_splinecurve";
      method "outer_surface_profile1_1_boundarycurves_1_copy" catalog "method_splinecurve_createspline" id "sail_outer_surface_profile1_1_boundarycurves_1_splinecurve_copy";
      method "outer_surface_profile1_1_boundarycurves_1_copy_2" catalog "method_splinecurve_createspline" id "sail_outer_surface_profile1_1_boundarycurves_1_splinecurve_copy_2";
      method "outer_surface_profile1_1_boundarycurves_1_copy_copy" catalog "method_splinecurve_createspline" id "sail_outer_surface_profile1_1_boundarycurves_1_splinecurve_copy_copy";
      method "outer_surface_profile2_1" catalog "method_closedprofile_createclosedprofile" id "sail_outer_surface_profile2_1_closedprofile";
      method "outer_surface_guidecurve1_1" catalog "method_twopointline_linebetweenpoints" id "sail_outer_surface_guidecurve1_1_twopointline";
      method "outer_surface_guidecurve2_1" catalog "method_twopointline_linebetweenpoints" id "sail_outer_surface_guidecurve2_1_twopointline";
      method "outer_surface_profile1_1_boundarycurves_1_points_1_copy_2" catalog "method_pointxyz_pointxyz" id "sail_outer_surface_profile1_1_boundarycurves_1_points_1_copy_2_pointxyz";
      method "outer_surface_profile1_1_boundarycurves_1_points_2_copy_2" catalog "method_pointxyz_pointxyz" id "sail_outer_surface_profile1_1_boundarycurves_1_points_2_copy_2_pointxyz";
      method "outer_surface_profile1_1_boundarycurves_1_points_1_copy_copy" catalog "method_pointxyz_pointxyz" id "sail_outer_surface_profile1_1_boundarycurves_1_points_1_copy_copy_pointxyz";
      method "outer_surface_profile1_1_boundarycurves_1_points_2_copy_copy" catalog "method_pointxyz_pointxyz" id "sail_outer_surface_profile1_1_boundarycurves_1_points_2_copy_copy_pointxyz";
      method "outer_surface_profile1_1_boundarycurves_1_points_2_copy" catalog "method_pointxyz_pointxyz" id "sail_outer_surface_profile1_1_boundarycurves_1_points_2_copy_pointxyz";
      method "outer_surface_profile1_1_boundarycurves_1_points_1_copy" catalog "method_pointxyz_pointxyz" id "sail_outer_surface_profile1_1_boundarycurves_1_points_1_copy_pointxyz";
      method "outer_surface_profile1_1_boundarycurves_1_points_2" catalog "method_pointxyz_pointxyz" id "sail_outer_surface_profile1_1_boundarycurves_1_points_2_pointxyz";
      method "outer_surface_profile1_1_boundarycurves_1_points_1" catalog "method_pointxyz_pointxyz" id "sail_outer_surface_profile1_1_boundarycurves_1_points_1_pointxyz";
      method "outer_surface_guidecurve1_1_startpoint_1" catalog "method_pointxyz_pointxyz" id "sail_outer_surface_guidecurve1_1_startpoint_1_pointxyz";
      method "outer_surface_guidecurve1_1_endpoint_1" catalog "method_pointxyz_pointxyz" id "sail_outer_surface_guidecurve1_1_endpoint_1_pointxyz";
      method "outer_surface_guidecurve2_1_startpoint_1" catalog "method_pointxyz_pointxyz" id "sail_outer_surface_guidecurve2_1_startpoint_1_pointxyz";
      method "outer_surface_guidecurve2_1_endpoint_1" catalog "method_pointxyz_pointxyz" id "sail_outer_surface_guidecurve2_1_endpoint_1_pointxyz";
    }
    diagram {
      place sail_base_thickness x -2533.6049731945413 y 330.67657038994656;
      place sail_height x -2361.424224661504 y 1036.1406394823052;
      place sail_outer_surface x 842.742310168894 y 58.07186094184168;
      place sail_outer_surface_endprofile_1 x 291.74231016889405 y 3.5718609418416776;
      place sail_outer_surface_guidea_1 x 291.74231016889405 y 108.57186094184168;
      place sail_outer_surface_guideb_1 x 291.74231016889405 y 213.5718609418417;
      place sail_outer_surface_multisectionsurface x 581.742310168894 y 56.07186094184168;
      place sail_outer_surface_startprofile_1 x 291.74231016889405 y -101.42813905815832;
      place sail_outer_surface_startprofile_1_anchorpoint_1 x -263.25768983110595 y -153.9281390581583;
      place sail_outer_surface_startprofile_1_plane_1 x -263.25768983110595 y -48.92813905815832;
      place sail_outer_surface_startprofile_1_rectangleprofile x 26.74231016889405 y -101.42813905815832;
      place sail_width x -2347.5158396850225 y 10.803056620462797;
    }
  }
}
