MT Propeller {
  descriptor { version "0.4"; usage Instance; designId "submarine"; componentId "propeller"; savedRevision 14; }
  naturalLanguage { summary "Underwater vessel for maritime operations"; }
  configuration {
    parameter Length diameter default 4.5 meters;
    parameter Length hub_height default 1.2 meters;
    parameter Integer blade_count default 4.0 count;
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
    component rudder { label "Rudder"; parent main_hull; quantity 1; role "Rear steering plane"; functions [provide_directional_control]; }
    component stern_planes { label "Stern Planes"; parent main_hull; quantity 2; role "Rear hydroplanes for depth control"; functions [provide_hydrodynamic_lift]; }
    component propeller { label "Propeller"; parent main_hull; quantity 1; role "Propulsion screw"; functions [provide_propulsion]; geometry geometryObjects; }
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
      owner propeller; label "Propeller Assembly"; origin Provided; state Placeholder; frame modelWorld;
    }
    object GeometricRegion hub_region {
      owner propeller; label "Propeller Hub"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Surface blade_surface {
      owner propeller; label "Blade Surface"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Profile hub_profile {
      owner propeller; label "Hub Profile"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Profile blade_profile {
      owner propeller; label "Blade Profile"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Axis hub_axis {
      owner propeller; label "Hub Axis"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Curve blade_guide_curve {
      owner propeller; label "Blade Guide Curve"; origin Provided; state Placeholder; frame modelWorld;
    }
    object Plane hub_base_plane {
      owner propeller; label "Hub Base Plane"; origin Provided; state Placeholder; frame modelWorld;
    }
    relationships {
    }
  }
  geometryMethods {
  }
  annotation {
    identities {
      object "assembly" id "propeller_assembly";
      object "hub_region" id "propeller_hub_region";
      object "blade_surface" id "propeller_blade_surface";
      object "hub_profile" id "propeller_hub_profile";
      object "blade_profile" id "propeller_blade_profile";
      object "hub_axis" id "propeller_hub_axis";
      object "blade_guide_curve" id "propeller_blade_guide_curve";
      object "hub_base_plane" id "propeller_hub_base_plane";
      parameter "diameter" id "propeller_diameter";
      parameter "hub_height" id "propeller_hub_height";
      parameter "blade_count" id "propeller_blade_count";
    }
    diagram {
    }
  }
}
