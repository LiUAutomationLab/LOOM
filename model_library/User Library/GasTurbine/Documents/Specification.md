# Gas turbine, about 50 MW: specification

**What this is.** A study model of a single-shaft industrial gas turbine in the 50 MW class, drawn in MT. The design is our own: it is sized from
public figures for the class and from the calculation below, not from any maker's drawings. It is not certified, not stress-checked as a whole, and
cannot be built from. The real machines' blade shapes, cooling, materials and clearances are not public.

## 1. Public figures used

One published machine of this class, the SGT-800, was used to set the target.

| Quantity | 50 MW rating | 50.5 MW rating |
|---|---|---|
| Electrical efficiency | 39.4 % | 38.3 % |
| Pressure ratio | 19.8 : 1 | 21.0 : 1 |
| Shaft speed | 6,600 rpm | 6,608 rpm |
| Exhaust flow | 124.7 kg/s | 134.2 kg/s |
| Exhaust temperature | 560 °C | 553 °C |
| Source | [A] | [B] |

- [A] Siemens Energy, SGT-800 poster: https://assets.siemens-energy.com/dam/78ead0ce-b5b2-4bc1-9caa-b05d00e5ba7c/Poster-SGT-800-ENG-230127-pdf_Original%20file.pdf (ISO conditions, no inlet or exhaust loss)
- [B] Siemens AG, SGT-800 brochure, 2017: https://assets.new.siemens.com/siemens/assets/api/uuid:daeb2935-2ea5-4400-a5dc-653de64ca7d3/gas-turbine-sgt-800.pdf
- Package size and mass in [B]: 20.8 x 7.3 x 6.6 m and 285,000 kg for the classic package, which includes far more than the turbine.

**Not found in a public source:** turbine inlet temperature, the mass and length of the bare turbine, blade counts. These are ours.

## 2. Our target and cycle

| Quantity | Value | Kind |
|---|---|---|
| Electrical output | 50 MW | target |
| Shaft speed | 6,600 rpm | public [A] |
| Pressure ratio | 20 | rounded from [A] and [B] |
| Air flow | 122 kg/s | set so the exhaust flow matches [A] |
| Compressor polytropic efficiency | 0.905 | assumed |
| Turbine polytropic efficiency, cooling loss included | 0.876 | assumed, tuned to the public efficiency |
| Combustor pressure loss | 4.5 % | assumed |
| Cooling air | 14 % | assumed |
| Mechanical, gear and generator efficiency | 0.975 | assumed |
| Compressor outlet temperature | 734 K (461 °C) | calculated |
| Turbine inlet temperature | 1,677 K (1,404 °C) | calculated |
| Exhaust temperature | 562 °C | calculated; public 560 °C |
| Exhaust flow | 124.5 kg/s | calculated; public 124.7 kg/s |
| Fuel flow | 2.54 kg/s | calculated |
| Electrical efficiency | 39.3 % | calculated; public 39.4 % |

The close match is no proof: two efficiencies were chosen so that it would match.

## 3. Gas path

Calculated stage by stage at the mean radius, with free-vortex twist, by `tools/models/gas_turbine_path.py`. The same script writes
`Parts/Made/GasPath.mt`, which every disc, blade, vane and casing reads.

| | Compressor | Turbine |
|---|---|---|
| Stages | 14, plus inlet guide vanes | 4 |
| Tip radius, first to last rotor | 551 to 476 mm | 628 to 771 mm |
| Hub radius, first to last rotor | 297 to 440 mm | 552 to 509 mm |
| Blade height, first to last rotor | 254 to 36 mm | 75 to 262 mm |
| Tip speed | 381 to 329 m/s | 434 to 533 m/s |
| Stage loading | 0.31 to 0.37 | 1.0 to 1.5 |
| Rotor blades | 29, 31, 41, 47, 53, 61, 71, 79, 89, 97, 101, 101, 101, 101 | 67, 67, 59, 43 |
| Vanes | 24 guide vanes; 32, 36, 48, 52, 60, 72, 84, 96, 104, 112, 112, 112, 112, 112 | 36, 40, 38, 30 |

Where the calculation is at or past the usual limits:
- Compressor rotor 1 meets the air at Mach 1.08 at the mean radius, so it needs a transonic profile. Ours is a plain curved profile.
- The de Haller number falls to 0.706; 0.72 is the usual lower limit.
- The last turbine blade has an AN² of 4.6e7 m²rpm² and an estimated root stress of 460 MPa from its own pull, which is high for an uncooled blade.
- Compressor blade 1 has an estimated hub stress of 281 MPa in steel (159 MPa in titanium).

## 4. Main sizes and mass

| Quantity | Value |
|---|---|
| Length, coupling flange to diffuser outlet | 6.9 m |
| Largest casing diameter, over the end flanges | 2.22 m |
| Rotor mass | 6.5 t |
| Turbine without frame and piping | 25.6 t |
| With frame and piping | 31.1 t |
| Shaft height over the floor | 1.9 m |

Masses come from the model's volumes and the materials listed in the breakdown, so they are those of the model, not of a real machine.
The compressor blades clear the casing by 1.2 mm and the turbine blades clear their shrouds by 1.5 mm. These are drawn cold; growth with heat and speed is not calculated.

## 5. Choices that differ from the public machine

14 compressor and 4 turbine stages, 24 burners, a rotor of bolted discs with tie bolts, a bell-shaped axial inlet, and the drive at the cold end.
