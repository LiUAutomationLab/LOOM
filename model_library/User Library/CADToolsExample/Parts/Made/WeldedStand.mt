MT WeldedStand {
  // WELDMENTS. A part of the controller stand: the front left leg stands over the origin, its foot plate on the floor at z = 0; x along the length, y to the back, z up.
  descriptor { role Part; version "0.1"; usage Template; }

  about { summary "A welded steel stand from standard square tube: a mitred top ring, four legs with bolted foot plates, two cross rails for the tray to run on, a gusset at every leg, and the fillet welds that hold the rails. Weldments > Cut list lists the tubes and the gussets. Change length, width, height or the tube and everything follows. The rails carry four tapped M5 holes for the tray's guides."; }

  outputs {
    output List<Solid> ring source steps.ring.members;
    output List<Solid> legs source steps.footed;
    output Solid railLeft source steps.railLeft;
    output Solid railRight source steps.railRight;
    output List<Solid> gussets source steps.gussets;
    output List<Solid> welds source steps.welds;
    output Point guideSeatLeft source steps.guideSeatLeft;
    output Point guideSeatRight source steps.guideSeatRight;
    output Point track source steps.track.point;
  }

  parameters {
    parameter Length length domain [0.4 m,1 m] default 0.5 m;
    parameter Length width domain [0.28 m,0.6 m] default 0.32 m;
    parameter Length height domain [0.3 m,1.2 m] default 0.45 m;
    parameter Length section domain [0.03 m,0.06 m] default 0.04 m;
    parameter Length wall domain [0.002 m,0.005 m] default 0.003 m;
    parameter Length trayLength domain [0.2 m,0.3 m] default 0.24 m;
  }

  steps {
    let Length ringZ = inputs.height - inputs.section / 2;
    let Length leftX = (inputs.length - inputs.trayLength) / 2;      // the rails run under the tray's two sides
    let Length rightX = (inputs.length + inputs.trayLength) / 2;

    // ---- top ring: a closed rectangle of square tube, mitred at its corners, its top at the height
    module Geometry.Points.PointXYZ r0;
    r0.x = 0 m; r0.y = 0 m; r0.z = ringZ;
    module Geometry.Points.PointXYZ r1;
    r1.x = inputs.length; r1.y = 0 m; r1.z = ringZ;
    module Geometry.Points.PointXYZ r2;
    r2.x = inputs.length; r2.y = inputs.width; r2.z = ringZ;
    module Geometry.Points.PointXYZ r3;
    r3.x = 0 m; r3.y = inputs.width; r3.z = ringZ;
    module Geometry.Curves.PolylineSegments rim;
    rim.points = [r0.point, r1.point, r2.point, r3.point]; rim.closed = true;
    module Geometry.Weldments.StructuralMember ring;
    ring.paths = rim.lines; ring.profile = "SHS"; ring.width = inputs.section; ring.wall = inputs.wall; ring.corner = "miter";

    // ---- legs: one under each corner, each with a foot plate drilled for floor bolts, and a gusset up to the ring along the length
    let List<Solid> footed = [];
    let List<Solid> gussets = [];
    for each fx in [0, 1] {
      for each fy in [0, 1] {
        module Geometry.Points.PointXYZ foot;
        foot.x = fx * inputs.length; foot.y = fy * inputs.width; foot.z = 6 mm;       // the foot plate is under it, on the floor
        module Geometry.Points.PointXYZ head;
        head.x = fx * inputs.length; head.y = fy * inputs.width; head.z = inputs.height - inputs.section;
        module Geometry.Curves.TwoPointLine legAxis;
        legAxis.startPoint = foot.point; legAxis.endPoint = head.point;
        module Geometry.Weldments.FrameMember leg;
        leg.paths = [legAxis.line]; leg.index = 0; leg.profile = "SHS"; leg.width = inputs.section; leg.height = inputs.section; leg.wall = inputs.wall;
        module Geometry.Points.PointXYZ onFoot;
        onFoot.x = fx * inputs.length; onFoot.y = fy * inputs.width + inputs.section / 2 - inputs.wall / 2; onFoot.z = 6 mm;
        module Geometry.Weldments.BasePlate shoe;
        shoe.solid = leg.solid; shoe.at = onFoot.point; shoe.thickness = 6 mm; shoe.overhang = 25 mm; shoe.holeDiameter = 9 mm;
        append shoe.solid to footed;
        let Real inward = 1 - 2 * fx;                                  // the gusset is on the leg's inner side
        module Geometry.Points.PointXYZ corner;
        corner.x = fx * inputs.length + inward * inputs.section / 2; corner.y = fy * inputs.width; corner.z = inputs.height - inputs.section;
        module Geometry.Points.PointXYZ alongRing;
        alongRing.x = fx * inputs.length + inward * (inputs.section / 2 + 0.06 m); alongRing.y = fy * inputs.width; alongRing.z = inputs.height - inputs.section;
        module Geometry.Points.PointXYZ alongLeg;
        alongLeg.x = fx * inputs.length + inward * inputs.section / 2; alongLeg.y = fy * inputs.width; alongLeg.z = inputs.height - inputs.section - 0.06 m;
        module Geometry.Weldments.Gusset gusset;
        gusset.corner = corner.point; gusset.alongA = alongRing.point; gusset.alongB = alongLeg.point; gusset.thickness = 5 mm; gusset.clip = 8 mm;
        append gusset.solid to gussets;
      }
    }

    // ---- cross rails: from the front tube's inner face to the back tube's, their tops level with the ring; two tapped holes in each for the guides
    let List<Length> railXs = [leftX, rightX];
    let List<Real> outward = [-1, 1];
    let List<Solid> railsMade = [];
    let List<Point> guideSeats = [];
    let List<Solid> welds = [];
    for each k in range(2) {
      module Geometry.Points.PointXYZ railStart;
      railStart.x = railXs[k]; railStart.y = inputs.section / 2; railStart.z = ringZ;
      module Geometry.Points.PointXYZ railEnd;
      railEnd.x = railXs[k]; railEnd.y = inputs.width - inputs.section / 2; railEnd.z = ringZ;
      module Geometry.Curves.TwoPointLine railAxis;
      railAxis.startPoint = railStart.point; railAxis.endPoint = railEnd.point;
      module Geometry.Weldments.FrameMember rail;
      rail.paths = [railAxis.line]; rail.index = 0; rail.profile = "SHS"; rail.width = inputs.section; rail.height = inputs.section; rail.wall = inputs.wall;
      module Geometry.Points.PointXYZ holeFront;
      holeFront.x = railXs[k] + outward[k] * 0.0125 m; holeFront.y = inputs.width / 2 - 0.07 m; holeFront.z = inputs.height;
      module Geometry.Points.PointXYZ holeBack;
      holeBack.x = railXs[k] + outward[k] * 0.0125 m; holeBack.y = inputs.width / 2 + 0.07 m; holeBack.z = inputs.height;
      module Geometry.Hardware.IsoHoleSeries tapped;
      tapped.solid = rail.solid; tapped.at = [holeFront.point, holeBack.point]; tapped.size = "M5"; tapped.kind = "tapped"; tapped.depth = inputs.wall * 2;
      module Geometry.Points.PointXYZ guideSeat;                    // the bend of the guide stands here
      guideSeat.x = railXs[k] + outward[k] * 0.0005 m; guideSeat.y = inputs.width / 2 - outward[k] * 0.09 m; guideSeat.z = inputs.height;
      append guideSeat.point to guideSeats;
      append tapped.solid to railsMade;
      for each side in [0, 2] {
        module Geometry.Weldments.WeldAtContact weld;
        weld.solidA = tapped.solid; weld.solidB = ring.members[side]; weld.size = 3 mm; weld.process = "MAG";
        for each b in [0, 1, 3] { append weld.beads[b] to welds; }      // bead 2 is the top one: left out, the tray slides over that seam
      }
    }
    let Solid railLeft = railsMade[0];
    let Solid railRight = railsMade[1];
    let Point guideSeatLeft = guideSeats[0];
    let Point guideSeatRight = guideSeats[1];
    module Geometry.Points.PointXYZ track;                          // on the left rail: the tray slides along y through it
    track.x = leftX; track.y = inputs.width / 2; track.z = inputs.height;
  }
}
