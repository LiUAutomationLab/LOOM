MT DecalDemo {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A 120 x 80 x 30 mm product box with printed artwork: SALE 20% text on the lid and the logo image (DecalLogo.svg) on the front. Decals are records on the part, not geometry, so the volume does not change. Production > Decal list gives the print shop the artwork, size and place of each."; }
  methodSignature {
    output Solid box source algorithm.logo.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
    module Geometry.Solids.Box carton;
    carton.corner = origin.point;
    carton.sizeX = 120 mm;
    carton.sizeY = 80 mm;
    carton.sizeZ = 30 mm;
    module Geometry.Operations.AssignMaterial board; board.solid = carton.solid; board.material = "Steel";
    module Geometry.Points.PointXYZ lidSpot;
    lidSpot.x = 60 mm;
    lidSpot.y = 40 mm;
    lidSpot.z = 30 mm;
    module Geometry.Decals.SurfaceDecal sale;
    sale.solid = board.solid;
    sale.at = lidSpot.point;
    sale.artwork = "text:SALE 20%";
    sale.width = 70 mm;
    sale.color = "#c92a2a";
    module Geometry.Points.PointXYZ frontSpot;
    frontSpot.x = 60 mm;
    frontSpot.y = 0 m;
    frontSpot.z = 15 mm;
    module Geometry.Decals.SurfaceDecal logo;
    logo.solid = sale.solid;
    logo.at = frontSpot.point;
    logo.artwork = "User Library/CadTools/DecalLogo.svg";
    logo.width = 50 mm;
  }
}
