# fasteners-and-standard-parts: hole sizes

Clearance holes (ISO 273) and tap drills by thread size, in mm, as the Geometry.Hardware tables make them:

| Size | M3 | M4 | M5 | M6 | M8 | M10 | M12 | M16 | M20 |
|---|---|---|---|---|---|---|---|---|---|
| Clearance `fit = "close"` (ISO 273 fine) | 3.2 | 4.3 | 5.3 | 6.4 | 8.4 | 10.5 | 13 | 17 | 21 |
| Clearance `fit = "normal"` (ISO 273 medium) | 3.4 | 4.5 | 5.5 | 6.6 | 9 | 11 | 13.5 | 17.5 | 22 |
| Tap drill (`kind = "tapped"`) | 2.5 | 3.3 | 4.2 | 5.0 | 6.8 | 8.5 | 10.2 | 14 | 17.5 |

Normal fit unless the parts must locate on the bolts (then close, or dowel pins: `Geometry.Hardware.StandardPart`).
Counterbore for a cap screw head that must sit flush: `kind = "counterbore"` sized for `head`.
