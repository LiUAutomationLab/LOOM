// What people type in a value box, as the text MT reads (audit DM-053 to DM-057, 2026-12-13). One reader for every box: the feature panel, the
// sketch's boxes, the handle on the model, the Parameters window and the placement boxes all come here (moduleCommands.withUnit,
// expressionHints.addUnits, format.parseLength).
//   1 3/8 in, 3/8", 1-3/8"         fractions of an inch (or of the document's unit when the box holds only a fraction)
//   60,5                           a decimal comma
//   5' 6", 5'-6 1/2", 5 ft 6 in    feet and inches
//   250 um, 5 mil, 2 yd            micrometres, thousandths of an inch, yards: written in mm, in and ft, the units MT has
//   30° 15' 30"                    degrees, minutes and seconds
// Text in quotes, names and numbers inside brackets keep their commas. Pure.

const ANY = /"[^"]*"|[A-Za-z_][\w.]*|\d+(?:\.\d+)?(?:[eE][-+]?\d+)?/y;
const NUM = String.raw`(?:\d+\.\d+|\.\d+|\d+)`, FRACTION = String.raw`(?:(\d+)(?:\s+|-))?(\d+)\/(\d+)`;
const MARK = `(?:"|''|″|”)`, FOOT = `(?:'|′|’)`;
const END = String.raw`(?![\w.])`;
const DMS = new RegExp(String.raw`(${NUM})\s*(?:°|deg\b)\s*(${NUM})\s*(?:${FOOT}|min${END})(?:\s*(${NUM})\s*(?:${MARK}|s(?:ec)?${END}))?`, 'y');
const DEGREES = new RegExp(String.raw`(${NUM})\s*°`, 'y');
const FEET_INCHES = new RegExp(String.raw`(${NUM})\s*(?:${FOOT}(?!')-?|(?:ft|foot|feet)${END})\s*(?:${FRACTION}|(${NUM}))\s*(?:${MARK}|(?:in|inch|inches)${END})`, 'y');
const INCH_FRACTION = new RegExp(String.raw`${FRACTION}\s*(?:${MARK}|(in|inch|inches|ft|foot|feet|mm|cm|m)${END})`, 'y');
const MARKED = new RegExp(String.raw`(${NUM})\s*(${MARK}|${FOOT}|(?:um|µm|μm|micron|microns|mil|mils|thou|yd|yard|yards|inch|inches|foot|feet)${END})`, 'y');
const COMMA = /(\d+),(\d+)(?![\d,.])/y;
const tidy = value => String(Number(value.toPrecision(12)));
const asUnit = word => (/^inch(es)?$/.test(word) ? 'in' : /^f(oo|ee)t$/.test(word) ? 'ft' : word);
const part = (whole, top, bottom) => Number(whole || 0) + Number(top) / Number(bottom);

function marked(number, mark) {
  const n = Number(number);
  if (/^(um|µm|μm|microns?)$/.test(mark)) return `${tidy(n / 1000)} mm`;
  if (/^(mils?|thou)$/.test(mark)) return `${tidy(n / 1000)} in`;
  if (/^(yd|yards?)$/.test(mark)) return `${tidy(n * 3)} ft`;
  if (/^(inch|inches)$/.test(mark) || new RegExp(`^${MARK}$`).test(mark)) return `${tidy(n)} in`;
  return `${tidy(n)} ft`;
}

// A comma that can be read two ways: 1,000 is one or a thousand. It is left as it is, and the box says why (commaNote).
const eitherWay = (whole, rest) => rest.length === 3 && whole.length <= 3 && Number(whole) > 0;

export function typedSize(text) {
  const source = String(text ?? '');
  if (!/[,'"°′″’”µμ/]|\d\s*(um|mil|thou|micron|yd|yard|inch|foot|feet|ft|deg)/.test(source)) return source;
  let out = '', at = 0, depth = 0;
  const take = pattern => { pattern.lastIndex = at; const match = pattern.exec(source); if (match) at = pattern.lastIndex; return match; };
  while (at < source.length) {
    const before = out[out.length - 1] || '';
    if (/[\d.]/.test(source[at]) && !/[\w.]/.test(before)) {
      let match;
      if ((match = take(DMS))) { out += `${tidy(Number(match[1]) + Number(match[2]) / 60 + Number(match[3] || 0) / 3600)} deg`; continue; }
      if ((match = take(DEGREES))) { out += `${match[1]} deg`; continue; }
      if ((match = take(FEET_INCHES))) { out += `${tidy(Number(match[1]) * 12 + (match[4] ? part(match[2], match[3], match[4]) : Number(match[5])))} in`; continue; }
      // `10 + 20/4 in` is arithmetic MT reads itself: a fraction counts only where a size can start
      if (!/[*/]\s*$/.test(out) && (match = take(INCH_FRACTION))) {
        if (Number(match[3])) { out += `${tidy(part(match[1], match[2], match[3]))} ${asUnit(match[4] || 'in')}`; continue; }
        at -= match[0].length;
      }
      if (depth === 0 && (match = take(COMMA))) {
        if (eitherWay(match[1], match[2])) { out += match[0]; continue; }
        const joined = `${match[1]}.${match[2]}`, rest = new RegExp(String.raw`\s*(${MARK}|${FOOT}|(?:um|µm|μm|microns?|mils?|thou|yd|yards?|inch|inches|foot|feet)${END})`, 'y');
        const mark = take(rest);
        out += mark ? marked(joined, mark[1]) : joined; continue;
      }
      if ((match = take(MARKED))) { out += marked(match[1], match[2]); continue; }
    }
    const token = take(ANY);
    if (token) { out += token[0]; continue; }
    const letter = source[at++];
    if (letter === '(') depth++; else if (letter === ')') depth--;
    out += letter;
  }
  return out;
}

// "1,000": said in words, since it can be 1 or 1000. Null when there is nothing to say.
export function commaNote(text) {
  for (const match of String(text ?? '').replace(/\([^()]*\)/g, '').matchAll(/(?<![\w.,])(\d+),(\d+)(?![\d,.])/g)) {
    if (eitherWay(match[1], match[2])) return `${match[0]} can mean ${match[1]}.${match[2]} or ${match[1]}${match[2]}. Type one of these.`;
  }
  return null;
}

// Degrees as degrees, minutes and seconds: 30.2583 -> 30° 15' 30". Seconds keep `decimals` places.
export function degreesMinutes(degrees, decimals = 0) {
  if (!Number.isFinite(degrees)) return '';
  const scale = 10 ** Math.max(0, Math.min(4, decimals)), total = Math.round(Math.abs(degrees) * 3600 * scale), sign = degrees < 0 && total ? '-' : '';
  const d = Math.floor(total / (3600 * scale)), m = Math.floor(total / (60 * scale)) - d * 60, s = Number(((total - (d * 3600 + m * 60) * scale) / scale).toFixed(decimals));
  return `${sign}${d}°${m || s ? ` ${m}'` : ''}${s ? ` ${s}"` : ''}`;
}
