MT SailPlanes {
  descriptor { version "0.4"; usage Instance; designId "submarine"; componentId "sail_planes"; savedRevision 13; }
  naturalLanguage { summary "Underwater vessel for maritime operations"; }
  configuration {
    parameter Length span default 4.5 m;
    parameter Length chord default 1.2 m;
    parameter Angle incidence_angle default 15.0 deg;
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
    component sail_planes { label "Sail Planes"; parent sail; quantity 2; role "Hydroplanes for depth control"; functions [provide_hydrodynamic_lift]; geometry geometryObjects; }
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
    object GeometricAssembly assembly {
      owner sail_planes; label "Sail Planes Assembly"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Surface surface_left {
      owner sail_planes; label "Left Sail Plane Surface"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Surface surface_right {
      owner sail_planes; label "Right Sail Plane Surface"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Profile profile_left {
      owner sail_planes; label "Left Sail Plane Profile"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Profile profile_right {
      owner sail_planes; label "Right Sail Plane Profile"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Curve root_chord_line {
      owner sail_planes; label "Root Chord Line"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Curve tip_chord_line {
      owner sail_planes; label "Tip Chord Line"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Plane mounting_plane {
      owner sail_planes; label "Sail Mounting Plane"; origin Provided; state Placeholder; frame modelWorld;
    }
    relationships {
      relation BoundaryOf relation4 { region profile_left; boundary root_chord_line; }
      relation BoundaryOf relation5 { region profile_right; boundary root_chord_line; }
    }
  }
  geometryMethods {
  }
  annotation {
    identities {
      object "assembly" id "sail_planes_assembly";
      object "surface_left" id "sail_planes_surface_left";
      object "surface_right" id "sail_planes_surface_right";
      object "profile_left" id "sail_planes_profile_left";
      object "profile_right" id "sail_planes_profile_right";
      object "root_chord_line" id "sail_planes_root_chord_line";
      object "tip_chord_line" id "sail_planes_tip_chord_line";
      object "mounting_plane" id "sail_planes_mounting_plane";
      parameter "span" id "sail_planes_span";
      parameter "chord" id "sail_planes_chord";
      parameter "incidence_angle" id "sail_planes_incidence_angle";
    }
    diagram {
    }
  }
}
