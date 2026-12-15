// The families of Standard parts and the sizes of each, for the panel's two drop-downs. The tables themselves are in
// mtstudio/kernel/geometry_standard_families.py and geometry_standard_parts.py; tests/test_trade_parts.py holds this list to them.
export const FAMILY_SIZES = {
  "dowel pin": ["2", "3", "4", "5", "6", "8", "10", "12", "16"],
  "ball bearing": ["6000", "6001", "6002", "6003", "6004", "6005", "6006", "6007", "6008", "6009", "6010", "6200", "6201", "6202", "6203", "6204", "6205", "6206", "6207", "6208", "6209", "6210"],
  "shaft retaining ring": ["8", "9", "10", "12", "14", "15", "16", "17", "18", "19", "20", "22", "24", "25", "26", "28", "30", "32", "35", "36", "38", "40", "42", "45", "48", "50", "52", "55", "60", "65", "70", "75", "80"],
  "bore retaining ring": ["10", "12", "14", "15", "16", "18", "19", "20", "22", "24", "25", "26", "28", "30", "32", "35", "37", "38", "40", "42", "45", "47", "50", "52", "55", "60", "62", "65", "68", "70", "72", "75", "80"],
  "parallel key": ["2x2", "3x3", "4x4", "5x5", "6x6", "8x7", "10x8", "12x8", "14x9", "16x10", "18x11", "20x12", "22x14", "25x14", "28x16"],
  "o-ring": ["010", "011", "012", "013", "014", "015", "016", "017", "018", "019", "020", "021", "022", "023", "024", "025", "026", "027", "028", "110", "111", "112", "113", "114", "115", "116", "117", "118", "119", "120", "121", "122", "123", "124", "125", "126", "127", "128", "129", "130", "210", "211", "212", "213", "214", "215", "216", "217", "218", "219", "220", "221", "222", "223", "224", "225"],
  "shaft seal": ["10x22x7", "10x26x7", "12x22x7", "12x24x7", "12x30x7", "15x26x7", "15x30x7", "15x35x7", "16x30x7", "18x30x7", "18x35x7", "20x35x7", "20x40x7", "22x35x7", "22x40x7", "22x47x7", "25x40x7", "25x47x7", "25x52x7", "28x40x7", "28x47x7", "28x52x7", "30x42x7", "30x47x7", "32x45x8", "32x47x8", "32x52x8", "35x50x8", "35x52x8", "35x55x8", "38x55x8", "38x62x8", "40x55x8", "40x62x8", "42x55x8", "42x62x8", "45x62x8", "45x65x8", "50x68x8", "50x72x8", "55x72x8", "55x80x8", "60x80x8", "60x85x8"],
  "roller bearing": ["NU202", "NU203", "NU204", "NU205", "NU206", "NU207", "NU208", "NU209", "NU210"],
  "angular contact bearing": ["7200", "7201", "7202", "7203", "7204", "7205", "7206", "7207", "7208", "7209", "7210"],
  "thrust ball bearing": ["51100", "51101", "51102", "51103", "51104", "51105", "51106", "51107", "51108", "51109", "51110"],
  "plain bush": ["6x8", "8x10", "10x12", "12x14", "14x16", "15x17", "16x18", "18x20", "20x23", "22x25", "25x28", "30x34", "35x39", "40x44", "45x50", "50x55"],
  "spring pin": ["2", "2.5", "3", "4", "5", "6", "8", "10", "12", "16", "20"],
  "clevis pin": ["3", "4", "5", "6", "8", "10", "12", "16", "20"],
  "split pin": ["1", "1.2", "1.6", "2", "2.5", "3.2", "4", "5"],
  "wire thread insert": ["M3", "M4", "M5", "M6", "M8", "M10", "M12"],
  "countersunk screw": ["M3", "M4", "M5", "M6", "M8", "M10", "M12", "M16", "M20"],
  "button head screw": ["M3", "M4", "M5", "M6", "M8", "M10", "M12", "M16"],
  "set screw": ["M3", "M4", "M5", "M6", "M8", "M10", "M12", "M16", "M20"],
  "part thread hex bolt": ["M3", "M4", "M5", "M6", "M8", "M10", "M12", "M16", "M20"],
  "lock nut": ["M3", "M4", "M5", "M6", "M8", "M10", "M12", "M16", "M20"],
  "large washer": ["M3", "M4", "M5", "M6", "M8", "M10", "M12", "M16", "M20"],
  "chamfered washer": ["M5", "M6", "M8", "M10", "M12", "M16", "M20"],
  "spring washer": ["M3", "M4", "M5", "M6", "M8", "M10", "M12", "M16", "M20"],
  "flange bolt": ["M5", "M6", "M8", "M10", "M12", "M16", "M20"],
  "flange nut": ["M5", "M6", "M8", "M10", "M12", "M16", "M20"],
  "stud": ["M6", "M8", "M10", "M12", "M16", "M20"],
  "GOST 7798-70 hex bolt": ["M6", "M8", "M10", "M12"],
  "GOST 5915-70 hex nut": ["M6", "M8", "M10", "M12"]
};
// Families that take a length; the others have one fixed by their size, so the length row says nothing for them
const WITH_LENGTH = ["dowel pin", "GOST 7798-70 hex bolt", "parallel key", "plain bush", "spring pin", "clevis pin", "split pin", "wire thread insert", "countersunk screw", "button head screw", "set screw", "part thread hex bolt", "flange bolt", "stud"];

const plain = value => String(value ?? '').trim().replace(/^"|"$/g, '');
export const familySizes = family => FAMILY_SIZES[plain(family)] || null;
// Another family chosen: its size stays when the new family has it too, else its first one. A bound family or size (an input) is left alone.
export function familyChosen(family, size) {
  const sizes = familySizes(family);
  return { family, ...(sizes && !sizes.includes(plain(size)) ? { size: JSON.stringify(sizes[0]) } : {}) };
}
export const lengthUnused = (cls, port, values = {}) => port === 'length' && /(^|\.)StandardPart$/.test(String(cls || ''))
  && Boolean(familySizes(values.family || '"dowel pin"')) && !WITH_LENGTH.includes(plain(values.family || '"dowel pin"'));
