"""Load ratings of the bearings the app draws (gap audit 2026-12-13, TR-086, TR-087).

Every row is copied from one public table of one maker; makers differ by some percent for the same number, so the source goes on the part with the ratings.
{designation: (C, C0)} in kN: C the basic dynamic rating (radial, axial for thrust bearings), C0 the basic static one. Read on 2026-12-14.
"""
NRB = 'NRB Industrial deep groove ball bearing catalogue'          # https://cdn.shopify.com/s/files/1/0623/8535/6997/files/NRB_Industrial_Deep_Groove_Ball_Bearing_Catalogue.pdf
KOYO = 'Koyo ball and roller bearings catalogue, pages 318 to 333'     # https://aimsindustrial.com.au/cdn/shop/files/Koyo-Cylindrical-Roller-Bearings-Catalogue-Cover-and-Pages-318-to-333-Selected.pdf
NTN = 'NTN bearing finder, 7200B to 7210B'       # https://bearingfinder.ntnamericas.com (single angular contact ball bearings, contact angle 40 degrees)
NSK = 'NSK rolling bearings catalogue, page B210'             # https://cdn.shopify.com/s/files/1/0280/0549/8968/files/Thrust_Bearing.pdf

TABLES = {
    NRB: {'6000': (4.55, 1.97), '6001': (5.1, 2.4), '6002': (5.6, 2.84), '6003': (6, 3.25), '6004': (9.4, 5), '6005': (10.1, 5.85), '6006': (13.2, 8.3), '6007': (16, 10.3), '6008': (16.8, 11.5),
          '6009': (21, 15.2), '6010': (21.8, 16.6), '6200': (5.1, 2.4), '6201': (6.8, 3.05), '6202': (7.65, 3.7), '6203': (9.55, 4.8), '6204': (12.8, 6.6), '6205': (14, 7.9), '6206': (19.5, 11.3),
          '6207': (25.7, 15.3), '6208': (29.1, 17.9), '6209': (32.5, 20.5), '6210': (35, 23.2)},
    KOYO: {'NU204': (15.4, 12.7), 'NU205': (17.7, 15.7), 'NU206': (23.5, 21.5), 'NU207': (33.6, 31.5), 'NU208': (43.8, 42.9), 'NU209': (46.1, 46.9), 'NU210': (48.2, 51)},
    NTN: {'7200': (5, 2.52), '7201': (7, 3.65), '7202': (8.35, 4.35), '7203': (11, 6.1), '7204': (13.3, 7.7), '7205': (14.8, 9.4), '7206': (20.5, 13.5), '7207': (27.1, 18.4), '7208': (32, 23),
          '7209': (36, 26.2), '7210': (37.5, 28.6)},
    NSK: {'51100': (10.1, 14), '51101': (10.4, 15.4), '51102': (10.6, 16.8), '51103': (11.4, 19.5), '51104': (15.1, 26.6), '51105': (19.7, 37), '51106': (20.6, 42), '51107': (22.1, 49.5),
          '51108': (27.1, 63), '51109': (28.1, 69), '51110': (29, 75.5)},
}


def ratings(designation):
    """(C, C0, source) in kN, or None for a bearing that is not in the tables."""
    return next(((*rows[designation], source) for source, rows in TABLES.items() if designation in rows), None)


def rating_properties(designation):
    """The properties a bearing carries: its two ratings and where they come from; a plain word when there is no row for it."""
    row = ratings(designation)
    if row is None:
        return {'Load ratings': 'not in the app for this size: take them from the maker'}
    return {'Dynamic rating C': f'{row[0]:g} kN', 'Static rating C0': f'{row[1]:g} kN', 'Ratings from': row[2]}
